"""Load the per-book word list (设定/检查词表.json) used by the checkers.

The code in tools/ is generic; every name, canon character, gag and world rule
of a particular book lives in that JSON file. Missing file or empty values mean
"don't run that check".

Usage from shell (bin/novel-call.sh, bin/auto.sh):
  python3 tools/wordlist.py get KEY          print a string value (empty if unset)
  python3 tools/wordlist.py absent "INSTR"   exit 0 if the instruction says the heroine is absent

讀每本書自己的檢查詞表（设定/检查词表.json）。tools/ 裡的程式不寫死人物；
文件不在或值是空的，就不查那一項。
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, '设定', '检查词表.json')

# Defaults for every key, so callers never need to guard against a missing key.
# 每個鍵的預設值，呼叫的地方不用再判斷鍵在不在。
DEFAULTS = {
    '主角': '', '女主': '', '女主名後不算': [],
    '寫手提醒': '', '通知前綴': '',
    '禁用詞': [], '原作人物': [], '主角不該有': [], '易錯名': {}, '不屬於這個世界': [],
    '主角冷面詞': [], '主角冷面上限': 4, '外貌套話': [], '外貌套話上限': 6, '熟人': [],
    '稱呼限定': [], '外形不符': [], '暱稱上限': [], '專屬叫法': [], '物件衝突': [],
    '上一章過量': [], '時期剝離': [], '梗表': {},
}


def load(path=PATH):
    """Return the word list merged over DEFAULTS; keys starting with _ are dropped.
    回傳詞表（缺的鍵用預設值補上），底線開頭的鍵丟掉。"""
    data = {}
    try:
        with open(path, encoding='utf-8') as handle:
            data = json.load(handle)
    except FileNotFoundError:
        pass
    words = dict(DEFAULTS)
    words.update({k: v for k, v in data.items() if not k.startswith('_')})
    return words


WORDS = load()


def alt(items):
    """Regex alternation of literal words, or None if the list is empty.
    把一串詞變成「a|b|c」正則；空的回傳 None。"""
    items = [x for x in items if x]
    return '|'.join(map(re.escape, items)) if items else None


def heroine_re(words=None):
    """Regex for the heroine's name, skipping uses followed by a word in 女主名後不算
    (needed for one-character names that also occur inside common words).
    女主名的正則：後面跟著「女主名後不算」裡的字就不算（單字名會出現在別的詞裡）。"""
    words = words or WORDS
    name = words['女主']
    if not name:
        return None
    tails = alt(words['女主名後不算'])
    return re.escape(name) + (f'(?!{tails})' if tails else '')


def heroine_absent(instruction, words=None):
    """True if the reader's instruction says the heroine is not in this chapter.
    讀者的指令說女主這章不在場。"""
    words = words or WORDS
    name = words['女主']
    if not name:
        return False
    n = re.escape(name)
    return bool(re.search(f'{n}(不在|不出|沒在|没在|不跟|不去|不用出)|(沒有|没有|不要|不帶|不带){n}', instruction))


def main():
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == 'get':
        value = WORDS.get(args[1], '')
        print(value if isinstance(value, str) else json.dumps(value, ensure_ascii=False))
        return 0
    if len(args) == 2 and args[0] == 'absent':
        return 0 if heroine_absent(args[1]) else 1
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main())
