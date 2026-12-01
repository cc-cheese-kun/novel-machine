#!/usr/bin/env python3
"""Test that the per-book word list (设定/检查词表.json) really drives the checks.

Runs in a temporary copy: once with the empty list shipped in the repo (no
character check may fire), once with the made-up example under 「_示例」 (each
character check must fire on a chapter written to trigger it).

Usage: python3 tests/test_wordlist.py

測詞表真的在起作用：在副本裡跑，空詞表時人物相關的檢查一條都不報；換成 _示例 那份虛構詞表時，每一類都要報出來。
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
failures = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        failures.append(msg)


# A chapter that trips every example rule once. Filler keeps it long enough not to drown in length errors.
# 一章故意踩中示例詞表的每一條；後面墊一段填充字，免得只報字數。
CHAPTER = '\n'.join([
    '第一章 測試',
    '林洲走進院子。',                                   # 易錯名
    '林舟像某角色那樣撐開那把傘。',                       # 原作人物
    '「少主，」阿梅說。',                                 # 稱呼限定（同段沒有「舊部」）
    '老陳胖了一圈。',                                     # 外形不符
    '「禾師姐，」阿梅說。',                               # 專屬叫法（阿梅不該這樣叫）
    '青驄號的引擎響了。',                                 # 物件衝突
    '林舟天選之子。',                                     # 禁用詞
    '白禾笑了。白禾走了。白禾回來了。林舟替她拿傘。',      # 女主在場、主角對她好
]) + '\n' + '院子裡的樹很高，風吹過來，葉子響了一陣，又停了。' * 400 + '。'

EXPECT = ['寫錯了：「林洲」', '寫成了原作的某角色', '「少主」用錯了地方', '老陳外形寫錯',
          '「禾師姐」叫錯了人', '青驄號寫錯了', '禁用詞「天選之子」']


def run(book, *args):
    path = os.path.join(book, '正文', '第001章_測試.txt')
    with open(path, 'w', encoding='utf-8') as handle:
        handle.write(CHAPTER)
    r = subprocess.run([sys.executable, 'tools/check.py', *args, path], cwd=book, capture_output=True, text=True)
    return r.stdout


with tempfile.TemporaryDirectory(prefix='wordlist_') as tmp:
    book = os.path.join(tmp, 'b')
    shutil.copytree(SRC, book, ignore=shutil.ignore_patterns('.git', 'logs', '__pycache__'))
    os.makedirs(os.path.join(book, '正文'), exist_ok=True)

    print('A. 倉庫裡的空詞表：人物相關的檢查都不報')
    out = run(book)
    for word in EXPECT:
        check(word not in out, '沒報 ' + word)

    print('B. 換成 _示例 詞表：每一類都要報')
    listing = os.path.join(book, '设定', '检查词表.json')
    with open(listing, encoding='utf-8') as handle:
        example = json.load(handle)['_示例']
    with open(listing, 'w', encoding='utf-8') as handle:
        json.dump(example, handle, ensure_ascii=False)
    out = run(book)
    for word in EXPECT:
        check(word in out, '報了 ' + word)
    check('白禾整章只出現' not in out, '女主出現夠了，不報出場次數')

    print('C. 女主不在場的開關')
    absent = subprocess.run([sys.executable, 'tools/wordlist.py', 'absent', '這章白禾不在'], cwd=book).returncode
    present = subprocess.run([sys.executable, 'tools/wordlist.py', 'absent', '繼續'], cwd=book).returncode
    check(absent == 0 and present == 1, 'wordlist.py absent 認得「白禾不在」')
    for flag in ('--no-heroine', '--no-ling'):
        r = subprocess.run([sys.executable, 'tools/check.py', flag, os.path.join(book, '正文', '第001章_測試.txt')],
                           cwd=book, capture_output=True, text=True)
        check(r.returncode in (0, 1) and '用法' not in r.stdout, f'check.py 認得 {flag}')

print('\n全部通過' if not failures else f'\n{len(failures)} 項沒過')
sys.exit(1 if failures else 0)
