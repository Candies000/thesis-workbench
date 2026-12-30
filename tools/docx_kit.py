# -*- coding: utf-8 -*-
"""Word 排版内核：按《北华航天工业学院本科生毕业设计报告（论文）撰写规范》
（2022 年 5 月修订）预设页面、字体、行距、页眉页码、三线表等参数。

本模块只提供「怎么排」，不含任何具体模板内容，因此被两处共用：

- tools/build_templates.py  生成 7 套 Word 模板
- server/render_docx.py     把 AI 写好的正文导出成合规 Word

改排版参数只需改这里一处，模板与导出结果会同步变化。

依赖：python-docx
"""
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_BREAK
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

# ---------- 字体与字号 ----------
SONG, HEI, KAI, TNR = '宋体', '黑体', '华文行楷', 'Times New Roman'
SZ = {'初号': 42, '小初': 36, '一号': 26, '小一': 24, '二号': 22, '小二': 18,
      '三号': 16, '小三': 15, '四号': 14, '小四': 12, '五号': 10.5, '小五': 9}

# ---------- 页面参数（规范 二（一）） ----------
PAGE_W, PAGE_H = 21.0, 29.7          # A4
MARGIN_TOP, MARGIN_BOTTOM = 2.5, 2.5
MARGIN_LEFT, MARGIN_RIGHT = 2.5, 2.2
HEADER_DIST, FOOTER_DIST = 1.5, 1.75

# ---------- 段落参数 ----------
BODY_SIZE = SZ['小四']               # 正文小四号宋体
BODY_LINE = 20                       # 固定行距 20 磅
BODY_INDENT = 24                     # 首行缩进 2 字符（12pt × 2）
HEADER_TEXT = '北华航天工业学院毕业论文'


# ---------- 基础工具 ----------
def set_font(run, cn=SONG, en=TNR, size=12, bold=False, color=None):
    run.font.name = en
    run.font.size = Pt(size)
    run.font.bold = bold
    if color:
        run.font.color.rgb = color
    rpr = run._element.get_or_add_rPr()
    rf = rpr.find(qn('w:rFonts'))
    if rf is None:
        rf = OxmlElement('w:rFonts')
        rpr.append(rf)
    rf.set(qn('w:ascii'), en)
    rf.set(qn('w:hAnsi'), en)
    rf.set(qn('w:eastAsia'), cn)


def para(container, text='', cn=SONG, en=TNR, size=12, bold=False, align=None,
         first_indent=0, line=20, before=0, after=0, space_rule='exact',
         left_indent=0, style=None, color=None):
    p = container.add_paragraph(style=style)
    pf = p.paragraph_format
    if align is not None:
        p.alignment = align
    pf.first_line_indent = Pt(first_indent)
    pf.left_indent = Pt(left_indent)
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    if line:
        pf.line_spacing = Pt(line)
        pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    if text:
        r = p.add_run(text)
        set_font(r, cn, en, size, bold, color)
    return p


def runs(p, parts):
    """parts: [(text, dict(cn=,en=,size=,bold=))]"""
    for t, kw in parts:
        r = p.add_run(t)
        set_font(r, kw.get('cn', SONG), kw.get('en', TNR),
                 kw.get('size', 12), kw.get('bold', False),
                 kw.get('color'))
    return p


def page_break(doc):
    p = doc.add_paragraph()
    p.add_run().add_break(WD_BREAK.PAGE)
    return p


def field(p, instr):
    r = p.add_run()
    fc = OxmlElement('w:fldChar'); fc.set(qn('w:fldCharType'), 'begin')
    it = OxmlElement('w:instrText'); it.set(qn('xml:space'), 'preserve'); it.text = instr
    fc2 = OxmlElement('w:fldChar'); fc2.set(qn('w:fldCharType'), 'separate')
    t = OxmlElement('w:t'); t.text = ' '
    fc3 = OxmlElement('w:fldChar'); fc3.set(qn('w:fldCharType'), 'end')
    for e in (fc, it, fc2, t, fc3):
        r._r.append(e)
    set_font(r, SONG, TNR, 10.5)
    return r


def set_pgnum(section, fmt=None, start=None):
    sp = section._sectPr
    old = sp.find(qn('w:pgNumType'))
    if old is not None:
        sp.remove(old)
    e = OxmlElement('w:pgNumType')
    if fmt:
        e.set(qn('w:fmt'), fmt)
    if start is not None:
        e.set(qn('w:start'), str(start))
    sp.append(e)


def bottom_double_border(p):
    ppr = p._p.get_or_add_pPr()
    pbdr = OxmlElement('w:pBdr')
    b = OxmlElement('w:bottom')
    b.set(qn('w:val'), 'double')
    b.set(qn('w:sz'), '4')          # 0.5 磅
    b.set(qn('w:space'), '1')
    b.set(qn('w:color'), '000000')
    pbdr.append(b)
    ppr.append(pbdr)


def set_header(section, text=HEADER_TEXT, first_page=False):
    section.different_first_page_header_footer = first_page
    hdr = section.header
    hdr.is_linked_to_previous = False
    for p in list(hdr.paragraphs):
        p.clear()
    p = hdr.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(0)
    r = p.add_run(text)
    set_font(r, KAI, TNR, SZ['五号'])
    bottom_double_border(p)
    section.header_distance = Cm(HEADER_DIST)


def clear_footer(section):
    f = section.footer
    f.is_linked_to_previous = False
    for p in list(f.paragraphs):
        p.clear()
    return f.paragraphs[0]


def page_footer(section, roman=False, start=None):
    p = clear_footer(section)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    field(p, 'PAGE')
    set_pgnum(section, 'upperRoman' if roman else 'decimal', start)
    return p


def blank_header_footer(section):
    """封面用：无页眉、无页码"""
    hdr = section.header
    hdr.is_linked_to_previous = False
    for p in list(hdr.paragraphs):
        p._p.getparent().remove(p._p)
    hdr.add_paragraph()
    clear_footer(section)


def apply_page(section, header_dist=HEADER_DIST, footer_dist=None):
    """套用 A4 与页边距。

    header_dist / footer_dist 为 None 时不改对应距离，保持 python-docx 默认值，
    这样首节（封面）的 XML 与重构前完全一致。
    """
    section.page_width, section.page_height = Cm(PAGE_W), Cm(PAGE_H)
    section.top_margin = Cm(MARGIN_TOP)
    section.bottom_margin = Cm(MARGIN_BOTTOM)
    section.left_margin = Cm(MARGIN_LEFT)
    section.right_margin = Cm(MARGIN_RIGHT)
    if header_dist is not None:
        section.header_distance = Cm(header_dist)
    if footer_dist is not None:
        section.footer_distance = Cm(footer_dist)
    return section


def new_doc(template_path=None):
    """新建文档并套用页面参数，可用用户模板作为样式/页面基底。"""
    doc = Document(str(template_path)) if template_path else Document()
    if template_path:
        body = doc._element.body
        for child in list(body):
            if child.tag != qn('w:sectPr'):
                body.remove(child)
    st = doc.styles['Normal']
    st.font.name = TNR
    st.font.size = Pt(BODY_SIZE)
    st.element.rPr.rFonts.set(qn('w:eastAsia'), SONG)
    apply_page(doc.sections[0], header_dist=None, footer_dist=FOOTER_DIST)
    return doc


def new_section(doc):
    """新增一个从新页开始的分节，并套用统一页面参数（含页眉距边界 1.5cm）"""
    return apply_page(doc.add_section(WD_SECTION.NEW_PAGE))


# ---------- 标题与正文 ----------
def h_chapter(doc, text, page_new=True):
    """章标题：小二号黑体、居中、段前段后各 1 行，每章另起一页"""
    if page_new:
        page_break(doc)
    return para(doc, text, cn=HEI, size=SZ['小二'], align=WD_ALIGN_PARAGRAPH.CENTER,
                line=None, before=18, after=18)


def h_section(doc, text):
    """节标题：小三号黑体、顶格"""
    return para(doc, text, cn=HEI, size=SZ['小三'], line=None, before=10, after=0)


def h_item(doc, text):
    """条标题：四号黑体"""
    return para(doc, text, cn=HEI, size=SZ['四号'], line=20, before=0, after=0)


def body(doc, text='', indent=True):
    """正文：小四号宋体、首行缩进 2 字符、固定行距 20 磅、段前段后 0"""
    return para(doc, text, size=BODY_SIZE, first_indent=BODY_INDENT if indent else 0,
                line=BODY_LINE)


def note(doc, text):
    """模板填写提示，交付前请整段删除"""
    return para(doc, text, cn=HEI, size=SZ['五号'], first_indent=0,
                line=18, before=2, after=2, color=RGBColor(0xB0, 0x30, 0x30))


def blank_line(doc, n=1, size=12):
    for _ in range(n):
        para(doc, '', size=size, line=20)


def caption(doc, text, kind='图'):
    """图题在图下方、表题在表上方，五号宋体居中"""
    return para(doc, text, size=SZ['五号'], align=WD_ALIGN_PARAGRAPH.CENTER,
                line=20, before=0, after=0)


# ---------- 表格 ----------
def three_line_table(doc, rows, cols, header=None, widths=None):
    """三线表：上下边框 1.5 磅、中线 0.5 磅，无左右边线"""
    t = doc.add_table(rows=rows, cols=cols)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    tblpr = t._tbl.tblPr
    borders = OxmlElement('w:tblBorders')
    for side, val, sz in (('top', 'single', '12'), ('bottom', 'single', '12'),
                          ('left', 'none', '0'), ('right', 'none', '0'),
                          ('insideH', 'single', '4'), ('insideV', 'none', '0')):
        e = OxmlElement('w:' + side)
        e.set(qn('w:val'), val)
        e.set(qn('w:sz'), sz)
        e.set(qn('w:color'), '000000')
        borders.append(e)
    tblpr.append(borders)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    if header:
        for i, htxt in enumerate(header):
            c = t.cell(0, i)
            c.text = ''
            p = c.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.line_spacing = Pt(20)
            p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
            r = p.add_run(htxt)
            set_font(r, SONG, TNR, SZ['五号'], bold=True)
        for c in t.rows[0].cells:
            tcpr = c._tc.get_or_add_tcPr()
            tb = OxmlElement('w:tcBorders')
            b = OxmlElement('w:bottom')
            b.set(qn('w:val'), 'single'); b.set(qn('w:sz'), '4')
            b.set(qn('w:color'), '000000')
            tb.append(b); tcpr.append(tb)
    for row in t.rows[1 if header else 0:]:
        for c in row.cells:
            for p in c.paragraphs:
                p.paragraph_format.line_spacing = Pt(20)
                p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
                for r in p.runs:
                    set_font(r, SONG, TNR, SZ['五号'])
    return t


def set_cell(t, r, c, text, bold=False, size=None, align=WD_ALIGN_PARAGRAPH.LEFT):
    cell = t.cell(r, c)
    cell.text = ''
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.line_spacing = Pt(20)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    r_ = p.add_run(text)
    set_font(r_, SONG, TNR, size or SZ['五号'], bold=bold)
    return cell


def grid_table(doc, rows, cols, widths=None):
    """普通网格表（用于封面、成绩单、检查表）"""
    t = doc.add_table(rows=rows, cols=cols)
    t.style = 'Table Grid'
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    return t


# ---------- 公共页（模板与导出共用） ----------
COVER_LABELS = ['报告(论文)题目：', '作者所在系部：', '作者所在专业：', '作者所在班级：',
                '作 者 姓 名 ：', '作 者 学 号 ：', '校内导师姓名：', '校内导师职称：',
                '校外导师姓名：', '校外导师职务（称）：', '校外导师单位：', '完 成 时 间 ：']


def cover(doc, title='', values=None, hint=None):
    """封面。values 为与 COVER_LABELS 等长的列表，缺省留空供手填。

    hint 为填写提示文本；模板生成时传入，导出成稿时传 None。
    """
    blank_header_footer(doc.sections[0])
    para(doc, '毕业设计报告(论文)', cn=HEI, size=SZ['二号'],
         align=WD_ALIGN_PARAGRAPH.CENTER, line=None, before=24, after=36)
    blank_line(doc, 2, 16)
    t = grid_table(doc, 12, 2, widths=[4.2, 11.6])
    values = values or []
    for i, lb in enumerate(COVER_LABELS):
        set_cell(t, i, 0, lb, bold=True, size=SZ['三号'])
        set_cell(t, i, 1, values[i] if i < len(values) else '', size=SZ['三号'])
    blank_line(doc, 3, 16)
    para(doc, '北华航天工业学院教务处制', cn=SONG, size=SZ['三号'],
         align=WD_ALIGN_PARAGRAPH.CENTER, line=None)
    if hint:
        note(doc, hint)


def statement(doc, title=''):
    """原创性及知识产权声明"""
    page_break(doc)
    para(doc, '北华航天工业学院', cn=HEI, size=SZ['小二'],
         align=WD_ALIGN_PARAGRAPH.CENTER, line=None, before=12, after=6)
    para(doc, '本科生毕业设计（论文）原创性及知识产权声明', cn=HEI, size=SZ['小二'],
         align=WD_ALIGN_PARAGRAPH.CENTER, line=None, after=18)
    p = para(doc, '', size=SZ['小四'], first_indent=24)
    blank = '＿' * 16
    runs(p, [('本人郑重声明：所呈交的毕业设计（论文）', {}),
             (title or blank, {'bold': True}),
             ('是本人在指导教师的指导下，独立进行研究工作取得的成果。'
              '除文中已经注明引用的内容外，本设计（论文）不含任何其他个人或集体'
              '已经发表或撰写过的作品或成果。对本设计（论文）的研究做出重要贡献的'
              '个人和集体，均已在文中以明确方式标明。因本毕业设计（论文）引起的'
              '法律结果完全由本人承担。', {})])
    body(doc, '本毕业设计（论文）成果归北华航天工业学院所有。本人遵循北华航天工业学院'
              '有关毕业设计（论文）的相关规定，提交毕业设计（论文）的印刷本和电子版本。'
              '本人同意北华航天工业学院有权保存毕业设计（论文）的印刷本和电子版，'
              '并提供目录检索与阅览服务；可以采用影印、缩印、数字化或其它复制手段'
              '保存论文；在不以营利为目的的前提下，可以公布非涉密毕业设计（论文）的'
              '部分或全部内容。')
    blank_line(doc, 1)
    para(doc, '特此声明', size=SZ['小四'], first_indent=24)
    blank_line(doc, 2)
    p = para(doc, '', size=SZ['小四'], line=20)
    runs(p, [('毕业设计（论文）作者：＿＿＿＿＿＿＿＿　　指导教师：＿＿＿＿＿＿＿＿', {})])
    para(doc, '　　　　年　　月　　日　　　　　　　　　　年　　月　　日',
         size=SZ['小四'], line=20)


def grade_sheet(doc, info=None):
    """本科毕业设计（论文）成绩单。info 为 {字段: 值}，缺省留空。"""
    info = info or {}
    page_break(doc)
    para(doc, '北华航天工业学院', cn=HEI, size=SZ['小二'],
         align=WD_ALIGN_PARAGRAPH.CENTER, line=None, before=12, after=6)
    para(doc, '本科毕业设计（论文）成绩单', cn=HEI, size=SZ['小二'],
         align=WD_ALIGN_PARAGRAPH.CENTER, line=None, after=18)
    t = grid_table(doc, 16, 4, widths=[2.8, 5.0, 2.8, 5.2])
    pairs = [('姓名', '班级'), ('学号', '入学时间'), ('学院', '专业'), ('指导教师', '职称')]
    for i, (a, b) in enumerate(pairs):
        set_cell(t, i, 0, a)
        set_cell(t, i, 1, info.get(a, ''))
        set_cell(t, i, 2, b)
        set_cell(t, i, 3, info.get(b, ''))
    set_cell(t, 4, 0, '设计（论文）起止时间')
    t.cell(4, 1).merge(t.cell(4, 3))
    set_cell(t, 4, 1, info.get('起止时间', ''))
    set_cell(t, 5, 0, '设计（论文）题目')
    t.cell(5, 1).merge(t.cell(5, 3))
    set_cell(t, 5, 1, info.get('题目', ''))
    rows = [('开题答辩', '开题答辩组长签名'), ('中期检查', '中期检查组长签名'),
            ('评阅小组', '评阅人签名'), ('验收答辩', '答辩小组组长签名')]
    r = 6
    for name, signer in rows:
        t.cell(r, 0).merge(t.cell(r + 1, 0))
        set_cell(t, r, 0, name, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
        set_cell(t, r, 1, '评语')
        t.cell(r, 2).merge(t.cell(r, 3))
        set_cell(t, r, 2, '')
        set_cell(t, r + 1, 1, '成绩')
        set_cell(t, r + 1, 2, signer)
        set_cell(t, r + 1, 3, '　　年　月　日')
        r += 2
    set_cell(t, r, 0, '综合评定成绩', bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    t.cell(r, 1).merge(t.cell(r, 3))
    set_cell(t, r, 1, '')
    r += 1
    t.cell(r, 0).merge(t.cell(r, 3))
    set_cell(t, r, 0, '答辩委员会主任签字：　　　　　　　　　单位（公章）'
                      '　　　　　　　　　　年　　月　　日')
    para(doc, '注：综合评定成绩=成绩1*0.1+成绩2*0.2+成绩3*0.2+成绩4*0.5'
              '（各学院成绩构成分项根据学校要求可适当微调，'
              '成绩比例由学院根据学校要求自行设定，打印时这句话删掉。）',
         size=SZ['五号'], line=18, first_indent=0)
