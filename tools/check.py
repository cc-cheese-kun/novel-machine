"""Rule checker for one chapter: prints FAIL (must fix) and WARN (look at it) lines.

Usage: python3 tools/check.py [--long] [--no-heroine] [--wrap] [--fed FILE] CHAPTER_FILE
  --long        the reader asked for a longer chapter: no upper length limit
  --no-heroine  the heroine is absent this chapter: skip her presence checks
                (--no-ling is still accepted as an old alias)
  --wrap     the reader wants the plot wrapped up: skip the "no ending" checks
  --fed FILE style samples fed to the writer: check they were not copied
Exit code 1 if any FAIL. bin/novel-call.sh gives the writer one fix round on FAIL.

Every rule here comes from a real failure in an earlier chapter (the comments
say which). Hard errors are FAIL; matters of taste are WARN, because a regex
cannot judge prose and over-strict checks make the model write to the checker.

Names, canon characters and world rules of a particular book are not in this
file: they come from 设定/检查词表.json (see tools/wordlist.py). An empty entry
there switches the matching check off.

單章檢查：FAIL 必須改，WARN 去核對那一處。這裡每一條都來自之前某章真出過的錯。
人物名、原作人物、世界設定不寫在這裡，從 设定/检查词表.json 讀；詞表裡空著就不查。
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gags import found as gags_found
from wordlist import WORDS, alt, heroine_re

sys.stdout.reconfigure(encoding='utf-8')

# Words that must never appear: two melodramatic stock lines, plus the book's own 禁用詞.
# 一律不准出現的詞：兩句煽情套話，加上詞表裡這本書自己的「禁用詞」。
BANNED = ['居然想哭', '這一刻他終於明白'] + list(WORDS['禁用詞'])
# "Backstage" words: the writer leaking pipeline vocabulary (foreshadowing, reader,
# file names...) into the story.  後台詞：寫手把流程用語寫進正文。
BACKSTAGE = ['會走的鐘', '鐘在它', '鐘在牠', '鐘在他', '這場戲的鐘', '伏筆', '伏笔', '主角團', '硬規則', '暫時壓著不寫', '暫不寫', '讀者', '人設', '人设.md', '设定.md', '封存']
# Canon characters the model drifts into (fan fiction): each entry has a name, its
# marker words and a hint. Any marker fails the chapter.
# 原作人物：寫同人時模型會把主角套成原作的某人；標誌詞出現一次就判不過
CANON = [(c.get('名字', ''), list(c.get('標誌', [])), c.get('說明', '')) for c in WORDS['原作人物']]
# Names the model often misspells: one misspelling fails the chapter.
# 人名、地名寫錯：模型常寫錯，寫錯一次就判不過
WRONG_NAMES = dict(WORDS['易錯名'])
# Protagonist and heroine names (empty = those checks are off).
# 主角、女主的名字（空的就不查跟他們有關的項）
HERO = WORDS['主角']
HEROINE = WORDS['女主']
# The protagonist written in the wrong register (e.g. cold and expressionless): each
# phrase in the same sentence as his name counts once.
# 主角被寫成冷面：這些詞和主角名同句出現就算一次
COLD_VOICE = alt(WORDS['主角冷面詞'])
COLD_LIMIT = WORDS['主角冷面上限']
# Words that don't belong in this book's world (e.g. sci-fi props in a low-tech world).
# 不屬於這個世界的東西（例如低科技世界裡的科幻道具）
SCI_FI = list(WORDS['不屬於這個世界'])
# Web-novel clichés.  網文套話。
CLICHES = ['嘴角勾起', '嘴角牽起', '弧度', '一抹', '瞳孔微縮', '瞳孔驟縮', '倒吸', '冷笑', '不可遏制', '如同鬼魅', '宛如', '彷彿', '鋼澆鐵鑄', '玩味']
# Max uses per 1,000 characters; above this a word has become a verbal tic.
# 每千字上限，超过说明用词在打卡
RATE_LIMITS = {'極': 3.0, '瞬間': 1.0, '甚至': 1.0, '乾脆': 0.8, '精準': 0.6, '死死': 0.4, '猛地': 0.8, '像是': 2.0}
# Simplified characters: the novel is written in traditional Chinese, and the model
# slips back into simplified.  簡體字表：小說用繁體，模型會滑回簡體。
SIMPLIFIED = set(
    '们这说时对发经过没进还会个为学国给长开关门问见现里后动车东两从让应声实头间'
    '刚吗么们样么钟铁钱银锁锅镜错长队阶际难项须顺预领头题颜风飞饭馆马驾验鱼鸟龙'
    '爱罢备贝笔边变标别宾补参层产尝场彻陈称迟冲虫处传闯词从达带单当党导灯敌递'
    '电动断对吨夺儿尔发飞废费纷坟奋愤丰凤妇复盖赶钢纲岗个巩构购顾关观广归龟柜'
    '过汉号轰后护华画话怀坏欢环还换唤黄挥辉汇会获机鸡积极级挤记际继价驾坚间艰'
    '拣检减见舰将奖讲酱胶阶节劲进尽惊竞旧剧据绝军开垦恳块宽矿亏扩腊蜡来栏蓝'
    '劳乐类离礼丽历连联炼粮两辆疗辽猎临邻铃灵岭刘龙楼录陆驴虑乱论罗骡妈蚂买卖'
    '满猫贸门梦弥觅绵庙灭鸣谋亩脑闹内拟鸟宁农浓诺欧盘赔喷鹏骗飘频凭苹扑铺齐骑岂'
    '启气迁签浅枪墙抢桥窍亲轻倾庆穷区驱权劝确让扰热认荣软锐闰润伞丧扫杀纱晒伤'
    '赏烧绍摄设绅审婶渗声胜湿师诗时实势视试适释书输术树帅双谁顺说丝饲耸诉肃虽'
    '随岁孙态坛叹汤烫涛讨腾誊题体屉条铁听厅头图团椭袜湾弯网韦违围为伟纬卫稳问窝'
    '无吴务雾牺习戏细虾吓鲜闲显险现献县线宪厢镶乡详响项萧销晓协胁写泻谢锌兴'
    '许续绪轩悬选学寻训讯询压鸦鸭哑亚严盐艳验阳养样钥药爷页业叶医仪遗亿忆艺议'
    '阴荫隐樱鹰营蝇赢拥佣优忧邮犹鱼渔语誉渊园员圆远愿约跃钥云运酝杂灾载赃'
    '脏凿枣灶责择则贼赠闸诈斋债毡盏斩辗崭栈战张涨帐账胀赵这针侦诊镇阵争证'
    '织职执纸挚掷质钟终种肿众诸烛嘱瞩铸驻专砖转赚桩装妆壮状锥浊总纵钻'
)

# Death words: nobody dies in this story, not even background characters. (死侍/死死/焊死 are unrelated words.)
# 死亡相關：主角團、配角、背景人物都不寫死亡。「死侍」「死死」「焊死」不在此列
DEATH = ['已經死了', '早就死了', '早死了', '去世', '過世', '逝世', '病逝', '歿', '殉職', '遇難',
         '身亡', '喪生', '陣亡', '斃命', '亡故', '死者', '屍體', '屍首', '遺體', '遺照', '遺孀', '遺言', '生前', '臨終']
# Moralizing / summary words banned in the last 200 characters (the model loves a wise closing line).
# 結尾最後 200 字裡不准出現的昇華、總結字眼
SCENERY_END = r'窗外|陽光|晨光|夕陽|落日|月光|光暈|夜色|微風|秋風|晚風|樹冠|林梢|湖面|松濤|落葉|日光|暮色|樹影|燈火'
ENDING_BANNED = ['終於明白', '終於懂', '這就是', '從此', '從今以後', '命運', '意義', '或許', '也許', '慢慢洇開']
# Injury words: if the chapter mentions one that memory's injury line lacks, ask for a cross-check.
# 傷型詞：章節裡出現、但 进度.md「傷勢」一行沒有的，提示核對
WOUND_TYPES = ['貫穿傷', '擦傷', '刀傷', '槍傷', '燒傷', '凍傷', '骨折', '脫臼', '血槽', '割傷', '咬傷', '挫傷', '內傷', '縫針', '縫線']
# Stock appearance phrases (hair, eyes, skin, hands) the model repeats every chapter.
# 外貌套話：髮色眸色、皮膚、手，模型每章都在重複
LOOKS = alt(WORDS['外貌套話'])
LOOKS_LIMIT = WORDS['外貌套話上限']
# Crowd clichés (whole room bursts out laughing / falls silent...).  群眾套話。
CROWD = r'整齊劃一|哄堂大笑|鴉雀無聲|全場譁然|一片譁然|唾沫橫飛|手舞足蹈|近乎癲狂|發出一聲慘叫|面面相覷|齊刷刷|倒抽一口冷氣'
# Soft adverbs the model sprinkles everywhere (gently, slowly, slightly...).  軟副詞。
ADVERBS = r'輕輕|淡淡|穩穩|緩緩|微微|漫不經心|慢條斯理'
# "Face switch" patterns: the narrator announcing a sudden turn from playful to cold.
# 一秒換臉的寫法。
FACE_SWITCH = r'(笑意|笑容|戲謔|散漫|懶散|漫不經心|玩世不恭)[^。，]{0,6}(收斂|斂去|褪去|消失|一收|收了起來)|收斂了[^。，]{0,6}(笑|戲謔|散漫|懶散|漫不經心)|神色一(凜|正|沉|肅)|臉色一(沉|冷)|眼神(一冷|驟冷|一凜|冷了下來|沉了下來|森寒)|深邃而冷峻|變得冷峻|眼神[^。，]{0,8}(變了|變得|徹底變)|氣勢[^。，]{0,4}(一變|驟變|陡變)|像換了(一個|個)人|判若兩人|整個人的氣質[^。，]{0,6}變'
# Generic gear words, and the pattern for a real model name (letters+digits, all-caps, model year).
# 裝備統稱，和「段落裡有型號」：英文字母加數字、全大寫縮寫、某年款、某式
GEAR = r'突擊步槍|自動步槍|狙擊步槍|衝鋒槍|霰彈槍|機槍|無人機|裝甲車|戰鬥機|運輸機|直升機|導彈|榴彈|火箭筒|潛艇|快艇'
MODEL = r'[A-Za-z]+[-\s]?\d+|[A-Z]{2,}|\d{2,4}年款|\d+式'
# Specs: model numbers or a number with a unit.
# 參數：型號、數值加單位
SPECS = r'[A-Z]{1,5}-?\d{1,4}[A-Z]?|\d+(?:\.\d+)?\s*(?:毫米|公分|公斤|噸|節|浬|馬力|千瓦|赫茲|轉|公升|毫升|度|兆帕|帕|伏|安培|倍)'
# Chapter length in CJK characters: below MIN fails; below TARGET or above MAX
# (unless --long) only warns.  字數：低於下限判不過；不到目標或超過上限只提醒。
MIN_CHARS = 9000
MAX_CHARS = 15000
TARGET_CHARS = 10000


def count_chars(text):
    """CJK character count.  數漢字。"""
    return len(re.findall(r'[一-鿿]', text))


# For reading clock times written in Chinese numerals.  讀中文鐘點用。
CN_DIGITS = {'零': 0, '〇': 0, '一': 1, '二': 2, '兩': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9}
TIME_RE = re.compile(r'(凌晨|清晨|早上|上午|中午|下午|傍晚|晚上|深夜|半夜)?([零〇一二兩三四五六七八九十]{1,3}|\d{1,2})點(半|整|([零〇一二三四五六七八九十]{1,3}|\d{1,2})分)?')


def cn_number(word):
    """'十二' -> 12, '3' -> 3 (small Chinese numerals only).  中文數字轉整數。"""
    if word.isdigit():
        return int(word)
    if '十' in word:
        left, _, right = word.partition('十')
        return (CN_DIGITS.get(left, 1) if left else 1) * 10 + (CN_DIGITS.get(right, 0) if right else 0)
    value = 0
    for char in word:
        value = value * 10 + CN_DIGITS.get(char, 0)
    return value


def narration_times(text):
    """Clock times in narration only (dialogue often mentions future times), as
    minutes since midnight; used to catch time running backwards in a chapter.
    只看敘述句裡的鐘點（對話裡常說未來的時間），換成當天分鐘數。"""
    times = []
    last_period = None
    for line in text.splitlines():
        line = re.sub(r'「[^」]*」', '', line)
        for match in TIME_RE.finditer(line):
            period, hour_word, minute_part, minute_word = match.groups()
            if not period and not minute_part:
                continue  # 單獨的「一點」「零點」多半是「一點點」「零點四秒」
            hour = cn_number(hour_word)
            if hour > 24:
                continue
            if period:
                last_period = period
            elif last_period in ('下午', '傍晚', '晚上', '深夜'):
                period = last_period
            if period in ('下午', '傍晚', '晚上', '深夜') and hour < 12:
                hour += 12
            if period == '中午' and hour < 6:
                hour += 12
            minute = 30 if minute_part == '半' else cn_number(minute_word) if minute_word else 0
            times.append((hour * 60 + minute, match.group(0)))
    return times


def repeated_phrases(text, size=14, limit=3):
    """14-character runs that appear 3+ times: the model looping on itself.  重複三次以上的 14 字片段。"""
    body = re.sub(r'[^一-鿿]', '', text)
    counts = {}
    for i in range(0, len(body) - size + 1):
        chunk = body[i:i + size]
        counts[chunk] = counts.get(chunk, 0) + 1
    return [chunk for chunk, n in counts.items() if n >= limit]


def sealed_keywords():
    """Keywords of each sealed plot thread in 设定/封存.md; these threads must not be mentioned.
    封存.md 裡每條線的「關鍵詞」，回傳 [(線名, 詞), ...]。"""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    result, current = [], None
    try:
        with open(os.path.join(root, '设定', '封存.md'), encoding='utf-8') as handle:
            for line in handle:
                if line.startswith('## '):
                    current = line[3:].strip()
                elif current and line.lstrip('- ').startswith('關鍵詞'):
                    words = re.split(r'[、，,\s]+', line.split('：', 1)[-1].strip())
                    result += [(current, word) for word in words if word]
    except OSError:
        pass
    return result


def wound_line():
    """The injury line from 记忆/进度.md, or None.  进度.md 裡的傷勢那一行。"""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        with open(os.path.join(root, '记忆', '进度.md'), encoding='utf-8') as handle:
            for line in handle:
                if line.lstrip('- ').startswith('傷勢'):
                    return line
    except OSError:
        pass
    return None


def check(text, long_mode=False, no_heroine=False, wrap=False, fed='', prev=''):
    """Run every rule. `prev` is the previous chapter's text (for repeated gags).
    Returns (character count, problems, warnings).  跑全部檢查，回傳 (字數, FAIL, WARN)。"""
    problems = []
    warnings = []
    for word in DEATH:
        hits = text.count(word)
        if hits:
            problems.append(f'寫到死亡「{word}」出現 {hits} 次，改成失蹤、退居、沒回家一類')
    for name, marks, hint in CANON:
        for word in marks:
            hits = text.count(word)
            if hits:
                problems.append(f'寫成了原作的{name}：「{word}」出現 {hits} 次。{hint}'.rstrip('。') + '。')
    for wrong, right in WRONG_NAMES.items():
        hits = text.count(wrong)
        if hits:
            problems.append(f'寫錯了：「{wrong}」出現 {hits} 次，應寫「{right}」')
    # A form of address only some people use: allowed only if the paragraph also has the context word.
    # 只有某些人才用的稱呼：同一段裡沒有「同段要有」的詞就是用錯了
    for rule in WORDS['稱呼限定']:
        word, need = rule.get('詞', ''), rule.get('同段要有', '')
        bad = [p for p in text.split('\n') if word and word in p and need not in p]
        if bad:
            problems.append(f'「{word}」用錯了地方 {len(bad)} 段：{rule.get("說明", "")}')
    # A character described with a body type they don't have (within one sentence).
    # 人物外形寫錯（同一句裡）
    for rule in WORDS['外形不符']:
        who, wrong = rule.get('人物', ''), alt(rule.get('不該有', []))
        if not who or not wrong:
            continue
        for match in re.finditer(rf'{re.escape(who)}[^。！？\n]{{0,30}}(?:{wrong})|(?:{wrong})[^。！？\n]{{0,10}}{re.escape(who)}', text):
            problems.append(f'{who}外形寫錯：「{match.group(0)}」。{rule.get("說明", "")}')
    if HERO:
        traits = alt(WORDS['主角不該有'])
        if traits:
            for match in re.finditer(rf'{re.escape(HERO)}[^。！？\n]{{0,20}}(?:{traits})|(?:{traits})[^。！？\n]{{0,8}}{re.escape(HERO)}', text):
                warnings.append(f'{HERO}和「{match.group(0)}」寫在一句裡；{HERO}沒有這個，若寫他有要改')
        cold = []
        for x in re.split(r'[。！？\n]', text):
            hit = re.search(COLD_VOICE, x) if COLD_VOICE and HERO in x else None
            if hit:
                cold.append(x[max(0, hit.start() - 12):hit.end() + 6])
        if len(cold) > COLD_LIMIT:
            warnings.append(f'{HERO}被寫成冷面：冷描寫 {len(cold)} 處，上限 {COLD_LIMIT}，例：「{cold[0]}」。照 设定/人设.md 改成他自己的口氣')
        elif len(cold) > 2:
            warnings.append(f'{HERO}冷描寫 {len(cold)} 處，偏多，例：「{cold[0]}」')
        asks = len(re.findall(rf'」{re.escape(HERO)}問。', text))
        stiff = re.findall(rf'{re.escape(HERO)}(?:下令|叮囑道|匯報|沉聲道)', text)
        if asks >= 3:
            warnings.append(f'「……」{HERO}問。出現 {asks} 次，{HERO}只在提問，像審訊官；讓他問得帶態度')
        if stiff:
            warnings.append(f'公文腔「{stiff[0]}」等 {len(stiff)} 處，{HERO}不這樣說話')
    narration = re.sub(r'「[^」]*」', '', text)
    bangs = narration.count('！')
    if bangs / max(count_chars(text) / 1000, 1) > 0.8:
        warnings.append(f'敘述句裡用了 {bangs} 個驚嘆號，旁白不喊，驚嘆號只留在對話裡')
    her = heroine_re()
    if her:
        seen = len(re.findall(her, text))
        if seen < 3 and not no_heroine:
            problems.append(f'{HEROINE}整章只出現 {seen} 次，每章要有一段{HERO or "主角"}和{HEROINE}兩人的戲；讀者說了這章{HEROINE}不在場，就加 --no-heroine 重跑，不要硬加')
    if her and HERO and not no_heroine:
        together = [x for x in text.split('\n') if re.search(her, x) and HERO in x]
        medical = [x for x in together if re.search(r'傷口|繃帶|敷料|止血|測溫|體溫|注射', x)]
        if len(medical) > 3:
            warnings.append(f'{HERO}和{HEROINE}同框的段落裡 {len(medical)} 段在處理傷口，{HEROINE}不是護士，甜換別的入口')
        # Search per paragraph, not adjacent words: when we required adjacency, the model stuffed in phrases just to pass the check.
        # 按段落找，不要求主角名緊挨著動作：之前要求緊挨，模型就硬塞「，某某順著她…」湊檢查
        kind = re.compile(r'替她|給她|遞給她|幫她|讓著她|順著她|由著她|牽|拉住她|她的頭髮|給' + re.escape(HEROINE))
        if not any(HERO in para and kind.search(para) for para in text.split('\n')):
            warnings.append(f'{HERO}沒有主動對{HEROINE}好的地方，甜只有單向；照 设定/人设.md 加一處')
    if HERO:
        plain = re.sub(r'「[^」]*」', '「」', text)
        doubled = [x.strip()[:30] for x in re.split(r'[。！？\n]', plain) if x.count(HERO) >= 2]
        if len(doubled) >= 2:
            warnings.append(f'一句裡「{HERO}」出現兩次 {len(doubled)} 處，例：「{doubled[0]}」；第二個改成「他」或刪掉')
    # Nicknames: fine a few times, a tic when every other line.
    # 暱稱、調侃的叫法：偶爾用可以，用多了就成口癖
    for rule in WORDS['暱稱上限']:
        word = rule.get('詞', '')
        if not word:
            continue
        hits, warn_over, fail_at = text.count(word), rule.get('提醒超過', 0), rule.get('判不過達到', 0)
        if fail_at and hits >= fail_at:
            problems.append(f'「{word}」出現 {hits} 次；這種叫法全章最多 {max(fail_at - 1, 1)} 次，其餘改回本名')
        elif warn_over and hits > warn_over:
            warnings.append(f'「{word}」出現 {hits} 次；全章 {warn_over} 次以內就夠')
    # Things with fixed properties in this world (an electric car has no exhaust...): the
    # forbidden detail in the same paragraph as the thing is a mistake.
    # 世界裡性質固定的東西（純電車沒有排氣管……）：同一段裡出現不該有的細節就是寫錯了
    for rule in WORDS['物件衝突']:
        thing, wrong = rule.get('物件', ''), rule.get('同段不該有', '')
        if not thing or not wrong:
            continue
        found = [m.group(0) for para in text.split('\n') if thing in para
                 for m in re.finditer(r'(?<![沒冇無不])(%s)' % wrong, para)]
        if found:
            warnings.append(f'{thing}寫錯了：同一段裡寫了「{"、".join(sorted(set(found)))}」。{rule.get("說明", "")}')
    # Characters don't know they are in a novel: no chapter numbers or "last chapter" in the prose (title line excepted).
    # 人物不知道自己在小說裡：正文（標題行以外）不准出現章號和「上一章」這類說法
    body = text.split('\n', 1)[1] if text.startswith('第') else text
    meta = re.findall(r'第\s*[0-9０-９一二三四五六七八九十百]+\s*章|上一章|前一章|前幾章|前面幾章|下一章|本章|[一二兩三四五六七八九十幾0-9]+章之內', body)
    if meta:
        problems.append(f'正文裡寫了章號或「上一章」這類話：「{meta[0]}」等 {len(meta)} 處；人物不知道自己在小說裡，改成具體的時間或事件（例如「在老家那天」）')
    friends = alt(WORDS['熟人'])
    if friends and HERO:
        cowed = [m.group(0) for m in re.finditer(r'(%s)[^。！？\n]{0,25}(閉上了嘴|規規矩矩|不敢多|臉色發黑|臉色一白|縮了縮脖子|噤若寒蟬)' % friends, text)]
        if cowed:
            warnings.append(f'熟人被寫成怕{HERO}的下人 {len(cowed)} 處，例：「{cowed[0]}」；熟人對他要隨性，見 设定/人设.md')
    # Style (warnings only): Gemini's web-novel voice, stock looks, paragraphs stuffed with specs.
    # 文風（只提醒）：Gemini 自己的網文腔，外貌套話和一段堆參數
    looks = re.findall(LOOKS, text) if LOOKS else []
    if len(looks) > LOOKS_LIMIT:
        top = sorted(set(looks), key=looks.count, reverse=True)[:4]
        warnings.append(f'外貌套話 {len(looks)} 處（{"、".join(top)}），上限 {LOOKS_LIMIT}；人物長相讀者早知道了，換成這一刻的動作')
    piled = [para.strip()[:24] for para in text.split('\n') if len(re.findall(SPECS, para)) >= 4]
    if piled:
        warnings.append(f'一段裡堆了四個以上參數 {len(piled)} 處，例：「{piled[0]}」；參數只留後面用得上的一個')
    # Instant mood switch: joking one sentence, then the narrator announces his "smile vanished, eyes went cold".
    # 一秒換臉：主角前一句嬉皮笑臉，下一句旁白宣佈他「笑意收斂、眼神一冷」
    faces = [x.strip()[:30] for x in re.split(r'[。！？\n]', re.sub(r'「[^」]*」', '', text))
             if re.search(FACE_SWITCH, x)]
    if len(faces) >= 1:
        problems.append(f'{HERO or "主角"}一秒換臉 {len(faces)} 處，例：「{faces[0]}」；正經起來寫在動作和話上（話變短、煙掐了），臉不換，見 设定/人设.md')
    # Unnamed things: a paragraph says only "assault rifle" or "drone" with no actual model.
    # 東西沒名字：段落裡只有「突擊步槍」「無人機」這種統稱，沒有任何型號
    vague = sorted({w for para in text.split('\n') for w in re.findall(GEAR, para) if not re.search(MODEL, para)})
    if len(vague) >= 3:
        problems.append(f'裝備只寫了統稱：{"、".join(vague)}；第一次出場寫具體的現役型號（HK416、UH-60 這種），見 文风/卡片.md')
    elif vague:
        warnings.append(f'裝備只寫了統稱：{"、".join(vague)}；第一次出場寫具體型號')
    codes = re.findall(r'[A-Z]{2,}(?:-[A-Z0-9]{2,}){2,}', text)
    if len(codes) > 3:
        warnings.append(f'編號代碼念了 {len(codes)} 次（{"、".join(sorted(set(codes))[:3])}）；說一次就夠，之後用人話叫它')
    # Office-paperwork jokes (expense claims, forms, approvals): the reader said every chapter had them.
    # 公事梗：報銷、填表、審批……讀者說每章都在吐槽這些
    office = re.findall(r'報銷|填表|審批|折舊|預算|發票|核銷|授權|核驗|責任報告|督察', text)
    if len(office) >= 4:
        problems.append(f'公事梗 {len(office)} 處（{"、".join(sorted(set(office)))}）；笑點從{HERO or "主角"}自己身上來（出糗、嘴硬、被坑），不拿報銷、審批、督察這類公事寫戲，見 设定.md')
    elif len(office) >= 2:
        warnings.append(f'公事梗 {len(office)} 處（{"、".join(sorted(set(office)))}）；別每章都吐槽報銷審批')
    crowd = re.findall(CROWD, text)
    if len(crowd) >= 3:
        warnings.append(f'群體反應像動畫片 {len(crowd)} 處（{"、".join(sorted(set(crowd))[:4])}）；旁人是正常人，各忙各的，見 AGENTS.md 第 14 條')
    elif crowd:
        warnings.append(f'群體反應誇張：{"、".join(sorted(set(crowd)))}；旁人是正常人')
    adverbs = len(re.findall(ADVERBS, text))
    if adverbs / max(count_chars(text) / 1000, 1) > 2:
        warnings.append(f'「輕輕」「淡淡」這類副詞 {adverbs} 次，每千字超過 2 個；動作寫準了就不用副詞墊，見 文风/卡片.md')
    nar = [x for x in re.split(r'[。！？\n]', re.sub(r'「[^」]*」', '', text)) if count_chars(x) > 1]
    if nar and sum(map(count_chars, nar)) / len(nar) > 34:
        warnings.append(f'旁白平均一句 {sum(map(count_chars, nar)) // len(nar)} 字，偏長；長句蓄壓可以，但要長短交錯。拆句用逗號斷開，不要拿句號把一句話切碎')
    narration = re.sub(r'「[^」]*」', '', text)
    periods, commas = narration.count('。'), narration.count('，')
    if periods > 80 and periods > commas:
        problems.append(f'旁白句號 {periods} 個、逗號只有 {commas} 個：一句話被句號切成了碎片（「長髮挽在腦後。用一枚髮夾固定著。」）。'
                        '一個意思沒說完就用逗號接著，句號只放在一句話真正說完的地方')
    summary = re.findall(r'(?:^|(?<=[。！？\n]))\s*(沒有[^，。「」\n]{1,16}，(?:也)?沒有[^，。「」\n]{1,16})', narration, re.M)
    if summary:
        problems.append(f'總結句 {len(summary)} 處（「{summary[0]}……」）：旁白不替讀者總結「沒有任務沒有警報，只有……」，刪掉，停在動作或對白上')
    # A nickname only one character uses: in a quote, in a paragraph with one of the
    # people who must not use it, and without the one who does, it is wrong.
    # 只有某個人用的叫法：出現在引號裡，同段有「不該出自」的人、沒有「只有誰叫」的人，就是叫錯了
    for rule in WORDS['專屬叫法']:
        word, owner, others = rule.get('詞', ''), rule.get('只有誰叫', ''), alt(rule.get('不該出自', []))
        if not word or not others:
            continue
        for para in text.split('\n'):
            for quote in re.findall(r'「[^」]*%s[^」]*」' % re.escape(word), para):
                if re.search(others, para) and (not owner or owner not in para):
                    problems.append(f'「{word}」叫錯了人：「{quote[:24]}」。{rule.get("說明", "")}')
    # Gags reused from the previous chapter: 1-2 is a warning, 3 or more fails.
    # 上一章用過的小梗這章又用：連用一兩個提醒，三個以上判不過
    if prev:
        again = sorted(set(gags_found(prev)) & set(gags_found(text)))
        if len(again) >= 3:
            problems.append(f'上一章的小梗這章又用了 {len(again)} 個（{"、".join(again)}）；同一個梗不連著兩章用，換這章自己的笑點和小動作，見 规则.md')
        elif again:
            warnings.append(f'上一章的小梗這章又用了：{"、".join(again)}；同一個梗不連著兩章用')
    if fed:
        plain = lambda t: re.sub(r'[^一-鿿]', '', t)
        source, body = plain(fed), plain(text)
        chunks = {source[i:i + 12] for i in range(len(source) - 11)}
        copied = sorted({body[i:i + 12] for i in range(len(body) - 11)} & chunks)
        if copied:
            warnings.append(f'照抄了喂進去的文風段落：「{copied[0]}」等 {len(copied)} 處，那些段落只學寫法')
    wrap_words = re.findall(r'落下了?帷幕|畫上了?句號|塵埃落定|標誌著這場|至此徹底|結案報告|已經?徹底崩潰', text)
    if not wrap and (wrap_words or re.search(r'完結|終章|大結局', text[:40])):
        warnings.append(f'像在寫全書完結：{"、".join(sorted(set(wrap_words))) or "章名"}；讀者沒說要結局就別收線，伏筆要在戲裡收，見 规则.md「不要自己寫完結」')
    for thread, word in sealed_keywords():
        hits = text.count(word)
        if hits:
            problems.append(f'寫到了封存的{thread}：「{word}」出現 {hits} 次，這條線讀者還沒讓寫')
    tail = text.rstrip()[-200:]
    scenery = re.findall(SCENERY_END, text.rstrip()[-150:])
    if len(scenery) >= 3:
        problems.append(f'結尾又收在窗外的景上（{"、".join(scenery)}）；換一種收法：一句對白、一個動作、一個沒說完的念頭、一個小鉤子，見 规则.md')
    elif len(scenery) == 2:
        warnings.append(f'結尾偏景物收尾（{"、".join(scenery)}），別每章都這樣收')
    for word in ENDING_BANNED:
        if word in tail:
            warnings.append(f'結尾昇華「{word}」，結尾停在動作、對視或靜物上')
    ending = text.rstrip()[-1:] if text.strip() else ''
    if ending and ending not in '。」！？…』）—':
        problems.append(f'結尾停在「{text.rstrip()[-10:]}」，像是沒寫完，補完最後一句')
    times = narration_times(text)
    for (before, label_a), (after, label_b) in zip(times, times[1:]):
        if after < before and before - after < 12 * 60:
            warnings.append(f'時間倒流：「{label_a}」之後出現「{label_b}」，核對時間線')
    repeats = repeated_phrases(text)
    if repeats:
        warnings.append(f'同一段話重複 3 次以上：「{repeats[0]}」等 {len(repeats)} 處，刪掉重複的')
    wounds = wound_line()
    if wounds:
        for word in WOUND_TYPES:
            if word in text and word not in wounds:
                warnings.append(f'傷型「{word}」不在 进度.md 傷勢裡，若是主角的傷要改回原傷型')
    for word in BANNED:
        hits = text.count(word)
        if hits:
            problems.append(f'禁用詞「{word}」出現 {hits} 次')
    for label, words in (('後台信息漏進正文', BACKSTAGE), ('科幻詞', SCI_FI), ('套話', CLICHES)):
        for word in words:
            hits = text.count(word)
            if hits:
                warnings.append(f'{label}「{word}」出現 {hits} 次')
    fullwidth = re.findall(r'[０-９Ａ-Ｚａ-ｚ]', text)
    if fullwidth:
        warnings.append(f'全形英數 {len(fullwidth)} 個，改成半形')
    thousands = max(count_chars(text) / 1000, 1)
    for word, limit in RATE_LIMITS.items():
        hits = text.count(word)
        if hits / thousands > limit:
            warnings.append(f'「{word}」用了 {hits} 次，上限每千字 {limit} 次')
    # 里 is correct traditional Chinese in 公里/英里/海里/里程/鄰里; skip those in the simplified scan.
    # 「公里」「英里」「海里」「里程」「鄰里」裡的「里」繁體本來就這麼寫
    scan = re.sub(r'(公|英|海|千|萬|鄰|故|鄉|德)里|里程|里數', '', text)
    found = sorted({char for char in scan if char in SIMPLIFIED})
    if found:
        problems.append('疑似簡體字：' + ''.join(found))
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    separators = sum(1 for line in lines if re.fullmatch(r'[-—–*＊=~·•]{3,}', line))
    if separators > 2:
        warnings.append(f'分界線 {separators} 道，上限 2 道')
    total = count_chars(text)
    if total < MIN_CHARS:
        problems.append(f'字數 {total}，低於 {MIN_CHARS}；加一到兩場有事發生的戲，不要拉長已寫的場')
    elif total < TARGET_CHARS:
        warnings.append(f'字數 {total}，剛過底線；目標 {TARGET_CHARS} 到 {MAX_CHARS}，{MIN_CHARS} 是底線不是目標')
    if total > MAX_CHARS and not long_mode:
        warnings.append(f'字數 {total}，高於 {MAX_CHARS}')
    half = len(text) // 2
    first, second = count_chars(text[:half]), count_chars(text[half:])
    if first and second / first < 0.8:
        warnings.append(f'後半明顯縮水：前半 {first} 字，後半 {second} 字')
    return total, problems, warnings


def main():
    args = sys.argv[1:]
    long_mode = '--long' in args
    no_heroine = '--no-heroine' in args or '--no-ling' in args  # --no-ling：舊名，保留相容 / old name kept for compatibility
    wrap = '--wrap' in args
    fed = ''
    if '--fed' in args:
        i = args.index('--fed')
        try:
            with open(args[i + 1], encoding='utf-8') as handle:
                fed = handle.read()
        except (IndexError, OSError):
            pass
        del args[i:i + 2]
    args = [arg for arg in args if arg not in ('--long', '--no-heroine', '--no-ling', '--wrap')]
    if len(args) != 1:
        print('用法：python3 tools/check.py [--long] [--no-heroine] [--wrap] [--fed 文件] 章節文件')
        print('  --long：讀者說了「寫多點」時用，不設字數上限')
        print('  --no-heroine：讀者說了這章女主不在場時用，不查女主的出場和兩人的戲（舊名 --no-ling 也認）')
        print('  --wrap：讀者說了這章把劇情寫完、不留扣子時用，不查完結腔')
        print('  --fed 文件：這章喂進去的文風段落，查有沒有照抄')
        return 2
    with open(args[0], encoding='utf-8') as handle:
        text = handle.read()
    # Find the previous chapter in the same folder, for the repeated-gag check.
    # 在同一個資料夾找上一章，給連章小梗檢查用。
    prev = ''
    m = re.match(r'第(\d+)章', os.path.basename(args[0]))
    if m:
        folder = os.path.dirname(os.path.abspath(args[0]))
        want = f'第{int(m.group(1)) - 1:03d}章'
        for name in sorted(os.listdir(folder)):
            if name.startswith(want) and name.endswith('.txt'):
                with open(os.path.join(folder, name), encoding='utf-8') as handle:
                    prev = handle.read()
                break
    total, problems, warnings = check(text, long_mode, no_heroine, wrap, fed, prev)
    print(f'字數：{total}')
    for problem in problems:
        print('FAIL', problem)
    for warning in warnings:
        print('WARN', warning)
    if not problems:
        print('PASS')
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
