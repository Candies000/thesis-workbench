# -*- coding: utf-8 -*-
"""按《北华航天工业学院本科生毕业设计报告（论文）撰写规范》（2022年5月修订）
及 2025 年《本科专业主要教学环节质量标准》第七部分生成 Word 模板。

用法：python tools/build_templates.py
依赖：python-docx
产物：assets/templates/*.docx（文件名需与 src/scripts/data/files.js 保持一致）

排版参数与公共页（封面 / 原创性声明 / 成绩单）统一放在 tools/docx_kit.py，
本文件只负责各模板的具体内容；server/render_docx.py 导出 AI 正文时复用同一套内核。
"""
import os

from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT

from docx_kit import (
    SONG, HEI, KAI, TNR, SZ,
    set_font, para, runs, page_break, field, set_pgnum, bottom_double_border,
    set_header, clear_footer, page_footer, new_doc, new_section,
    h_chapter, h_section, h_item, body, note, blank_line, caption,
    three_line_table, set_cell, grid_table,
)
import docx_kit as _kit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'assets', 'templates')
os.makedirs(OUT, exist_ok=True)


# ---------- 公共页（转发到 docx_kit，模板需要附带填写提示） ----------
def cover(doc, title_hint='（论文题目，不超过25字，不得设副标题、不得用标点）'):
    _kit.cover(doc, values=[title_hint], hint=(
        '【填写提示】封面由学校统一定制，本页仅作字段对齐参考；'
        '正式封面以教务处/学院下发的封面为准。封面文字一律宋体三号，'
        '题目过长可分两行，保持上下匀称。'))


def statement(doc):
    _kit.statement(doc)


def abstract_cn(doc):
    page_break(doc)
    para(doc, '摘　　要', cn=HEI, size=SZ['小二'], align=WD_ALIGN_PARAGRAPH.CENTER,
         line=None, before=18, after=18)
    note(doc, '【写作要求】中文摘要 800 字以内；应是一篇具有独立性和完整性的短文，'
              '包含基本研究内容、研究方法、创造性成果及理论与实际意义；'
              '不得使用公式、图表，不标注引用文献编号，避免写成目录式介绍。'
              '摘要正文宋体小四、首行缩进2字符、固定行距20磅。')
    for _ in range(3):
        body(doc, '（此处填写摘要正文第一段……）')
    blank_line(doc, 1)
    p = para(doc, '', line=20)
    runs(p, [('关键词：', {'cn': HEI, 'size': SZ['小四']}),
             ('关键词一　关键词二　关键词三　关键词四', {'size': SZ['小四']})])
    note(doc, '【写作要求】关键词 3～5 个，采用覆盖论文主要内容的通用专业术语，'
              '按外延层次（学科目录分类）从大到小排列；每个关键词之间空一个汉字符；'
              '如需转行应与第一个关键词对齐。')


def abstract_en(doc):
    page_break(doc)
    para(doc, 'Abstract', cn=HEI, en=TNR, size=SZ['小二'],
         align=WD_ALIGN_PARAGRAPH.CENTER, line=None, before=18, after=18)
    note(doc, '【写作要求】英文摘要内容与中文摘要相同；字号与段落设置同中文版；'
              '标点后须加一个空格，不得使用汉语专用符号（《》、、。）；'
              'Key words 后空一字符再写关键词，字体 Times New Roman。')
    for _ in range(3):
        para(doc, '(Write the first paragraph of the abstract here ...)',
             en=TNR, size=SZ['小四'], first_indent=24)
    blank_line(doc, 1)
    p = para(doc, '', line=20)
    runs(p, [('Key words: ', {'en': TNR, 'size': SZ['小四'], 'bold': True}),
             ('keyword one  keyword two  keyword three', {'en': TNR, 'size': SZ['小四']})])


def toc_page(doc):
    page_break(doc)
    para(doc, '目　　录', cn=HEI, size=SZ['小二'], align=WD_ALIGN_PARAGRAPH.CENTER,
         line=None, before=18, after=18)
    p = para(doc, '', line=20)
    field(p, r'TOC \o "1-3" \h \z \u')
    note(doc, '【操作提示】本目录为 Word 自动目录域。在正文标题全部写完并套用'
              '“标题1/标题2/标题3”样式后，回到本页全选（Ctrl+A）按 F9 更新域，'
              '选择“更新整个目录”。目录列至正文 2～3 级标题及参考文献、附录、致谢，'
              '标题与页码间以“…………”连接。目录页不设置页码。')
    blank_line(doc, 1)
    for t, ind in (('摘要 ………………………………………………………………………… Ⅰ', 0),
                   ('Abstract …………………………………………………………………… Ⅱ', 0),
                   ('第1章　绪论 ……………………………………………………………… 1', 0),
                   ('1.1　研究背景与意义 …………………………………………………… 1', 24),
                   ('1.1.1　…… ……………………………………………………………… 2', 48),
                   ('致谢 ………………………………………………………………………… 53', 0),
                   ('参考文献 ………………………………………………………………… 54', 0),
                   ('附录1 ……………………………………………………………………… 56', 0)):
        para(doc, t, size=SZ['小四'], line=20, left_indent=ind, first_indent=0)
    note(doc, '【说明】上方为目录版式示例，正式稿请用自动生成的目录替换。')


def body_skeleton(doc):
    page_break(doc)
    h_chapter(doc, '第1章　绪论', page_new=False)
    note(doc, '【写作要求】人文社科类绪论作为论文前言：说明写作目的与意义、'
              '对所研究问题的认识并提出问题；简明扼要，篇幅不宜过长。'
              '每章标题与第一个一级标题之间必须有的一段过渡性文字。')
    h_section(doc, '1.1　研究背景与意义')
    note(doc, '【写作要求】一级标题与第一个二级标题之间同样必须有一段过渡性文字。'
              '节标题小三号黑体、顶格、段前0.5行段后0行。')
    body(doc, '（正文，小四号宋体，首行缩进2字符，固定行距20磅，段前段后0行。）')
    h_section(doc, '1.2　国内外研究现状')
    body(doc, '（可与“文献综述”环节的成果衔接，注意不是简单罗列，'
              '要有归纳、比较与评述，并标出引用文献右上角 [序号]。）')
    h_section(doc, '1.3　研究内容与方法')
    h_item(doc, '1.3.1　研究内容')
    body(doc, '（条标题四号黑体；款、项层次使用“1.”“（1）”，小四号宋体，题序空两格。）')
    h_item(doc, '1.3.2　研究方法与技术路线')
    body(doc, '（如采用问卷、爬虫、数据库数据、实证模型等，须写明数据来源、'
              '样本规模、变量定义与模型设定。）')
    h_section(doc, '1.4　可能的创新点')

    h_chapter(doc, '第2章　相关概念与理论基础')
    h_section(doc, '2.1　核心概念界定')
    body(doc, '（首次出现的自造术语须在正文或脚注中解释；注释一律采用脚注形式，'
              '序号按页编号，用①②…，排印在同页页脚，五号宋体。）')
    h_section(doc, '2.2　理论基础')
    h_section(doc, '2.3　本章小结')

    h_chapter(doc, '第3章　研究设计')
    h_section(doc, '3.1　研究假设与模型构建')
    h_section(doc, '3.2　数据来源与样本')
    h_section(doc, '3.3　变量定义与测量')
    caption(doc, '表3-1　主要变量定义与测量方式')
    t = three_line_table(doc, 4, 4, header=['变量', '符号', '定义', '测量方式'],
                         widths=[2.6, 2.0, 5.4, 5.8])
    for r_ in range(1, 4):
        for c_ in range(4):
            set_cell(t, r_, c_, '（填写）' if c_ == 0 else '')
    note(doc, '【排版要求】表采用三线表，不加左右边线；上下边框1.5磅、中线0.5磅；'
              '表头加粗；表中文字宋体/Times New Roman，五号（字数多可用小五，'
              '同一表内字号统一）；表序号与表名置于表正上方居中，五号宋体；'
              '按章编号，如“表3-1”；正文中须有“如表3-1所示”的字样。')
    h_section(doc, '3.4　本章小结')

    h_chapter(doc, '第4章　实证分析')
    h_section(doc, '4.1　描述性统计')
    h_section(doc, '4.2　相关性与回归结果')
    caption(doc, '图4-1　（此处插入图片，嵌入型，单倍行距）')
    note(doc, '【排版要求】插图采用“嵌入型”插入，单倍行距；图序号与图题置于图'
              '正下方居中，序号与图题间空一个汉字符，五号宋体，按章编号如“图4-1”；'
              '正文中须有“如图4-1所示”的字样。')
    h_section(doc, '4.3　稳健性检验')
    h_section(doc, '4.4　本章小结')

    h_chapter(doc, '第5章　结论与建议')
    note(doc, '【写作要求】结论是对主要成果的归纳，以简练文字对所做主要工作'
              '进行评价，一般 800 字左右；须明确回答绪论提出的问题，'
              '并说明研究局限与展望。')
    h_section(doc, '5.1　主要结论')
    h_section(doc, '5.2　管理启示与建议')
    h_section(doc, '5.3　研究局限与展望')


def thanks(doc):
    page_break(doc)
    para(doc, '致　　谢', cn=HEI, size=SZ['小二'], align=WD_ALIGN_PARAGRAPH.CENTER,
         line=None, before=18, after=18)
    note(doc, '【写作要求】致谢独占一页；内容简洁明了、实事求是；'
              '对导师及为论文工作、撰写提供帮助的组织或个人表示感谢。'
              '产品说明、未公开研究报告等不列为参考文献的，可在此说明。')
    body(doc, '（致谢正文……）')


def references(doc):
    page_break(doc)
    para(doc, '参考文献', cn=HEI, size=SZ['小二'], align=WD_ALIGN_PARAGRAPH.CENTER,
         line=None, before=18, after=18)
    note(doc, '【数量要求】人文社科类一般不少于13篇，其中学术期刊类不少于5篇、'
              '外文文献不少于2篇；开题环节另要求近5年文献15篇以上、外文占一定比例；'
              '文献综述环节要求国内外相关文献不少于10篇。'
              '网上文献须注明准确网页地址，且不计入上述规定篇数；'
              '产品说明、未公开研究报告不列为参考文献。')
    note(doc, '【著录要求】GB/T 7714—2015 顺序编码制；按正文引用先后顺序连续编号，'
              '序号为半角中括号加阿拉伯数字“[1]”，中括号与后续文字间留一空格；'
              '作者不超过三位全部列出，超过三位列前三位后加“等”或“etal”；'
              '中外人名一律姓在前名在后；正文引用标注置于所引内容最后一个字右上角，'
              '小四号上角标，[]与序号用 Times New Roman；不得将引用标示置于各级标题处。')
    samples = [
        '[1] 郑浩峻, 张秀丽. 足式机器人生物控制方法与应用[M]. 北京: 清华大学出版社, 2011: 111-113.',
        '[2] 马欢. 人类活动影响下海河流域典型区水循环变化分析[D]. 北京: 北京大学, 2011.',
        '[3] 雷光春. 综合湿地管理：综合湿地管理国际研讨会论文集[C]. 北京: 海洋出版社, 2012.',
        '[4] Wenzhofer F, Knust R. Expedition programme PS108[R]. Bremerhaven, Germany: '
        'Alfred Wegener Institute, 2017.',
        '[5] GB/T 16159—1996．汉语拼音正词法基本规则[S]．北京：中国标准出版社，1996.',
        '[6] 余联庆, 枚元元, 李琳, 等. 闭链弓形五连杆越障能力分析与运动规划[J]. '
        '机械工程学报, 2017, 53(7): 69-75.',
        '[7] 邓一刚. 全智能节电器: 200610171314.3[P]. 2006-12-13.',
        '[8] WEILAN. 阿尔法机器狗[DB/OL]. (2019-08-20) [2020-04-30]. http://www.weilan.com/.',
    ]
    for s in samples:
        para(doc, s, size=SZ['小四'], line=20, first_indent=0)
    note(doc, '【文献类型标志】M 普通图书；C 会议录；G 汇编；N 报纸；J 期刊；'
              'D 学位论文；R 报告；S 标准；P 专利；DB 数据库；CP 计算机程序；'
              'EB 电子公告；MT 磁带；DK 磁盘；CD 光盘；OL 联机网络。'
              '以上为格式示例，请替换为本人真正阅读过的文献。')


def appendix(doc):
    page_break(doc)
    para(doc, '附　　录', cn=HEI, size=SZ['小二'], align=WD_ALIGN_PARAGRAPH.CENTER,
         line=None, before=18, after=18)
    note(doc, '【写作要求】附录名称小二号黑体、独占行居中；每个附录均从页首开始，'
              '并在附录起始页左上角用小四号黑体注明“附录1”“附录2”等；'
              '内容格式同正文。附录字数不计入规定字数，篇幅不宜太长，'
              '一般不要超过正文。外文文献及中文译文、冗长公式推导、符号说明、'
              '大型程序流程图、较长程序代码段、图纸、数据表格可放入附录。')
    para(doc, '附录1　（附录标题）', cn=HEI, size=SZ['小四'], line=20)
    body(doc, '（附录内容……）')


def grade_sheet(doc):
    _kit.grade_sheet(doc)
    note(doc, '【依据】2025年质量标准：中期评审成绩占比不低于10%、指导教师成绩'
              '不高于20%、评阅教师成绩不高于20%、终期答辩成绩不低于50%；'
              '学院可细化并报教务处备案。优秀人数原则上不超过参加人数的20%。')


def save(doc, name):
    p = os.path.join(OUT, name)
    doc.save(p)
    print('OK', name, os.path.getsize(p))
    return p


# ================= 模板 1：论文正文骨架 =================
def t_thesis():
    doc = new_doc()
    cover(doc)
    statement(doc)
    # 摘要节：罗马页码 + 页眉
    s2 = new_section(doc)
    set_header(s2)
    page_footer(s2, roman=True, start=1)
    abstract_cn(doc)
    abstract_en(doc)
    # 目录节：无页码
    s3 = new_section(doc)
    set_header(s3)
    clear_footer(s3)
    toc_page(doc)
    # 正文节：阿拉伯页码从 1 开始
    s4 = new_section(doc)
    set_header(s4)
    page_footer(s4, roman=False, start=1)
    body_skeleton(doc)
    thanks(doc)
    references(doc)
    appendix(doc)
    grade_sheet(doc)
    save(doc, '01_论文正文骨架（封面至成绩单·按2022规范排版）.docx')


# ================= 模板 2：开题报告 =================
def t_proposal():
    doc = new_doc()
    s = doc.sections[0]
    set_header(s, '北华航天工业学院毕业论文')
    page_footer(s, roman=False, start=1)
    para(doc, '北华航天工业学院', cn=HEI, size=SZ['小二'],
         align=WD_ALIGN_PARAGRAPH.CENTER, line=None, before=6, after=6)
    para(doc, '本科毕业设计（论文）开题报告', cn=HEI, size=SZ['小二'],
         align=WD_ALIGN_PARAGRAPH.CENTER, line=None, after=18)
    t = grid_table(doc, 6, 4, widths=[3.0, 5.2, 3.0, 4.6])
    info = [('题目', '', '专业', '电子商务'),
            ('姓名', '', '学号', ''),
            ('班级', '', '指导教师', ''),
            ('选题类型', '理论研究 / 应用研究 / 应用设计 / 调研报告', '选题来源', '社会生产实际 / 教师或学生科研项目 / 创新创业竞赛 / 教师自拟 / 学生自拟'),
            ('开题时间', '', '开题地点', '')]
    for i, (a, b, c, d) in enumerate(info):
        set_cell(t, i, 0, a, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
        set_cell(t, i, 1, b)
        set_cell(t, i, 2, c, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
        set_cell(t, i, 3, d)
    set_cell(t, 5, 0, '备注', bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    t.cell(5, 1).merge(t.cell(5, 3))
    set_cell(t, 5, 1, '开题报告经指导教师审核通过后，方可参加开题答辩。')
    blank_line(doc, 1)

    note(doc, '【环节依据】2027届通知（华航教字〔2026〕62号）：开题报告内容包括'
              '要研究或解决的问题及拟采用的研究手段与途径；参考文献以论文为主、'
              '近5年、15篇以上，其中外文文献占一定比例。'
              '2025年质量标准第七部分（四）：开题阶段还须完成文献综述（'
              '国内外相关文献不少于10篇）与外文翻译（不少于1万字符或3千汉字，'
              '须说明出处、与选题相关）；三者经指导教师审核通过方可申请开题。')
    note(doc, '【题目合规】题目不得超过25个字，不得设置副标题，不得使用标点符号，'
              '可以分行书写；不可过大、过泛、过空；不得与他人雷同；'
              '与往届题目重复率不超过30%；拟定后一般不得变更。'
              '经管类选题应注重分析解决当前经济改革和社会现实生活中的热点、'
              '难点、焦点问题。')

    h_chapter(doc, '一、选题背景与意义', page_new=False)
    h_section(doc, '（一）选题背景')
    body(doc, '（说明问题的现实背景、行业/平台数据、政策环境等，'
              '引用近5年文献并标注右上角 [序号]。）')
    h_section(doc, '（二）选题意义')
    body(doc, '（分别写理论意义与实践意义，避免空泛。）')

    h_chapter(doc, '二、国内外研究现状')
    note(doc, '【写作要求】此处可与“文献综述”环节成果衔接：'
              '查阅与课题研究相关联的国内外研究文献不少于10篇，'
              '开题参考文献要求近5年、15篇以上、外文占一定比例。'
              '须做归纳、比较与评述，指出研究缺口，而不是简单罗列。')
    h_section(doc, '（一）国外研究现状')
    h_section(doc, '（二）国内研究现状')
    h_section(doc, '（三）研究述评与研究缺口')

    h_chapter(doc, '三、研究目标与拟解决的主要问题')
    body(doc, '（明确列出 2～4 个拟解决的具体问题，与后续章节一一对应。）')

    h_chapter(doc, '四、研究内容与论文框架')
    body(doc, '（给出拟定章节结构与各章主要内容；章节标题应与最终论文一致。）')
    caption(doc, '图1-1　研究技术路线图')
    note(doc, '【提示】技术路线图可在此插入，嵌入型；图题置于图下方居中，五号宋体。')

    h_chapter(doc, '五、研究方法与技术路线')
    note(doc, '【写作要求】对应“拟采用的研究手段与途径”。经管类实证论文建议写明：'
              '研究模型选取、变量/特征构建、问卷/爬虫/数据库的数据收集方式、'
              '数据清洗方法、模型检验方案。')
    h_section(doc, '（一）研究方法')
    h_section(doc, '（二）数据来源与样本')
    h_section(doc, '（三）技术路线')

    h_chapter(doc, '六、可行性分析')
    h_section(doc, '（一）数据与资料条件')
    h_section(doc, '（二）方法与技术条件')
    h_section(doc, '（三）时间与精力条件')

    h_chapter(doc, '七、进度安排')
    caption(doc, '表1-1　毕业设计（论文）进度安排')
    t = three_line_table(doc, 8, 4, header=['阶段', '起止时间', '主要工作', '阶段成果'],
                         widths=[2.4, 3.6, 6.2, 3.6])
    stages = ['选题与任务书', '开题报告/文献综述/外文翻译', '数据收集与研究设计',
              '实证分析与论文主体撰写', '论文初稿与修改', '查重检测与格式检测',
              '定稿、评阅与答辩']
    for i, st in enumerate(stages, start=1):
        set_cell(t, i, 0, st)
        for c in range(1, 4):
            set_cell(t, i, c, '')
    note(doc, '【时间依据】开题答辩应于第四学年第二学期第5周前完成；'
              '答辩、成绩汇总上报及校级优秀评选应于该学期第16周前完成；'
              '结题评阅验收在答辩前1周进行；归档在答辩后2周内完成。'
              '请按学院实际周次填写。')

    h_chapter(doc, '八、参考文献')
    note(doc, '【数量与格式】近5年文献15篇以上，以论文为主，外文文献占一定比例；'
              '人文社科类正文参考文献一般不少于13篇，其中学术期刊不少于5篇、'
              '外文不少于2篇；网上文献不计入规定篇数但须注明准确网址。'
              '著录执行 GB/T 7714—2015 顺序编码制。')
    for i in range(1, 16):
        para(doc, f'[{i}] （作者. 题名[J]. 刊名, 年, 卷(期): 起-止页.）',
             size=SZ['小四'], line=20, first_indent=0)

    h_chapter(doc, '九、指导教师审核意见')
    t = grid_table(doc, 2, 1, widths=[15.8])
    set_cell(t, 0, 0, '指导教师意见：\n\n\n\n')
    set_cell(t, 1, 0, '指导教师签字：　　　　　　　　　　年　　月　　日')
    blank_line(doc, 1)
    t = grid_table(doc, 2, 1, widths=[15.8])
    set_cell(t, 0, 0, '开题答辩小组意见：\n\n\n\n')
    set_cell(t, 1, 0, '组长签字：　　　　　　　　　　　　年　　月　　日')
    note(doc, '【风险提示】不能1次通过开题答辩者，学院可组织第2次开题答辩；'
              '第2次仍未通过的，取消终期答辩资格，毕业设计（论文）成绩计不合格。'
              '开题答辩通过后，前期材料须打印装订成册交指导教师保存，'
              '选题原则上不得再更换。')
    save(doc, '02_开题报告模板.docx')


# ================= 模板 3：文献综述 =================
def t_review():
    doc = new_doc()
    s = doc.sections[0]
    set_header(s, '北华航天工业学院毕业论文')
    page_footer(s, roman=False, start=1)
    para(doc, '北华航天工业学院', cn=HEI, size=SZ['小二'],
         align=WD_ALIGN_PARAGRAPH.CENTER, line=None, before=6, after=6)
    para(doc, '本科毕业设计（论文）文献综述', cn=HEI, size=SZ['小二'],
         align=WD_ALIGN_PARAGRAPH.CENTER, line=None, after=18)
    t = grid_table(doc, 3, 4, widths=[3.0, 5.2, 3.0, 4.6])
    for i, (a, b, c, d) in enumerate([('题目', '', '专业', '电子商务'),
                                      ('姓名', '', '学号', ''),
                                      ('班级', '', '指导教师', '')]):
        set_cell(t, i, 0, a, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
        set_cell(t, i, 1, b)
        set_cell(t, i, 2, c, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
        set_cell(t, i, 3, d)
    blank_line(doc, 1)
    note(doc, '【环节依据】2025年质量标准第七部分（四）：学生应在规定时间内完成'
              '开题报告、文献综述和外文翻译的撰写；文献综述工作要求查阅与课题'
              '研究相关联的国内、外研究文献不少于10篇；经指导教师审核通过'
              '方可申请开题。指导教师职责包含“指导并审定学生的开题报告、'
              '文献综述及外文翻译”。该材料属归档材料之一。')
    note(doc, '【与开题的关系】2027届通知正文只写了开题报告，'
              '但2022管理办法与2025质量标准仍列有文献综述，且归档材料包含它。'
              '请向导师确认经管学院2027届是否继续要求单独提交，'
              '本模板按“需要单独提交”准备，多做不吃亏。')

    h_chapter(doc, '一、引言')
    body(doc, '（说明综述的范围、检索策略：数据库/关键词/时间跨度/筛选标准，'
              '以及本综述的组织结构。建议明确写出检索式与筛选流程，'
              '体现“真正阅读过”。）')
    h_section(doc, '（一）综述范围与检索策略')
    caption(doc, '表1-1　文献检索与筛选情况')
    t = three_line_table(doc, 5, 4, header=['检索源', '检索式', '命中篇数', '纳入篇数'],
                         widths=[3.4, 6.4, 3.0, 3.0])
    for i in range(1, 5):
        for c in range(4):
            set_cell(t, i, c, '')
    h_section(doc, '（二）综述结构')

    h_chapter(doc, '二、国外研究现状')
    note(doc, '【写作要求】按主题/流派/方法分组归纳，而非逐篇罗列；'
              '每组内比较不同学者的观点、方法与结论差异；'
              '关键论断须标注右上角 [序号]。')
    h_section(doc, '（一）……主题一')
    h_section(doc, '（二）……主题二')
    h_section(doc, '（三）……主题三')

    h_chapter(doc, '三、国内研究现状')
    h_section(doc, '（一）……主题一')
    h_section(doc, '（二）……主题二')
    h_section(doc, '（三）……主题三')

    h_chapter(doc, '四、文献述评')
    h_section(doc, '（一）已有研究的贡献')
    h_section(doc, '（二）研究不足与缺口')
    note(doc, '【写作要求】述评是文献综述的价值所在：'
              '明确指出前人研究在理论、方法、数据、情境上的空白，'
              '并自然引出本文的研究问题与切入点。')
    h_section(doc, '（三）本文的研究定位')

    h_chapter(doc, '五、参考文献')
    note(doc, '【数量与格式】国内外相关文献不少于10篇；'
              '建议与开题报告的15篇近5年文献保持一致或更完整。'
              '网上文献不计入规定篇数；著录执行 GB/T 7714—2015 顺序编码制。')
    for i in range(1, 16):
        para(doc, f'[{i}] （作者. 题名[J]. 刊名, 年, 卷(期): 起-止页.）',
             size=SZ['小四'], line=20, first_indent=0)
    save(doc, '03_文献综述模板.docx')


# ================= 模板 4：外文翻译 =================
def t_translation():
    doc = new_doc()
    s = doc.sections[0]
    set_header(s, '北华航天工业学院毕业论文')
    page_footer(s, roman=False, start=1)
    para(doc, '北华航天工业学院', cn=HEI, size=SZ['小二'],
         align=WD_ALIGN_PARAGRAPH.CENTER, line=None, before=6, after=6)
    para(doc, '本科毕业设计（论文）外文翻译', cn=HEI, size=SZ['小二'],
         align=WD_ALIGN_PARAGRAPH.CENTER, line=None, after=18)
    t = grid_table(doc, 4, 4, widths=[3.2, 5.0, 3.2, 4.4])
    rows = [('论文题目', '', '专业', '电子商务'),
            ('姓名', '', '学号', ''),
            ('班级', '', '指导教师', ''),
            ('译文题目', '', '翻译字数', '')]
    for i, (a, b, c, d) in enumerate(rows):
        set_cell(t, i, 0, a, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
        set_cell(t, i, 1, b)
        set_cell(t, i, 2, c, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
        set_cell(t, i, 3, d)
    blank_line(doc, 1)
    note(doc, '【环节依据】2025年质量标准第七部分（四）：外文翻译应与毕业设计'
              '（论文）选题具有一定的关联性，需说明出处，'
              '翻译量不少于1万字符（或3千汉字）。'
              '注意：1万字符指英文原文的字符数，3千汉字指中文字数，'
              '二者是“或”的关系，按“字符数≥10000 或 汉字数≥3000”把握更稳妥。')
    note(doc, '【出处说明】必须写明原文出处：作者、题名、期刊/会议、'
              '年份、卷期页码、DOI 或网址。原文须为正式发表的学术文献，'
              '不要选新闻稿、博客或产品说明。')

    h_chapter(doc, '一、原文出处', page_new=False)
    body(doc, '原文作者：')
    body(doc, '原文题名：')
    body(doc, '发表刊物/来源：')
    body(doc, '年份、卷（期）、页码：')
    body(doc, 'DOI / 网址：')
    body(doc, '译文与本人论文选题的关联性说明：')

    h_chapter(doc, '二、外文原文')
    note(doc, '【排版要求】原文用 Times New Roman、小四号、固定行距20磅、'
              '首行缩进2字符。可按段落编号（P1、P2…）以便与译文逐段对应。'
              '原文可整段粘贴，但须保持与出处一致，不得删改。')
    for i in range(1, 4):
        para(doc, f'[P{i}] （Paste the original English paragraph here ...）',
             en=TNR, size=SZ['小四'], first_indent=24, line=20)

    h_chapter(doc, '三、中文译文')
    note(doc, '【写作要求】译文用学术语言，准确通顺，术语与论文正文保持一致；'
              '建议对关键术语在括号内保留英文原文，如“生成式人工智能'
              '（Generative AI）”。图表标题、公式符号、单位须准确转换。'
              '人名、机构名首次出现时给出英文原名。')
    for i in range(1, 4):
        body(doc, f'[P{i}] （此处填写对应段落的中文译文……）')

    h_chapter(doc, '四、术语对照表')
    caption(doc, '表1-1　关键术语对照')
    t = three_line_table(doc, 6, 3, header=['英文术语', '中文译名', '本文统一用法'],
                         widths=[5.4, 5.0, 5.4])
    for i in range(1, 6):
        for c in range(3):
            set_cell(t, i, c, '')
    note(doc, '【提示】术语表有助于导师审阅，也便于与论文正文统一，'
              '避免同一概念出现多种译法。')

    h_chapter(doc, '五、翻译小结')
    body(doc, '（简述翻译难点、处理方式，以及该文献对本人论文的启发。）')
    blank_line(doc, 1)
    t = grid_table(doc, 2, 1, widths=[15.8])
    set_cell(t, 0, 0, '指导教师审核意见：\n\n\n\n')
    set_cell(t, 1, 0, '指导教师签字：　　　　　　　　　　年　　月　　日')
    save(doc, '04_外文翻译模板.docx')


# ================= 模板 5：中期检查 =================
def t_midterm():
    doc = new_doc()
    s = doc.sections[0]
    set_header(s, '北华航天工业学院毕业论文')
    page_footer(s, roman=False, start=1)
    para(doc, '北华航天工业学院', cn=HEI, size=SZ['小二'],
         align=WD_ALIGN_PARAGRAPH.CENTER, line=None, before=6, after=6)
    para(doc, '本科毕业设计（论文）中期检查报告', cn=HEI, size=SZ['小二'],
         align=WD_ALIGN_PARAGRAPH.CENTER, line=None, after=18)
    t = grid_table(doc, 4, 4, widths=[3.0, 5.2, 3.0, 4.6])
    rows = [('论文题目', '', '专业', '电子商务'),
            ('姓名', '', '学号', ''),
            ('班级', '', '指导教师', ''),
            ('检查时间', '', '检查地点', '')]
    for i, (a, b, c, d) in enumerate(rows):
        set_cell(t, i, 0, a, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
        set_cell(t, i, 1, b)
        set_cell(t, i, 2, c, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
        set_cell(t, i, 3, d)
    blank_line(doc, 1)
    note(doc, '【环节依据】2027届通知：毕业设计（论文）中期，学院答辩委员会应组织'
              '开展中期评审，考核学生毕业设计（论文）的工作进度与质量，'
              '发现工作中存在的困难和问题，及时采取措施解决；'
              '对毕业设计（论文）完成任务较差的学生要给予警示。'
              '2025年质量标准：中期评审成绩占比不低于10%，'
              '是成绩单上的“成绩2”。')
    note(doc, '【过程要求】学生应制定详细工作计划并严格执行、撰写工作周志、'
              '定期向指导教师汇报进展；指导教师对每位学生指导每周不得少于两次。'
              '本报告中的“已完成工作”应与周志、任务书进度要求一致。')

    h_chapter(doc, '一、任务书要求与计划进度对照', page_new=False)
    caption(doc, '表1-1　任务书进度要求与实际完成情况')
    t = three_line_table(doc, 6, 4, header=['任务书阶段要求', '计划完成时间',
                                            '实际完成情况', '是否达标'],
                         widths=[5.6, 3.4, 4.6, 2.2])
    for i in range(1, 6):
        for c in range(4):
            set_cell(t, i, c, '')
    note(doc, '【提示】如实填写，未达标项须在“三、存在的问题”里说明原因与补救计划。')

    h_chapter(doc, '二、已完成的主要工作')
    h_section(doc, '（一）资料收集与文献阅读')
    body(doc, '（写明已阅读文献数量、其中外文文献数量、核心文献的收获。）')
    h_section(doc, '（二）数据收集与处理')
    body(doc, '（写明数据来源、样本量、清洗情况、是否已获得授权/合规说明。）')
    h_section(doc, '（三）研究设计与模型构建')
    body(doc, '（写明模型、变量、假设的确定情况，是否已预试或跑通。）')
    h_section(doc, '（四）论文撰写进度')
    body(doc, '（写明已完成章节、当前总字数、待完成章节。）')

    h_chapter(doc, '三、存在的问题与困难')
    body(doc, '（问题要具体：数据获取困难、模型拟合不佳、理论支撑不足、'
              '时间冲突等，避免“还需努力”这类空话。）')

    h_chapter(doc, '四、下一步工作计划')
    caption(doc, '表1-2　下一阶段工作安排')
    t = three_line_table(doc, 5, 4, header=['时间', '工作内容', '预期成果', '责任人'],
                         widths=[3.4, 6.0, 4.2, 2.2])
    for i in range(1, 5):
        for c in range(4):
            set_cell(t, i, c, '')
    note(doc, '【时间锚点】开题答辩应于第四学年第二学期第5周前完成；'
              '答辩与成绩汇总应于第16周前完成；结题评阅验收在答辩前1周；'
              '归档在答辩后2周内。请据此倒排。')

    h_chapter(doc, '五、需要指导教师/学院支持的事项')
    body(doc, '（如需设备、数据库权限、问卷发放渠道、额外指导时间等，'
              '写清具体诉求，便于老师决策。）')

    h_chapter(doc, '六、中期检查意见')
    t = grid_table(doc, 4, 2, widths=[3.4, 12.4])
    set_cell(t, 0, 0, '指导教师意见', bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_cell(t, 0, 1, '\n\n\n签字：　　　　　　　　年　　月　　日')
    set_cell(t, 1, 0, '检查小组评语', bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_cell(t, 1, 1, '\n\n\n')
    set_cell(t, 2, 0, '中期检查成绩', bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_cell(t, 2, 1, '　　　　（百分制）')
    set_cell(t, 3, 0, '组长签字', bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_cell(t, 3, 1, '　　　　　　　　年　　月　　日')
    note(doc, '【警示机制】完成任务较差的学生将被给予警示，'
              '请务必如实反映进度并给出可执行的补救方案。')
    save(doc, '05_中期检查报告模板.docx')


# ================= 模板 6：润色降重自查表 =================
def t_polish():
    doc = new_doc()
    s = doc.sections[0]
    set_header(s, '北华航天工业学院毕业论文')
    page_footer(s, roman=False, start=1)
    para(doc, '论文润色与降重自查表', cn=HEI, size=SZ['小二'],
         align=WD_ALIGN_PARAGRAPH.CENTER, line=None, before=6, after=18)
    note(doc, '【依据】查重：2025年质量标准第七部分（六）——文字复制比<30%，'
              '由指导教师审阅检测报告并决定是否需要修改；'
              '文字复制比<15%者，可申报优秀毕业设计（论文）；'
              '若≥30%，必须修改，时间不少于1周，给一次复检机会；'
              '复检合格（<30%）后可参加答辩，复检仍不合格者不得参加答辩，'
              '必须重做。2026届口径：全文总相似比<30%方可通过；'
              '申报优秀须去除引用文献后全文总相似比≤15%。')
    note(doc, '【AIGC检测】2027届通知明确在维普毕业论文（设计）管理系统'
              '（https://vgms.fanyu.com/）中完成所有环节，包括查重检测、'
              'AIGC检测、格式检测。国家论文抽检平台数据均从该系统提取。'
              '学校公开通知未给出AIGC率数值上限，'
              '不得套用其他学校的20%或40%，须以经管学院/导师通知为准。')
    note(doc, '【重要提醒】本表是自查工具，不替代学校系统检测。'
              '降重的正确做法是重构表达与论证逻辑，不是同义词替换或打乱语序；'
              '不得抄袭、伪造、篡改、代写、买卖论文——'
              '存在学术不端行为者，学位可不予授予或撤销。')

    h_chapter(doc, '一、检测前自查（格式合规，避免被误判）', page_new=False)
    items = [
        '参考文献已按 GB/T 7714—2015 顺序编码制著录，正文引用标注为右上角上角标 [序号]',
        '引用标注未置于各级标题处；多次引用同一文献时已标注引文页码',
        '所有直接引用已加引号并标注出处；间接引用已改写为本人表述',
        '正文引用序号与参考文献表编号一一对应，无悬空引用、无列而未引',
        '图表数据来源已注明；他人图表已获授权并在文中说明',
        '问卷、访谈、爬虫数据来源合法合规，已在文中说明授权与使用范围',
    ]
    for i, it in enumerate(items, 1):
        para(doc, f'□ {i}. {it}', size=SZ['小四'], line=20, first_indent=0)

    h_chapter(doc, '二、降重改写方法清单')
    methods = [
        ('重构论证逻辑', '把“别人的论证顺序”改成“自己的问题—分析—结论”顺序，'
                        '按本文的研究问题重新组织段落，而不是逐句替换。'),
        ('改写句式结构', '主动改被动、长句拆短句、合并短句、调整主谓宾位置；'
                        '避免只换同义词。'),
        ('用自己的话转述', '读懂原文后合上资料用自己的语言复述，'
                          '再对照核对是否准确。'),
        ('增加原创内容', '补充自己的数据、案例、实证结果、对比分析、'
                        '局限性讨论——原创内容占比越高，复制比越低。'),
        ('规范标注引用', '必须引用的事实、数据、观点要规范标注，'
                        '规范引用不会抬高“去除引用文献后”的相似比。'),
        ('删除冗余引用', '删除与论证无关的堆砌式引用和“正确的废话”段落。'),
    ]
    for i, (name, desc) in enumerate(methods, 1):
        p = para(doc, '', line=20, first_indent=0)
        runs(p, [(f'□ {i}. {name}：', {'cn': HEI, 'size': SZ['小四']}),
                 (desc, {'size': SZ['小四']})])

    h_chapter(doc, '三、语言润色清单（对照 2022 撰写规范）')
    polish = [
        '全文无错别字、无多余空格；英文与阿拉伯数字一律 Times New Roman',
        '“首先/其次/第一/第二”等顺序词后用逗号“，”，不用顿号“、”',
        '英文字母后不用顿号，按情况用逗号“，”或圆点“.”',
        '破折号用中文“——”，不用连续减号“-----”',
        '数字区间用波浪线“～”，不用连字符“-”或一字线“—”，如“0～30”',
        '5位以上数字尾数零多时写为以万、亿为单位；4位以上数每3位空半个数码',
        '世纪、年代、年、月、日、时刻用阿拉伯数字；年号用四位数',
        '星期用汉字；概数用汉字（三五天、七八十种）；词素构成的定型词用汉字',
        '所有数码用半角；数字不能从中间转行',
        '公式居中，末尾不加标点；乘号用“×”，不用“*”或字母x；公式序号按章编如（2-3）',
        '图中序号图题在图下方居中，五号宋体；表序号表名在表上方居中，五号宋体',
        '正文中有“如图2-3所示”“如表2-3所示”的对应表述',
        '每章标题与第一个一级标题之间有一段过渡性文字；'
        '一级标题与第一个二级标题之间也有一段过渡性文字',
        '注释一律脚注，序号按页编号①②…，排印在同页页脚，五号宋体',
        '题目不超过25字、无副标题、无标点符号；中英文摘要内容一致，'
        '中文摘要800字以内、无公式图表、无引用编号；关键词3～5个',
    ]
    for i, it in enumerate(polish, 1):
        para(doc, f'□ {i}. {it}', size=SZ['小四'], line=20, first_indent=0)

    h_chapter(doc, '四、修改记录表')
    caption(doc, '表1-1　降重与润色修改记录')
    t = three_line_table(doc, 8, 5,
                         header=['序号', '所在章节/页码', '原文摘录', '修改后表述', '修改类型'],
                         widths=[1.4, 3.0, 4.4, 4.4, 2.6])
    for i in range(1, 8):
        set_cell(t, i, 0, str(i), align=WD_ALIGN_PARAGRAPH.CENTER)
        for c in range(1, 5):
            set_cell(t, i, c, '')
    note(doc, '【提示】保留修改记录有两个用处：一是复检被要求修改时能证明'
              '“已修改不少于1周”的工作量；二是答辩时能说明论文的迭代过程。'
              '建议同时保留带修订标记的版本。')

    h_chapter(doc, '五、检测结果登记')
    caption(doc, '表1-2　查重与AIGC检测记录')
    t = three_line_table(doc, 5, 6,
                         header=['检测轮次', '检测日期', '全文总相似比',
                                 '去除引用后相似比', 'AIGC检测结果', '处理意见'],
                         widths=[2.0, 2.4, 2.8, 3.0, 2.8, 2.8])
    labels = ['初稿检测', '修改后复检', '最终稿检测', '（备用）']
    for i, lb in enumerate(labels, start=1):
        set_cell(t, i, 0, lb)
        for c in range(1, 6):
            set_cell(t, i, c, '')
    note(doc, '【判定标准】<30%：通过，由指导教师审阅决定是否需修改；'
              '<15%：可申报优秀；≥30%：必须修改不少于1周并复检一次；'
              '复检仍不合格不得参加答辩，必须重做。')
    save(doc, '06_论文润色降重自查表.docx')


# ================= 模板 7：最终修订与归档检查表 =================
def t_final():
    doc = new_doc()
    s = doc.sections[0]
    set_header(s, '北华航天工业学院毕业论文')
    page_footer(s, roman=False, start=1)
    para(doc, '论文最终修订与归档检查表', cn=HEI, size=SZ['小二'],
         align=WD_ALIGN_PARAGRAPH.CENTER, line=None, before=6, after=18)
    note(doc, '【依据】2022撰写规范“装订顺序”与排版要求；'
              '2025年质量标准第七部分（五）（六）（七）（八）（九）；'
              '2027届通知关于维普系统全流程的要求。')

    h_chapter(doc, '一、装订顺序核对（左侧竖装两钉）', page_new=False)
    order = ['1. 毕业设计报告（论文）封面', '2. 毕业设计（论文）原创性及知识产权声明',
             '3. 摘要与关键词（中英文）', '4. 目录', '5. 正文', '6. 致谢',
             '7. 参考文献', '8. 附录', '9. 查重报告（简洁版）', '10. 成绩单']
    for o in order:
        para(doc, f'□ {o}', size=SZ['小四'], line=20, first_indent=0)
    note(doc, '【提示】两钉之间及与页边的距离要匀称、美观；'
              '封面由学校统一定制，不得自行改变线形、位置及长度。')

    h_chapter(doc, '二、排版参数逐项核对')
    caption(doc, '表1-1　排版参数核对表')
    t = three_line_table(doc, 18, 4,
                         header=['项目', '规范要求', '是否达标', '备注'],
                         widths=[3.0, 8.0, 2.2, 2.6])
    specs = [
        ('纸张', 'A4（29.7cm×21cm），Word 格式编排打印'),
        ('页边距', '上2.5cm、下2.5cm、左2.5cm、右2.2cm'),
        ('英文与数字', '一律 Times New Roman'),
        ('页码', '中英文摘要用Ⅰ、Ⅱ…；正文起阿拉伯数字连续编号；'
                'Times New Roman 五号，页面底部中间'),
        ('页眉', '除封面外各页均有；文字居中“北华航天工业学院毕业论文”；'
                '华文行楷五号；距边界1.5cm；黑色双线0.5磅下边框'),
        ('封面文字', '宋体三号；题目过长可分两行，上下匀称'),
        ('摘要题头', '“摘要”二字黑体小二号，中间空两个汉字符；'
                    '单倍行距，段前段后各1行'),
        ('摘要正文', '宋体小四号，首行缩进2字符，行距固定值20磅；'
                    '中文800字以内；不含公式图表、不标引用编号'),
        ('关键词', '“关键词：”黑体小四号，后跟3～5个宋体关键词，'
                  '每个之间空一个汉字符，行距固定值20磅'),
        ('英文摘要', 'Abstract 与 Key words；字号段落同中文；'
                    'Key words 后空一字符；标点后加空格；不得用汉语专用符号'),
        ('目录', '题头“目录”居中黑体小二号，“目”“录”间空两字，段前段后各1行；'
                '列至2～3级标题及参考文献、附录、致谢；自动生成；目录页不设页码'),
        ('正文', '小四号宋体，段首空两字，行距固定值20磅，段前段后0行；'
                '正文从第1页开始，每章另起一页'),
        ('章标题', '“第1章 ×××”，小二号黑体，章序章名居中，段前段后各1行'),
        ('节标题', '“1.1 ×××”，小三号黑体，题序顶格，与标题间空一格，'
                  '段前0.5行段后0行，阐述内容另起一段'),
        ('条标题', '“1.1.1 ×××”，四号黑体'),
        ('款/项', '“1.”“（1）”，小四号宋体，题序空两格，行距固定值20磅'),
        ('过渡文字', '每章标题与第一个一级标题之间、'
                    '一级标题与第一个二级标题之间均须有一段过渡性文字'),
        ('图', '按章编号“图2-3”，序号图题置于图正下方居中，'
              '序号与图题间空一个汉字符，五号宋体，行距固定值20磅；'
              '嵌入型插入，单倍行距；正文有“如图2-3所示”'),
        ('表', '三线表，不加左右边线；上下边框1.5磅、中间0.5磅、表头加粗；'
              '表中文字宋体/Times New Roman，五号（可小五，表内统一）；'
              '按章编号“表2-3”，序号表名置于表正上方居中，五号宋体；'
              '正文有“如表2-3所示”'),
    ]
    # 表格行数需与 specs 对齐
    while len(t.rows) - 1 < len(specs):
        t.add_row()
    for i, (a, b) in enumerate(specs, start=1):
        set_cell(t, i, 0, a, bold=True)
        set_cell(t, i, 1, b)
        set_cell(t, i, 2, '□ 达标\n□ 未达标', align=WD_ALIGN_PARAGRAPH.CENTER)
        set_cell(t, i, 3, '')
    note(doc, '【依据】《本科生毕业设计报告（论文）撰写规范》（2022年5月修订）'
              '第二部分“排版打印要求”。')

    h_chapter(doc, '三、内容与学术规范核对')
    content = [
        '题目不超过25字，无副标题、无标点符号，用词规范',
        '全文篇幅：人文社科类约1.2万字（附录不计入，篇幅不超过正文）',
        '结论约800字，明确回答绪论提出的问题，含局限与展望',
        '参考文献：人文社科类不少于13篇，其中学术期刊不少于5篇、外文不少于2篇；'
        '均为本人真正阅读过的文献；网上文献已注明准确网址且未计入规定篇数',
        '引用标注为右上角上角标[序号]，未置于各级标题处',
        '注释一律脚注，按页编号，排印在同页页脚',
        '学术道德：未抄袭、伪造、篡改、代写、买卖论文',
        '数据来源合法合规，问卷/访谈/爬取数据的授权与使用范围已在文中说明',
    ]
    for i, it in enumerate(content, 1):
        para(doc, f'□ {i}. {it}', size=SZ['小四'], line=20, first_indent=0)

    h_chapter(doc, '四、查重与检测核对')
    checks = [
        '已在维普毕业论文（设计）管理系统完成全部环节（https://vgms.fanyu.com/）',
        '查重检测：全文总相似比 < 30%（申报优秀需去除引用后 ≤ 15%）',
        'AIGC检测：已按学院/导师通知的阈值完成（学校公开通知未给数值上限）',
        '格式检测：已通过系统格式检测',
        '查重报告（简洁版）已按装订顺序放入第9项',
        '如曾≥30%：已修改不少于1周并完成复检，复检合格',
    ]
    for i, it in enumerate(checks, 1):
        para(doc, f'□ {i}. {it}', size=SZ['小四'], line=20, first_indent=0)

    h_chapter(doc, '五、答辩准备核对')
    defend = [
        '答辩讲解PPT已备好，讲解时长不少于10分钟',
        '已准备教师提问及答辩不少于15分钟的内容',
        '已梳理三类可能被提问的问题：与论文内容本身有关的问题；'
        '与论文有关的基本理论、基础知识问题；'
        '与论文有关的生产实践或实验操作技能问题',
        '已核对成绩构成：中期≥10%、指导教师≤20%、评阅教师≤20%、终期答辩≥50%',
        '如申报校级优秀：成绩进入专业前10%，且课题未与往届重复（优秀人数≤20%）',
    ]
    for i, it in enumerate(defend, 1):
        para(doc, f'□ {i}. {it}', size=SZ['小四'], line=20, first_indent=0)
    note(doc, '【答辩流程】学生介绍毕业设计（论文）→答辩委员提出问题→学生准备'
              '→学生回答问题→答辩委员予以讲评。答辩应有记录。'
              '答辩小组成员构成采用导师回避制。'
              '对答辩小组提出的不及格论文，必须进行第二次答辩。')

    h_chapter(doc, '六、归档材料清单')
    caption(doc, '表1-2　归档材料核对')
    t = three_line_table(doc, 12, 4,
                         header=['序号', '归档材料', '是否齐备', '存放位置/备注'],
                         widths=[1.4, 7.4, 2.4, 4.6])
    arch = ['任务书', '开题报告', '文献综述', '外文翻译', '毕业设计（论文）',
            '指导教师评语', '评阅教师评语', '答辩记录', '相关图纸、软硬件成果',
            '成绩单', '查重报告（简洁版）']
    for i, a in enumerate(arch, start=1):
        set_cell(t, i, 0, str(i), align=WD_ALIGN_PARAGRAPH.CENTER)
        set_cell(t, i, 1, a)
        set_cell(t, i, 2, '□ 齐备\n□ 缺失', align=WD_ALIGN_PARAGRAPH.CENTER)
        set_cell(t, i, 3, '')
    note(doc, '【归档依据】2025年质量标准第七部分（九）：归档材料（含电子文档）'
              '主要包括任务书、开题报告、文献综述、外文翻译、毕业设计（论文）、'
              '指导教师评语、评阅教师评语、答辩记录及相关的图纸、软硬件成果、'
              '成绩单等，由学院保存。校级优秀毕业设计（论文）归档资料应于'
              '评选工作结束后1周内由学院报送教务处。')
    note(doc, '【时间锚点】结题评阅验收应在答辩前1周进行；'
              '归档工作应于答辩后2周内完成；'
              '答辩、成绩汇总上报及校级优秀评选应于第四学年第二学期第16周前完成。')

    h_chapter(doc, '七、最终确认签字')
    t = grid_table(doc, 4, 2, widths=[3.6, 12.2])
    for i, (a, b) in enumerate([('作者确认', '本人确认上述各项已核对无误。\n\n签字：　　　　　　　　年　　月　　日'),
                                ('指导教师确认', '指导教师意见：\n\n\n签字：　　　　　　　　年　　月　　日'),
                                ('评阅教师确认', '评阅教师意见：\n\n\n签字：　　　　　　　　年　　月　　日'),
                                ('答辩小组确认', '答辩小组意见：\n\n\n组长签字：　　　　　　　年　　月　　日')]):
        set_cell(t, i, 0, a, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
        set_cell(t, i, 1, b)
    save(doc, '07_论文最终修订与归档检查表.docx')


if __name__ == '__main__':
    t_thesis()
    t_proposal()
    t_review()
    t_translation()
    t_midterm()
    t_polish()
    t_final()
    print('\n全部模板已输出至：', OUT)
