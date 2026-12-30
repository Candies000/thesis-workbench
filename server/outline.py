# -*- coding: utf-8 -*-
"""把用户输入的大纲文本解析成章节树。

支持两类常见写法（可混用）：

1. 编号式
       摘要
       第1章 绪论
       1.1 研究背景与意义
       1.1.1 国内研究现状
       参考文献
2. Markdown 标题式
       # 第1章 绪论
       ## 1.1 研究背景
       ### 1.1.1 国内研究现状

解析规则尽量宽容：识别不出层级的行按「章」处理，编号不规范的行也不会报错，
解析结果会回显给用户确认、修改后再进入写作。
"""
from __future__ import annotations

import re

from models import SPECIAL_KEYWORDS, Section

# 章：第1章 / 第一章 / 一、 / 1 绪论
_RE_CHAPTER = re.compile(
    r'^(?:第\s*[0-9一二三四五六七八九十]+\s*[章篇部分]\s*|[0-9]{1,2}\s*[、.．]\s*'
    r'|[一二三四五六七八九十]+\s*[、.．]\s*)(?P<title>.+)$')
# 节：1.1 标题
_RE_SECTION = re.compile(r'^(?P<num>\d{1,2}\.\d{1,2})\s*[、.．]?\s*(?P<title>.+)$')
# 条：1.1.1 标题
_RE_ITEM = re.compile(r'^(?P<num>\d{1,2}\.\d{1,2}\.\d{1,2})\s*[、.．]?\s*(?P<title>.+)$')
_RE_MD = re.compile(r'^(?P<hashes>#{1,6})\s*(?P<title>.+?)\s*#*$')
_RE_BULLET = re.compile(r'^[-*+•]\s+(?P<title>.+)$')
# 「1.1 研究背景」这类行尾的备注：标题（备注：xxx）
_RE_NOTE = re.compile(r'[（(]\s*(?:备注|说明|要点|写作要点)\s*[：:]\s*(?P<note>.+?)\s*[)）]\s*$')
# 「1.1 研究背景 [800字]」
_RE_WORDS = re.compile(r'[\[【]\s*(?:约)?\s*(?P<words>\d{3,5})\s*字?\s*[\]】]\s*$')


def _strip_decorations(text: str) -> tuple[str, str | None, int | None]:
    """剥离行尾的字数标注与备注，返回 (标题, 备注, 目标字数)。"""
    note = None
    words = None
    m = _RE_NOTE.search(text)
    if m:
        note = m.group('note').strip()
        text = text[:m.start()].strip()
    m = _RE_WORDS.search(text)
    if m:
        words = int(m.group('words'))
        text = text[:m.start()].strip()
    return text.strip(), note, words


def _is_special(title: str) -> bool:
    t = title.lower()
    return any(k in t for k in SPECIAL_KEYWORDS)


def parse_outline(raw: str) -> list[Section]:
    """解析大纲文本，返回顶层章节列表（章与特殊区段同级）。"""
    sections: list[Section] = []
    counters = {'ch': 0, 'sec': 0, 'item': 0}
    current_chapter: Section | None = None
    current_section: Section | None = None

    for line in raw.replace('\r\n', '\n').replace('\r', '\n').split('\n'):
        line = line.strip()
        if not line or line.startswith('//') or line.startswith(';'):
            continue
        # 整行注释
        if line.startswith('#') and not _RE_MD.match(line):
            continue

        md = _RE_MD.match(line)
        if md:
            level = len(md.group('hashes'))
            body = md.group('title').strip()
        else:
            bullet = _RE_BULLET.match(line)
            body = bullet.group('title').strip() if bullet else line
            level = None

        title, note, words = _strip_decorations(body)
        if not title:
            continue

        # 判定层级
        if level is None:
            if _RE_ITEM.match(title):
                level = 3
            elif _RE_SECTION.match(title):
                level = 2
            elif _RE_CHAPTER.match(title) or _is_special(title):
                level = 1
            else:
                level = 1
        else:
            level = min(max(level, 1), 3)
            # Markdown 写了 ## 但内容其实是「1.1 xxx」，按编号修正
            if _RE_ITEM.match(title):
                level = 3
            elif _RE_SECTION.match(title):
                level = 2

        special = _is_special(title)

        if level >= 3:
            counters['item'] += 1
            sec = Section(id=f'item{counters["item"]}', title=title, level=3,
                          target_words=words, notes=note)
            parent = current_section or current_chapter
            if parent is None:
                counters['ch'] += 1
                current_chapter = Section(id=f'ch{counters["ch"]}',
                                          title='（未命名章）', level=1)
                sections.append(current_chapter)
                parent = current_chapter
            parent.children.append(sec)
            continue

        if level == 2:
            counters['sec'] += 1
            sec = Section(id=f'sec{counters["sec"]}', title=title, level=2,
                          target_words=words, notes=note)
            if current_chapter is None:
                counters['ch'] += 1
                current_chapter = Section(id=f'ch{counters["ch"]}',
                                          title='（未命名章）', level=1)
                sections.append(current_chapter)
            current_chapter.children.append(sec)
            current_section = sec
            continue

        # level == 1
        counters['ch'] += 1
        ch = Section(id=f'ch{counters["ch"]}', title=title,
                     level=0 if special else 1,
                     target_words=words, notes=note)
        sections.append(ch)
        current_chapter = ch
        current_section = None

    _renumber(sections)
    return sections


def _renumber(sections: list[Section]) -> None:
    """按实际顺序统一重排编号与 id（第N章 / N.M / N.M.K）。

    编号一律以解析后的真实顺序为准：用户写的「第5章」如果实际排在第 3 位，
    会被改写成「第3章」，避免正文引用与目录对不上。
    """
    chapter_no = 0
    special_no = 0
    for top in sections:
        if top.is_special:
            special_no += 1
            top.id = f'sp{special_no}'
            continue
        chapter_no += 1
        top.id = f'ch{chapter_no}'
        top.title = f'第{chapter_no}章　{_bare(top.title, _RE_CHAPTER)}'
        for i, sec in enumerate(top.children, 1):
            sec.id = f'ch{chapter_no}.{i}'
            sec.title = f'{chapter_no}.{i}　{_bare(sec.title, _RE_SECTION)}'
            for j, item in enumerate(sec.children, 1):
                item.id = f'ch{chapter_no}.{i}.{j}'
                item.title = f'{chapter_no}.{i}.{j}　{_bare(item.title, _RE_ITEM)}'


def _bare(title: str, pattern: re.Pattern) -> str:
    """去掉标题里已有的编号前缀，取纯标题文字。"""
    m = pattern.match(title.strip())
    name = m.group('title').strip() if m else title.strip()
    return re.sub(r'^第\s*[0-9一二三四五六七八九十]+\s*[章篇部分]\s*', '', name).strip() or name


def outline_to_text(sections: list[Section], indent: str = '    ') -> str:
    """把章节树还原成大纲文本（用于回显、编辑、喂给提示词）。"""
    lines: list[str] = []

    def walk(sec: Section, depth: int) -> None:
        pad = indent * depth
        extra = ''
        if sec.target_words:
            extra += f' [{sec.target_words}字]'
        if sec.notes:
            extra += f'（备注：{sec.notes}）'
        lines.append(f'{pad}{sec.title}{extra}')
        for c in sec.children:
            walk(c, depth + 1)

    for s in sections:
        walk(s, 0)
    return '\n'.join(lines)


def distribute_words(sections: list[Section], total: int,
                     conclusion_title: str = '结论') -> None:
    """把总字数分配到「叶子节点」（没有子节的节/条），再逐层向上汇总。

    规则：
    - 结论章按学校口径固定约 800 字（该章叶子节点均分 800）。
    - 已显式标注字数的节点不参与均分，只从总额里扣除。
    - 其余叶子节点均分剩余字数，单节点下限 300 字。
    """
    chapters = [s for s in sections if s.level == 1 and not s.is_special]
    if not chapters:
        return

    def leaves(sec: Section) -> list[Section]:
        if not sec.children:
            return [sec]
        out: list[Section] = []
        for c in sec.children:
            out.extend(leaves(c))
        return out

    def rollup(sec: Section) -> int:
        if not sec.children:
            return sec.target_words or 0
        n = sum(rollup(c) for c in sec.children)
        sec.target_words = n
        return n

    flex_leaves: list[Section] = []
    specified = 0
    for ch in chapters:
        ls = leaves(ch)
        is_conclusion = conclusion_title in ch.title
        for leaf in ls:
            if leaf.target_words:
                specified += leaf.target_words
            elif is_conclusion:
                leaf.target_words = max(int(800 / max(len(ls), 1)), 200)
            else:
                flex_leaves.append(leaf)

    if flex_leaves:
        remain = max(total - specified, 1000)
        per = max(int(remain / len(flex_leaves)), 300)
        for leaf in flex_leaves:
            leaf.target_words = per

    for ch in chapters:
        rollup(ch)
