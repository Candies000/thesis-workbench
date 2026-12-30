# -*- coding: utf-8 -*-
"""轻量标记 → 结构化块。Word 与 LaTeX 两路导出共用这一份解析结果。

块类型：

    ('h2', '研究背景')                     节标题
    ('h3', '数据来源')                     条标题
    ('p',  '段落文字……[1]')                 正文段落
    ('fig', '图2-1 系统架构图', '说明')      图占位
    ('tab', '表3-1 变量定义', '说明')        表占位
"""
from __future__ import annotations

import re

_RE_H2 = re.compile(r'^##\s+(?P<t>.+?)\s*$')
_RE_H3 = re.compile(r'^###\s+(?P<t>.+?)\s*$')
_RE_FIG = re.compile(r'^\{\{FIGURE:(?P<cap>[^:：]*)[:：](?P<desc>.*)\}\}$')
_RE_TAB = re.compile(r'^\{\{TABLE:(?P<cap>[^:：]*)[:：](?P<desc>.*)\}\}$')
# 行内引用占位 [1] / [1,2] / [1-3]
RE_CITE = re.compile(r'\[(\d+(?:\s*[-–,，]\s*\d+)*)\]')

# 章末「待补清单」分隔线：写作模型在正文后输出 `----` 再列清单，
# 导出时只取分隔线之前的正文。
SEP = '----'


def strip_checklist(content: str) -> str:
    """去掉章末待补清单（含分隔线），只保留正文。"""
    idx = content.find(f'\n{SEP}')
    if idx < 0:
        if content.lstrip().startswith(SEP):
            return ''
        return content
    return content[:idx].rstrip()



_RE_HEADING_NUM = re.compile(r'^(?P<num>(?:\d+\.)*\d+)\s*[、.．]?\s*(?P<name>.*)$')


def normalize_heading(text: str) -> str:
    """统一标题编号与标题文字之间的分隔：编号 + 全角空格 + 标题。

    写作模型有时写「1.1 研究背景」（半角空格），有时写「1.1　研究背景」（全角），
    导出时统一成全角，与大纲解析器的写法保持一致。
    """
    m = _RE_HEADING_NUM.match(text.strip())
    if not m:
        return text.strip()
    name = m.group('name').strip()
    return f"{m.group('num')}\u3000{name}" if name else m.group('num')


def parse(content: str) -> list[tuple]:
    """把一段标记文本解析成块列表。"""
    content = strip_checklist(content)
    blocks: list[tuple] = []
    para: list[str] = []

    def flush() -> None:
        if para:
            text = ' '.join(x.strip() for x in para).strip()
            if text:
                blocks.append(('p', text))
            para.clear()

    for raw in content.replace('\r\n', '\n').split('\n'):
        line = raw.rstrip()
        if not line.strip():
            flush()
            continue
        stripped = line.strip()
        m = _RE_H3.match(stripped)
        if m:
            flush()
            blocks.append(('h3', normalize_heading(m.group('t'))))
            continue
        m = _RE_H2.match(stripped)
        if m:
            flush()
            blocks.append(('h2', normalize_heading(m.group('t'))))
            continue
        m = _RE_FIG.match(stripped)
        if m:
            flush()
            blocks.append(('fig', m.group('cap').strip(), m.group('desc').strip()))
            continue
        m = _RE_TAB.match(stripped)
        if m:
            flush()
            blocks.append(('tab', m.group('cap').strip(), m.group('desc').strip()))
            continue
        # 段内不换行：模型偶尔把一段拆成多行，这里合并
        para.append(stripped)

    flush()
    return blocks


def split_cites(text: str) -> list[tuple[str, bool]]:
    """把段落拆成 [(文字, 是否为引用标注)]，供导出器决定是否做上标。"""
    out: list[tuple[str, bool]] = []
    pos = 0
    for m in RE_CITE.finditer(text):
        if m.start() > pos:
            out.append((text[pos:m.start()], False))
        out.append((m.group(0), True))
        pos = m.end()
    if pos < len(text):
        out.append((text[pos:], False))
    return out


def normalize_caption(caption: str, kind: str, chapter_no: int, seq: int) -> str:
    """保证图表题按章编号（图2-3 / 表2-3）。

    模型已经写对编号时原样保留；写错或缺失时按章内序号重排。
    """
    prefix = '图' if kind == 'fig' else '表'
    want = f'{prefix}{chapter_no}-{seq}'
    m = re.match(r'^(图|表)\s*(\d+)\s*[-–—]\s*(\d+)\s*(?P<name>.*)$', caption)
    if m and m.group(1) == prefix and int(m.group(2)) == chapter_no:
        name = m.group('name').strip()
        return f'{want}　{name}' if name else want
    name = re.sub(r'^(图|表)\s*\d*\s*[-–—]?\s*\d*\s*', '', caption).strip()
    return f'{want}　{name}' if name else want


def count_kind(blocks: list[tuple], kind: str) -> int:
    return sum(1 for b in blocks if b[0] == kind)
