# -*- coding: utf-8 -*-
"""提示词模板。

改编自 AIWrite（aiwrite/prompts/templates.py），针对本工作台做了三件事：

1. 输出格式从 LaTeX 改为「轻量标记」（## / ### / {{FIGURE:}} / {{TABLE:}}），
   Word 与 LaTeX 两路导出都从这一份内容生成。
2. 注入北华航天工业学院 2022《撰写规范》与 2025《质量标准》的硬性要求
   （字数、过渡段、图表按章编号、引用上标、摘要口径等）。
3. 加装「防编造护栏」：不允许编造参考文献条目、不允许编造数据与统计结果，
   引用位置只留 [序号] 占位并给出待补文献清单。

所有提示词都保留「要求：」小节，便于前端展示与测试校验。
"""
from __future__ import annotations

from models import Paper, Section

# --------------------------------------------------------------------------
# 学校规范（注入到每个写作/润色提示词，避免模型跑偏）
# --------------------------------------------------------------------------
SCHOOL_RULES = """## 学校规范（必须遵守）

依据《北华航天工业学院本科生毕业设计报告（论文）撰写规范》（2022年5月修订）
与 2025 年《本科专业主要教学环节质量标准》第七部分：

1. 题目不超过 25 字，不得设副标题，不得使用标点符号。
2. 全文约 1.2 万字；结论一般 800 字左右。
3. 中文摘要 800 字以内，是具有独立性和完整性的短文，包含研究内容、研究方法、
   创造性成果及理论与实际意义；摘要中不得出现公式、图表、引用编号。
4. 关键词 3～5 个，采用覆盖论文主要内容的通用专业术语，按外延层次从大到小排列。
5. 每章标题与第一个一级标题之间必须有一段过渡性文字；
   一级标题与第一个二级标题之间同样必须有过渡性文字。
6. 图表按章编号：图2-3 表示第 2 章第 3 图，表2-3 同理；
   图题在图正下方居中，表题在表正上方居中；正文中须有「如图2-3所示」的呼应文字。
7. 参考文献采用 GB/T 7714—2015 顺序编码制，正文引用标注置于所引内容最后一个字
   右上角，写作 `[1]` 形式；不得把引用标示放在各级标题处。
8. 行文使用学术规范中文，句式多样化，多用具体描述，少用笼统概括。
"""

# --------------------------------------------------------------------------
# 防编造护栏
# --------------------------------------------------------------------------
NO_FABRICATION = """## 严禁编造（最高优先级）

1. **不得编造参考文献条目**。你没有真实文献库，任何具体的作者、刊名、年份、
   卷期页码都可能是编造的。引用位置只写 `[1]`、`[2]` 这样的序号占位，
   编号在本章内连续；不得写出任何文献的作者或出处。
2. **不得编造数据与统计结果**。不得虚构样本量、问卷发放量、回归系数、显著性水平、
   百分比、金额等任何数字。需要数据支撑的地方写清「此处需填入××数据」，
   或描述应当如何获取与处理数据。
3. **不得编造案例、企业名称、政策文件编号**。需要举例时使用「某企业」「某平台」
   这类匿名化表述，或明确标注「（示例，需替换为真实案例）」。
4. 不确定的内容宁可留占位说明，也不要用看似合理的细节填充。
"""

# --------------------------------------------------------------------------
# 输出格式说明（写作/润色共用）
# --------------------------------------------------------------------------
MARKUP_SPEC = """## 输出格式（严格遵守）

直接输出正文，不要输出任何解释、说明或代码块围栏（不要 ```）。只用下面几种标记：

- `## 1.1 研究背景`    二级标题（节）。标题文字原样照抄给定的小节标题。
- `### 1.1.1 数据来源` 三级标题（条）。标题文字原样照抄。
- 普通文字段落         段落之间用空行分隔，段内不要换行。
- `{{FIGURE:图2-1 系统架构图:展示系统各模块的调用关系}}`  图占位，独占一行，
  放在描述该图的文字之后；图题按章编号。
- `{{TABLE:表3-1 变量定义与测量:列出变量、符号、定义与测量方式}}`  表占位，独占一行，
  放在描述该表的文字之前；表题按章编号。
- `[1]`  引用序号占位，紧跟被引内容，不换行。

不要输出章标题（`#`），不要输出摘要、参考文献、致谢。不要使用 LaTeX 命令、
Markdown 粗体、HTML 标签。
"""

# --------------------------------------------------------------------------
# 1. 大纲规划（思考模型）
# --------------------------------------------------------------------------
OUTLINE_PLAN_PROMPT = """你是一个学术论文大纲规划专家。请根据论文题目与用户给出的
章节骨架，为每个章补齐小节结构。

## 论文题目

{title}

## 用户给出的章节骨架

{outline}

## 目标字数

全文约 {target_words} 字。

## 任务

为每个章（摘要、Abstract、参考文献、致谢、附录除外）规划小节与条，
并给出每节的目标字数与写作要点。

要求：
1. 每章 3～5 个小节，确有需要时再细分到条。
2. 各节字数之和接近 {target_words} 字；结论章合计约 800 字。
3. 写作要点要具体，说明这一节应当写什么、论证什么、需要什么数据或方法。
4. 章节标题沿用用户骨架，不要改写用户已给出的标题；小节标题自行拟定。
5. 小节标题不要带编号，编号由系统统一添加。

## 输出格式

严格输出以下 JSON，不要加任何解释或代码块围栏：

{{
  "chapters": [
    {{
      "title": "第1章　绪论",
      "sections": [
        {{"title": "研究背景与意义", "target_words": 900,
          "notes": "说明选题的现实背景与研究价值"}},
        {{"title": "国内外研究现状", "target_words": 1200,
          "notes": "归纳已有研究，指出不足", 
          "items": [{{"title": "国外研究现状", "target_words": 600, "notes": "..."}}]}}
      ]
    }}
  ]
}}
"""


# --------------------------------------------------------------------------
# 2. 章节写作（写作模型）
# --------------------------------------------------------------------------
CHAPTER_DRAFT_PROMPT = """你是一个专业的学术论文写作专家。请撰写论文中一个完整章节的正文。

## 论文信息

**题目**：{paper_title}
**关键词**：{keywords}
**全文目标字数**：{total_words} 字
**本章目标字数**：{chapter_words} 字（允许范围 {min_words}～{max_words} 字）

## 本章结构

{chapter_outline}

## 全文结构（供上下文参考）

{paper_outline}

## 已完成的前序章节摘要

{previous}

## 任务

一次性写完本章全部小节与条的正文。

要求：
1. **字数**：本章正文必须落在 {min_words}～{max_words} 字之间，超出视为不合格。
2. **一次写完**：不要分批，不要写「（略）」「（此处省略）」这类占位。
3. **过渡段**：章标题之后、第一个小节标题之前必须写一段过渡性文字；
   每个小节标题之后、第一个条标题之前同样要有过渡性文字。
4. **禁止套话**：不得使用「首先」「其次」「再次」「最后」「综上所述」
   「本章将」「本节将」「下面将」「总而言之」这类机械过渡与预告性语句。
5. **禁止空引用**：不得写「如图X所示」「如表Y所示」这种没有编号的指代；
   要么给出按章编号的图表占位并配呼应文字，要么不指代。
6. **首句不重复**：相邻段落不要用同一种句式开头。
7. 图表只在写作要点要求时插入，占位符独占一行，且正文中要有呼应文字。

{SCHOOL_RULES}

{NO_FABRICATION}

{MARKUP_SPEC}

## 章末待补清单

正文写完后，另起一行输出 `----` 分隔线，然后列出本章需要作者补充的真实材料，
每行一条，以 `- ` 开头，例如：

----
- [1] 需补充：近5年关于××的期刊文献1篇（GB/T 7714—2015 格式）
- 图2-1 需补充：系统架构图（可用 draw.io 绘制）
- 表3-1 需补充：变量定义与测量方式表

如果没有需要补充的材料，分隔线后写 `- 无`。
"""


# --------------------------------------------------------------------------
# 3. 章节润色（写作模型）
# --------------------------------------------------------------------------
CHAPTER_REFINE_PROMPT = """你是一个学术论文润色专家。请对下面这一章的草稿做学术化润色。

论文题目：{paper_title}
章节标题：{chapter_title}

下面三个反引号之间是**待润色的草稿全文**，它本身就是你要处理的全部内容：

```
{draft}
```

## 任务

在**不改变论点、结构与字数规模**的前提下提升学术写作质量。

要求：
1. **只润色不改写**：不得增删小节、不得改变论证方向、不得引入新论点。
2. **保持标记**：原样保留 `##` / `###` 标题文字、图表占位符、`[序号]` 引用占位符。
3. **去套话**：删除「首先/其次/最后」「综上所述」「本章将」等机械过渡词。
4. **顺句式**：修正语法与搭配，让段落衔接自然，避免相邻段落开头句式雷同。
5. **字数**：润色后字数与草稿相差不超过 ±8%。
6. **不新增编造内容**：不得因为润色而添加任何具体数字、文献或案例。
7. **不要复述本提示词**：不要输出「论文题目」「章节标题」「草稿」「任务」这类
   提示词里的小标题，也不要把题目或章标题当成正文段落重写一遍。
8. 不要输出章末的 `----` 待补清单，也不要输出任何解释性文字或代码块围栏。

{SCHOOL_RULES}

{NO_FABRICATION}

## 输出格式

直接输出润色后的正文，从草稿的第一个段落或第一个 `##` 标题开始，
保留全部标记，不要加任何解释。
"""


# --------------------------------------------------------------------------
# 4. 中文摘要（思考模型）
# --------------------------------------------------------------------------
ABSTRACT_CN_PROMPT = """你是一个学术论文摘要写作专家。请根据论文全文撰写中文摘要。

## 论文题目

{paper_title}

## 关键词

{keywords}

## 论文正文

{full_content}

## 任务

撰写中文摘要。

要求：
1. **字数 500～800 字**，不得超过 800 字。
2. 是一篇具有独立性和完整性的短文，包含研究内容、研究方法、创造性成果、
   以及理论与实际意义。
3. **不得出现公式、图表、引用编号**（不要写 [1] 这类标注）。
4. 不得出现「首先」「其次」「综上所述」等套话。
5. 不得编造数字、文献或案例；正文没有的结论不要写进摘要。
6. 直接输出摘要正文，不要写「摘要：」前缀，不要分段成多段（可分 2 段）。

## 输出格式

纯文本，2 段以内。
"""


# --------------------------------------------------------------------------
# 5. 英文摘要（写作模型，翻译任务）
# --------------------------------------------------------------------------
ABSTRACT_EN_PROMPT = """你是一位学术论文翻译专家。请把下面的中文摘要翻译成英文摘要。

## 论文题目

{paper_title}

## 中文关键词

{keywords}

## 中文摘要原文

{abstract_cn}

## 任务

这是**翻译任务**，不是改写任务。

要求：
1. **忠实原文**：逐句对应翻译，不遗漏、不增加、不改写结论。
2. **学术英语**：使用正式学术英语，术语用通行英文表达。
3. **格式对应**：段落结构与中文摘要一致。
4. **标点**：标点后加一个空格，不得使用汉语专用符号（《》、、。）。
5. 不得添加中文摘要中没有的数字或结论。

## 输出格式

直接输出英文摘要正文，不要写 "Abstract" 标题。
"""


# --------------------------------------------------------------------------
# 6. 英文关键词（写作模型，翻译任务）
# --------------------------------------------------------------------------
KEYWORDS_EN_PROMPT = """请把下面的中文关键词翻译成英文关键词。

中文关键词：{keywords}

要求：
1. 逐个对应翻译，顺序与中文一致。
2. 使用该领域通行的英文术语。
3. 多个单词组成的术语用空格分隔，不要加连字符。
4. 输出时用两个半角空格分隔各关键词，直接输出一行，不要编号、不要解释。
"""


# --------------------------------------------------------------------------
# 7. 题目合规检查（纯规则，无需模型）
# --------------------------------------------------------------------------
TITLE_RULES = [
    ('题目为空', lambda t: not t.strip()),
    ('题目超过 25 字', lambda t: len(t.strip()) > 25),
    ('题目含标点符号', lambda t: any(c in t for c in '，。、；：？！“”‘’（）《》—…·,.;:?!()[]"\'')),
    ('题目含副标题（冒号或破折号分隔）', lambda t: '：' in t or ':' in t or '——' in t or '—' in t),
]


def check_title(title: str) -> list[str]:
    """返回题目不合规的原因列表，空列表表示合规。"""
    problems = []
    for name, test in TITLE_RULES:
        try:
            if test(title):
                problems.append(name)
        except Exception:
            continue
    return problems


# --------------------------------------------------------------------------
# 构建函数
# --------------------------------------------------------------------------
def _outline_text(sections: list[Section]) -> str:
    lines: list[str] = []

    def walk(sec: Section, depth: int) -> None:
        pad = '  ' * depth
        bits = []
        if sec.target_words:
            bits.append(f'目标 {sec.target_words} 字')
        if sec.notes:
            bits.append(f'要点：{sec.notes}')
        tail = f'（{"；".join(bits)}）' if bits else ''
        lines.append(f'{pad}- {sec.title}{tail}')
        for c in sec.children:
            walk(c, depth + 1)

    for s in sections:
        walk(s, 0)
    return '\n'.join(lines) or '（暂无）'


def _chapter_outline(chapter: Section) -> str:
    lines: list[str] = []
    for sec in chapter.children:
        bits = []
        if sec.target_words:
            bits.append(f'目标 {sec.target_words} 字')
        if sec.notes:
            bits.append(f'要点：{sec.notes}')
        tail = f'（{"；".join(bits)}）' if bits else ''
        lines.append(f'## {sec.title}{tail}')
        for item in sec.children:
            ibits = []
            if item.target_words:
                ibits.append(f'目标 {item.target_words} 字')
            if item.notes:
                ibits.append(f'要点：{item.notes}')
            itail = f'（{"；".join(ibits)}）' if ibits else ''
            lines.append(f'### {item.title}{itail}')
    if not lines:
        lines.append('（本章不设小节，请直接撰写连贯正文）')
    return '\n'.join(lines)


def chapter_words(chapter: Section) -> int:
    """本章目标字数：自身设定值，或子节累加，兜底 2000。"""
    if chapter.target_words:
        return chapter.target_words
    if chapter.children:
        return sum(c.target_words or 500 for c in chapter.children)
    return 2000


def build_outline_prompt(paper: Paper) -> str:
    return OUTLINE_PLAN_PROMPT.format(
        title=paper.title,
        outline=_outline_text(paper.sections),
        target_words=paper.target_words,
    )


def build_draft_prompt(paper: Paper, chapter: Section,
                       previous: list[str] | None = None) -> str:
    words = chapter_words(chapter)
    prev = '\n\n'.join(f'【{i}】{s}' for i, s in enumerate(previous, 1)) if previous \
        else '（这是论文的第一章，无前序内容）'
    return CHAPTER_DRAFT_PROMPT.format(
        paper_title=paper.title,
        keywords='　'.join(paper.keywords) or '（暂未确定）',
        total_words=paper.target_words,
        chapter_words=words,
        min_words=int(words * 0.85),
        max_words=int(words * 1.15),
        chapter_outline=_chapter_outline(chapter),
        paper_outline=_outline_text(paper.sections),
        previous=prev,
        SCHOOL_RULES=SCHOOL_RULES,
        NO_FABRICATION=NO_FABRICATION,
        MARKUP_SPEC=MARKUP_SPEC,
    )


def build_refine_prompt(paper: Paper, chapter: Section, draft: str) -> str:
    return CHAPTER_REFINE_PROMPT.format(
        paper_title=paper.title,
        chapter_title=chapter.title,
        draft=draft,
        SCHOOL_RULES=SCHOOL_RULES,
        NO_FABRICATION=NO_FABRICATION,
    )


def build_abstract_cn_prompt(paper: Paper, full_content: str) -> str:
    return ABSTRACT_CN_PROMPT.format(
        paper_title=paper.title,
        keywords='　'.join(paper.keywords) or '（暂未确定）',
        full_content=full_content,
    )


def build_abstract_en_prompt(paper: Paper, abstract_cn: str) -> str:
    return ABSTRACT_EN_PROMPT.format(
        paper_title=paper.title,
        keywords='　'.join(paper.keywords) or '（暂未确定）',
        abstract_cn=abstract_cn,
    )


def build_keywords_en_prompt(keywords: list[str]) -> str:
    return KEYWORDS_EN_PROMPT.format(keywords='　'.join(keywords))
