# -*- coding: utf-8 -*-
"""把论文内容导出成 LaTeX 源码（.tex）。

不依赖 jinja2（系统 Python 未安装），用字符串拼接生成，结构与 render_docx 一致：
封面 → 声明 → 中英文摘要 → 目录 → 正文 → 致谢 → 参考文献 → 附录 → 成绩单占位。

编译方式：XeLaTeX（需要 ctex 宏包）。
"""
from __future__ import annotations

import re
from pathlib import Path

import markup
from models import Paper, Section

# --------------------------------------------------------------------------
# 转义
# --------------------------------------------------------------------------
_ESCAPE = {
    '\\': r'\textbackslash{}',
    '&': r'\&', '%': r'\%', '$': r'\$', '#': r'\#',
    '_': r'\_', '{': r'\{', '}': r'\}',
    '~': r'\textasciitilde{}', '^': r'\textasciicircum{}',
}


def esc(text: str) -> str:
    """LaTeX 转义（先处理反斜杠，避免二次转义）。"""
    out = []
    for ch in text:
        out.append(_ESCAPE.get(ch, ch))
    return ''.join(out)


def esc_with_cites(text: str) -> str:
    """转义并把 [n] 变成 \\textsuperscript{[n]}。"""
    parts = []
    for seg, is_cite in markup.split_cites(text):
        if not seg:
            continue
        if is_cite:
            parts.append(r'\textsuperscript{' + esc(seg) + '}')
        else:
            parts.append(esc(seg))
    return ''.join(parts)


def esc_list(items: list[str]) -> str:
    return '\\\\'.join(esc(i) for i in items)


# --------------------------------------------------------------------------
# 导言区
# --------------------------------------------------------------------------
PREAMBLE = r"""\documentclass[12pt,a4paper]{ctexart}
\usepackage[a4paper,top=2.5cm,bottom=2.5cm,left=2.5cm,right=2.2cm]{geometry}
\usepackage{amsmath,amssymb}
\usepackage{graphicx}
\usepackage{booktabs}
\usepackage{array}
\usepackage{longtable}
\usepackage{fancyhdr}
\usepackage{hyperref}
\usepackage{setspace}
\usepackage{xcolor}

% 页眉：华文行楷五号 + 0.5 磅双线
\pagestyle{fancy}
\fancyhf{}
\fancyhead[C]{\kaishu\zihao{5} 北华航天工业学院毕业论文}
\renewcommand{\headrulewidth}{0.5pt}
\fancyfoot[C]{\zihao{5}\thepage}
\setlength{\headheight}{18pt}

% 正文：小四宋体、首行缩进 2 字符、固定行距 20 磅
\zihao{-4}
\setlength{\parindent}{2em}
\setlength{\parskip}{0pt}
\renewcommand{\baselinestretch}{1.0}
\linespread{1.0}

% 标题格式：章小二黑体居中、节小三黑体顶格、条四号黑体
\ctexset{
  section = {
    name   = {第,章},
    number = \arabic{section},
    format = {\centering\heiti\zihao{-2}},
    beforeskip = 18pt,
    afterskip  = 18pt,
  },
  subsection = {
    format = {\raggedright\heiti\zihao{-3}},
    beforeskip = 10pt,
    afterskip  = 0pt,
  },
  subsubsection = {
    format = {\raggedright\heiti\zihao{4}},
    beforeskip = 0pt,
    afterskip  = 0pt,
  },
}

% 图表题：五号宋体居中
\usepackage[labelsep=quad]{caption}
\captionsetup{font={small},justification=centering}
\renewcommand{\figurename}{图}
\renewcommand{\tablename}{表}

\newcommand{\pending}[1]{\textcolor{gray}{【待补】#1}}

\begin{document}
"""


def _cover(paper: Paper) -> str:
    c = paper.cover
    rows = [
        ('报告(论文)题目：', c.title or paper.title),
        ('作者所在系部：', c.department),
        ('作者所在专业：', c.major),
        ('作者所在班级：', c.klass),
        ('作 者 姓 名 ：', c.author),
        ('作 者 学 号 ：', c.student_no),
        ('校内导师姓名：', c.advisor),
        ('校内导师职称：', c.advisor_title),
        ('校外导师姓名：', c.outside_advisor),
        ('校外导师职务（称）：', c.outside_advisor_duty),
        ('校外导师单位：', c.outside_advisor_org),
        ('完 成 时 间 ：', c.finished_at),
    ]
    lines = [r'\begin{center}',
             r'{\heiti\zihao{2} 毕业设计报告(论文)}\\[2em]',
             r'\begin{tabular}{@{}p{4.2cm}p{11.6cm}@{}}']
    for label, val in rows:
        lines.append(r'\textbf{' + esc(label) + r'} & ' + esc(val or '') + r' \\[0.6em]')
    lines += [r'\end{tabular}', r'\\[2em]',
              r'{\songti\zihao{3} 北华航天工业学院教务处制}',
              r'\end{center}', r'\newpage']
    return '\n'.join(lines)


def _statement(paper: Paper) -> str:
    return '\n'.join([
        r'\begin{center}',
        r'{\heiti\zihao{-2} 北华航天工业学院}\\[0.5em]',
        r'{\heiti\zihao{-2} 本科生毕业设计（论文）原创性及知识产权声明}',
        r'\end{center}',
        r'本人郑重声明：所呈交的毕业设计（论文）\textbf{' + esc(paper.title) + r'}'
        r'是本人在指导教师的指导下，独立进行研究工作取得的成果。'
        r'除文中已经注明引用的内容外，本设计（论文）不含任何其他个人或集体'
        r'已经发表或撰写过的作品或成果。对本设计（论文）的研究做出重要贡献的'
        r'个人和集体，均已在文中以明确方式标明。因本毕业设计（论文）引起的'
        r'法律结果完全由本人承担。',
        r'\par 本毕业设计（论文）成果归北华航天工业学院所有。',
        r'\vspace{1em}',
        r'\noindent 特此声明',
        r'\vspace{2em}',
        r'\noindent 毕业设计（论文）作者：\underline{\hspace{4cm}}\quad'
        r'指导教师：\underline{\hspace{4cm}}',
        r'\par\noindent\hspace{2em}年\quad 月\quad 日\hspace{4cm}年\quad 月\quad 日',
        r'\newpage',
    ])


def _abstract(paper: Paper) -> str:
    out = [r'\pagenumbering{Roman}', r'\setcounter{page}{1}',
           r'\section*{摘\quad 要}', r'\addcontentsline{toc}{section}{摘要}']
    if paper.abstract_cn:
        for seg in [x.strip() for x in paper.abstract_cn.split('\n') if x.strip()]:
            out.append(esc(seg))
            out.append('')
    else:
        out.append(r'\pending{中文摘要尚未生成（800 字以内，不得含公式、图表、引用编号）}')
    kw = '　'.join(paper.keywords) if paper.keywords else r'\pending{3～5 个关键词}'
    out.append(r'\par\vspace{1em}')
    out.append(r'\noindent{\heiti 关键词：}' + esc(kw) if paper.keywords
               else r'\noindent{\heiti 关键词：}' + kw)

    out += [r'\newpage', r'\section*{Abstract}',
            r'\addcontentsline{toc}{section}{Abstract}']
    if paper.abstract_en:
        for seg in [x.strip() for x in paper.abstract_en.split('\n') if x.strip()]:
            out.append(esc(seg))
            out.append('')
    else:
        out.append(r'\pending{英文摘要尚未生成（内容与中文摘要一致）}')
    kwe = '  '.join(paper.keywords_en) if paper.keywords_en else r'\pending{英文关键词}'
    out.append(r'\par\vspace{1em}')
    out.append(r'\noindent\textbf{Key words: }' + (esc(kwe) if paper.keywords_en else kwe))

    out += [r'\newpage', r'\section*{目\quad 录}',
            r'\addcontentsline{toc}{section}{目录}',
            r'\begin{spacing}{1.2}', r'\tableofcontents', r'\end{spacing}',
            r'\newpage', r'\pagenumbering{arabic}', r'\setcounter{page}{1}']
    return '\n'.join(out)


# --------------------------------------------------------------------------
# 正文
# --------------------------------------------------------------------------
def _chapter(paper: Paper, chapter: Section, chapter_no: int) -> tuple[str, list[tuple[str, str]]]:
    out = [r'\section{' + esc(_bare_title(chapter.title)) + r'}']
    content = chapter.content
    if not content:
        out.append(r'\pending{' + esc(chapter.title) + ' 正文尚未撰写}')
        return '\n'.join(out), [(chapter.title, x) for x in chapter.checklist]

    fig_seq = 0
    tab_seq = 0
    for blk in markup.parse(content):
        kind = blk[0]
        if kind == 'h2':
            out.append(r'\subsection{' + esc(_bare_title(blk[1])) + '}')
        elif kind == 'h3':
            out.append(r'\subsubsection{' + esc(_bare_title(blk[1])) + '}')
        elif kind == 'p':
            out.append(esc_with_cites(blk[1]))
            out.append('')
        elif kind == 'fig':
            fig_seq += 1
            cap = markup.normalize_caption(blk[1], 'fig', chapter_no, fig_seq)
            out += [r'\begin{figure}[htbp]', r'\centering',
                    r'\pending{此处插入图片：' + esc(blk[2] or '（图的内容说明）') + r'}',
                    r'\caption*{' + esc(cap) + r'}',
                    r'\end{figure}', '']
        elif kind == 'tab':
            tab_seq += 1
            cap = markup.normalize_caption(blk[1], 'tab', chapter_no, tab_seq)
            out += [r'\begin{table}[htbp]', r'\centering',
                    r'\caption*{' + esc(cap) + r'}',
                    r'\begin{tabular}{llll}', r'\toprule',
                    r'（列名） & （列名） & （列名） & （列名） \\', r'\midrule',
                    r' & & & \\', r' & & & \\', r' & & & \\', r'\bottomrule',
                    r'\end{tabular}',
                    r'\end{table}', '']
            if blk[2]:
                out.append(r'\pending{表格内容：' + esc(blk[2]) + r'}')
    return '\n'.join(out), [(chapter.title, x) for x in chapter.checklist]


def _bare_title(title: str) -> str:
    """去掉标题里的编号（LaTeX 自动编号），保留全角空格分隔的标题文字。"""
    t = re.sub(r'^第\s*[0-9一二三四五六七八九十]+\s*章[\s　]*', '', title)
    t = re.sub(r'^(?:\d+\.)*\d+[\s　]*', '', t)
    return t.strip() or title


def _group_by_chapter(checklist: list[tuple[str, str]]) -> list[tuple[str, list[str]]]:
    """按章合并文献类待补条目（以 [n] 开头）。"""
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


def _back_matter(paper: Paper, checklist: list[tuple[str, str]]) -> str:
    out = [r'\section*{致\quad 谢}', r'\addcontentsline{toc}{section}{致谢}',
           r'\pending{致谢正文（独占一页）}', r'\newpage',
           r'\section*{参考文献}', r'\addcontentsline{toc}{section}{参考文献}',
           r'\begin{spacing}{1.0}',
           r'\noindent\textit{【数量要求】人文社科类一般不少于 13 篇，'
           r'其中学术期刊类不少于 5 篇、外文文献不少于 2 篇；'
           r'网上文献须注明准确网页地址且不计入规定篇数。}',
           r'\par\noindent\textit{【著录要求】GB/T 7714—2015 顺序编码制，'
           r'按正文引用先后顺序连续编号。}',
           r'\end{spacing}']
    if paper.references:
        for i, ref in enumerate(sorted(paper.references, key=lambda r: (r.citation_number or 9999, r.id)), 1):
            number = ref.citation_number or i
            text = f'[{number}] {ref.formatted()}'
            if not ref.verified:
                text += ' 【待核验】'
            out.append(r'\noindent ' + esc(text))
    else:
        out.append(r'\pending{请先在文献库中录入本人真实阅读过的文献，再同步正文引用。}')
    grouped = _group_by_chapter(checklist)
    for ch_title, items in grouped:
        out.append(r'\par\noindent\textbf{【' + esc(ch_title) + r'】引用的待补文献}')
        for item in items:
            out.append(r'\par\noindent\hspace{2em}' + esc(item))
    if grouped:
        out += [r'\par\noindent\textit{【编号提醒】上面的 [n] 是各章内部的占位编号。'
                r'定稿时请按正文出现的先后顺序重新连续编号，'
                r'并把文献条目逐条补进参考文献表。}']
    out += [r'\newpage', r'\section*{附\quad 录}',
            r'\addcontentsline{toc}{section}{附录}',
            r'\pending{附录内容（外文文献及译文、公式推导、符号说明、'
            r'程序代码段、图纸、数据表格等）}',
            r'\newpage', r'\section*{成绩单}',
            r'\pending{成绩单由学院统一下发，打印前请插入学校原件}']
    return '\n'.join(out)


# --------------------------------------------------------------------------
# 入口
# --------------------------------------------------------------------------
def build(paper: Paper, path: str | Path) -> Path:
    """生成整篇论文的 .tex，返回文件路径。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    parts = [PREAMBLE, _cover(paper), _statement(paper), _abstract(paper)]

    checklist: list[tuple[str, str]] = []
    for i, ch in enumerate(paper.chapters(), 1):
        tex, items = _chapter(paper, ch, i)
        parts.append(tex)
        parts.append(r'\newpage' if i < len(paper.chapters()) else '')
        checklist.extend(items)

    parts.append(_back_matter(paper, checklist))
    parts.append(r'\end{document}')
    path.write_text('\n\n'.join(p for p in parts if p), encoding='utf-8')
    return path
