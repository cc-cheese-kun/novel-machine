"""Recurring gags the writer model overuses.

Left to itself, the model reuses the same small joke chapter after chapter
(in the original project, one "forgot the lighter, she hands him one" gag ran
three chapters in a row). check.py compares this chapter with the previous one
and flags gags that appear in both; compose.py lists the previous chapter's gags
so the writer avoids them.
The gag table itself is per book: 「梗表」 in 设定/检查词表.json, one entry per
gag, a human-readable name -> a regex. When you notice a new gag showing up
every chapter, add a line there.

反覆用的小梗：寫手很容易章章都用一遍（原項目裡「忘帶打火機、她遞火」連用了三章）。
check.py 拿這一章和上一章比，連著出現就報；compose.py 把上一章用過的列給寫手。
梗表是每本書自己的：设定/检查词表.json 的「梗表」，一行一個：梗的說法 → 正則。新發現章章都在用的梗，往那裡加一行。
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wordlist import WORDS

GAGS = dict(WORDS['梗表'])


def found(text):
    """Return the names of every gag that appears in `text`.  返回 text 裡出現的梗名。"""
    return [name for name, pattern in GAGS.items() if re.search(pattern, text)]
