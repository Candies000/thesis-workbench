# -*- coding: utf-8 -*-
"""把论文内容按学校 2022 规范导出成 Word（.docx）。

排版参数全部来自 tools/docx_kit.py —— 与 7 套模板共用同一套内核，
因此模板改排版，导出结果同步变化。

与 AIWrite 的 render/word.py 的区别：那一版用 1.5 倍行距、无页眉、无三线表、
靠正则剥离 LaTeX，不符合学校规范；本模块直接按规范排版，并补齐
封面 / 声明 / 中英文摘要 / 目录 / 正文 / 致谢 / 参考文献 / 附录 / 成绩单。

防编造：参考文献区只输出「待补清单」，绝不填入任何未经作者确认的文献条目。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'tools'))

from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402
from docx.oxml import OxmlElement  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.shared import Pt, RGBColor  # noqa: E402

import docx_kit as kit  # noqa: E402
from docx_kit import (  # noqa: E402
    HEI, SONG, SZ, TNR, body, field, h_item, h_section, new_doc, new_section,
    note, page_break, page_footer, para, runs, set_cell, set_font,
    set_header, clear_footer, three_line_table,
)

import markup  # noqa: E402
from models import Paper, Section  # noqa: E402

GREY = RGBColor(0x60, 0x60, 0x60)
PENDING = '【待补】'


# --------------------------------------------------------------------------
# 标题：套用内置 Heading 样式，目录域才能自动收录
# --------------------------------------------------------------------------
def _setup_heading_styles(doc) -> None:
    """把内置 Heading 1/2/3 改成学校规定的字体字号与黑色。"""
    specs = {
        'Heading 1': (HEI, SZ['小二'], 18, 18, WD_ALIGN_PARAGRAPH.CENTER),
        'Heading 2': (HEI, SZ['小三'], 10, 0, None),
        'Heading 3': (HEI, SZ['四号'], 0, 0, None),
    }
    for name, (cn, size, before, after, align) in specs.items():
        try:
            st = doc.styles[name]
        except KeyError:
            continue
        st.font.name = TNR
        st.font.size = Pt(size)
        st.font.bold = False
        st.font.color.rgb = RGBColor(0, 0, 0)
        rpr = st.element.get_or_add_rPr()
        rf = rpr.find(qn('w:rFonts'))
        if rf is None:
            rf = OxmlElement('w:rFonts')
            rpr.append(rf)
        rf.set(qn('w:ascii'), TNR)
        rf.set(qn('w:hAnsi'), TNR)
        rf.set(qn('w:eastAsia'), cn)
        pf = st.paragraph_format
        pf.space_before = Pt(before)
        pf.space_after = Pt(after)
        pf.first_line_indent = Pt(0)
        pf.left_indent = Pt(0)
        if align is not None:
            pf.alignment = align


def heading(doc, text: str, level: int, page_new: bool = False):
    """输出 1/2/3 级标题（进入目录）。level 1 另起一页。"""
    if page_new:
        page_break(doc)
    p = doc.add_paragraph(style=f'Heading {min(max(level, 1), 3)}')
    r = p.add_run(text)
    set_font(r, HEI, TNR, {1: SZ['小二'], 2: SZ['小三'], 3: SZ['四号']}[level])
    return p


# --------------------------------------------------------------------------
# 段落与引用
# --------------------------------------------------------------------------
def body_with_cites(doc, text: str):
    """正文段落，引用标注 [n] 排成小四号上标。"""
    p = para(doc, '', size=SZ['小四'], first_indent=kit.BODY_INDENT,
             line=kit.BODY_LINE)
    for seg, is_cite in markup.split_cites(text):
        if not seg:
            continue
        r = p.add_run(seg)
        set_font(r, SONG, TNR, SZ['小四'])
        if is_cite:
            r.font.superscript = True
    return p


def placeholder(doc, text: str):
    """待作者补充的占位说明（灰色，交付前需处理）。"""
    return para(doc, f'{PENDING}{text}', size=SZ['小四'], first_indent=kit.BODY_INDENT,
                line=kit.BODY_LINE, color=GREY)


def figure_block(doc, caption: str, desc: str):
    """图占位：留出图位 + 图题在图下方居中。"""
    para(doc, f'{PENDING}此处插入图片（嵌入型，单倍行距）：{desc or "（图的内容说明）"}',
         size=SZ['五号'], align=WD_ALIGN_PARAGRAPH.CENTER, line=None,
         before=6, after=6, color=GREY)
    kit.caption(doc, caption)


def table_block(doc, caption: str, desc: str):
    """表占位：表题在表上方居中 + 三线表骨架。"""
    kit.caption(doc, caption)
    t = three_line_table(doc, 4, 4, header=['（列名）', '（列名）', '（列名）', '（列名）'],
                         widths=[3.9, 3.9, 3.9, 4.1])
    for r_ in range(1, 4):
        for c_ in range(4):
            set_cell(t, r_, c_, '')
    if desc:
        placeholder(doc, f'表格内容：{desc}')


# --------------------------------------------------------------------------
# 正文渲染
# --------------------------------------------------------------------------
def render_content(doc, paper: Paper, chapter: Section, chapter_no: int) -> list[tuple[str, str]]:
    """渲染一章正文，返回本章的待补清单 [(章标题, 条目)]。"""
    content = chapter.content
    if not content:
        placeholder(doc, f'{chapter.title} 正文尚未撰写')
        return [(chapter.title, x) for x in chapter.checklist]

    blocks = markup.parse(content)
    fig_seq = 0
    tab_seq = 0
    for blk in blocks:
        kind = blk[0]
        if kind == 'h2':
            heading(doc, blk[1], 2)
        elif kind == 'h3':
            heading(doc, blk[1], 3)
        elif kind == 'p':
            body_with_cites(doc, blk[1])
        elif kind == 'fig':
            fig_seq += 1
            figure_block(doc, markup.normalize_caption(blk[1], 'fig',
                                                       chapter_no, fig_seq), blk[2])
        elif kind == 'tab':
            tab_seq += 1
            table_block(doc, markup.normalize_caption(blk[1], 'tab',
                                                      chapter_no, tab_seq), blk[2])
    return [(chapter.title, x) for x in chapter.checklist]


def _group_by_chapter(checklist: list[tuple[str, str]]) -> list[tuple[str, list[str]]]:
    """把 (章标题, 条目) 列表按章合并，只保留文献类条目（以 [n] 开头）。"""
    order: list[str] = []
    buckets: dict[str, list[str]] = {}
    for ch_title, item in checklist:
        if not item.strip().startswith('['):
            continue
        if ch_title not in buckets:
            buckets[ch_title] = []
            order.append(ch_title)
        buckets[ch_title].append(item.strip())
    return [(t, buckets[t]) for t in order]


# --------------------------------------------------------------------------
# 前置与后置部分
# --------------------------------------------------------------------------
def front_matter(doc, paper: Paper) -> None:
    kit.cover(doc, values=paper.cover.values())
    kit.statement(doc, title=paper.title)

    # 摘要节：罗马页码
    s2 = new_section(doc)
    set_header(s2)
    page_footer(s2, roman=True, start=1)

    heading(doc, '摘　　要', 1, page_new=False)
    if paper.abstract_cn:
        for seg in [x for x in paper.abstract_cn.split('\n') if x.strip()]:
            body(doc, seg.strip())
    else:
        placeholder(doc, '中文摘要尚未生成（800 字以内，不得含公式、图表、引用编号）')
    blank = para(doc, '', line=kit.BODY_LINE)
    if paper.keywords:
        runs(blank, [('关键词：', {'cn': HEI, 'size': SZ['小四']}),
                     ('　'.join(paper.keywords), {'size': SZ['小四']})])
    else:
        runs(blank, [('关键词：', {'cn': HEI, 'size': SZ['小四']}),
                     (f'{PENDING}3～5 个关键词', {'size': SZ['小四'], 'color': GREY})])

    heading(doc, 'Abstract', 1, page_new=True)
    if paper.abstract_en:
        for seg in [x for x in paper.abstract_en.split('\n') if x.strip()]:
            para(doc, seg.strip(), en=TNR, size=SZ['小四'], first_indent=kit.BODY_INDENT,
                 line=kit.BODY_LINE)
    else:
        placeholder(doc, '英文摘要尚未生成（内容与中文摘要一致）')
    blank = para(doc, '', line=kit.BODY_LINE)
    if paper.keywords_en:
        runs(blank, [('Key words: ', {'en': TNR, 'size': SZ['小四'], 'bold': True}),
                     ('  '.join(paper.keywords_en), {'en': TNR, 'size': SZ['小四']})])
    else:
        runs(blank, [('Key words: ', {'en': TNR, 'size': SZ['小四'], 'bold': True}),
                     (f'{PENDING}英文关键词', {'en': TNR, 'size': SZ['小四'],
                                              'color': GREY})])

    # 目录节：无页码
    s3 = new_section(doc)
    set_header(s3)
    clear_footer(s3)
    para(doc, '目　　录', cn=HEI, size=SZ['小二'], align=WD_ALIGN_PARAGRAPH.CENTER,
         line=None, before=18, after=18)
    p = para(doc, '', line=20)
    field(p, r'TOC \o "1-3" \h \z \u')
    note(doc, '【操作提示】正文标题已套用“标题1/2/3”样式。回到本页全选（Ctrl+A）'
              '按 F9 更新域，选择“更新整个目录”即可生成带页码的目录。')


def back_matter(doc, paper: Paper, checklist: list[tuple[str, str]]) -> None:
    heading(doc, '致　　谢', 1, page_new=True)
    placeholder(doc, '致谢正文（独占一页，对导师及提供帮助的组织或个人表示感谢）')

    heading(doc, '参考文献', 1, page_new=True)
    note(doc, '【数量要求】人文社科类一般不少于 13 篇，其中学术期刊类不少于 5 篇、'
              '外文文献不少于 2 篇；网上文献须注明准确网页地址且不计入规定篇数。')
    note(doc, '【著录要求】GB/T 7714—2015 顺序编码制，按正文引用先后顺序连续编号，'
              '序号为半角中括号加阿拉伯数字，正文引用标注置于所引内容右上角。')
    note(doc, '本系统不会代填任何文献条目，参考文献必须由作者根据真实来源逐条核验后录入。')
    if paper.references:
        for i, ref in enumerate(sorted(paper.references, key=lambda r: (r.citation_number or 9999, r.id)), 1):
            number = ref.citation_number or i
            para(doc, f'[{number}] {ref.formatted()}', size=SZ['小四'], line=kit.BODY_LINE,
                 first_indent=0, color=None if ref.verified else GREY)
            if not ref.verified:
                note(doc, '该条目尚未在文献库中标记为已核验，请作者核对原文、页码与格式。')
    else:
        placeholder(doc, '请先在文献库中录入本人真实阅读过的文献，再同步正文引用。')

    # 正文里的 [n] 是按章编号的占位，这里按章分组列出该章需要补哪些文献，
    # 并提示作者：定稿时要把各章编号合并成全文连续编号。
    grouped = _group_by_chapter(checklist)
    for ch_title, items in grouped:
        para(doc, f'【{ch_title}】引用的待补文献', size=SZ['小四'], line=kit.BODY_LINE,
             first_indent=0, bold=True)
        for item in items:
            para(doc, item, size=SZ['小四'], line=kit.BODY_LINE, first_indent=24,
                 color=GREY)
    if grouped:
        note(doc, '【编号提醒】上面的 [n] 是各章内部的占位编号。'
                  '定稿时请按正文出现的先后顺序重新连续编号，'
                  '并把文献条目逐条补进参考文献表。')

    heading(doc, '附　　录', 1, page_new=True)
    placeholder(doc, '附录内容（外文文献及译文、公式推导、符号说明、'
                     '程序代码段、图纸、数据表格等）')

    kit.grade_sheet(doc, info={
        '姓名': paper.cover.author, '班级': paper.cover.klass,
        '学号': paper.cover.student_no, '专业': paper.cover.major,
        '学院': paper.cover.department, '指导教师': paper.cover.advisor,
        '职称': paper.cover.advisor_title, '题目': paper.title,
    })


# --------------------------------------------------------------------------
# 入口
# --------------------------------------------------------------------------
def build(paper: Paper, path: str | Path, template_path: str | Path | None = None) -> Path:
    """生成整篇论文的 .docx，返回文件路径。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = new_doc(template_path)
    _setup_heading_styles(doc)

    front_matter(doc, paper)

    # 正文节：阿拉伯页码从 1 开始
    s4 = new_section(doc)
    set_header(s4)
    page_footer(s4, roman=False, start=1)

    checklist: list[tuple[str, str]] = []
    for i, ch in enumerate(paper.chapters(), 1):
        heading(doc, ch.title, 1, page_new=(i > 1))
        checklist.extend(render_content(doc, paper, ch, i))

    back_matter(doc, paper, checklist)
    doc.save(str(path))
    return path
