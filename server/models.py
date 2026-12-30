# -*- coding: utf-8 -*-
"""论文数据模型。

结构移植自 AIWrite（aiwrite/models/paper.py），做了三处针对性调整：

1. 章节内容不再存 LaTeX，而是存「轻量标记文本」（见 markup 说明），
   这样同一份内容既能按 2022 规范导出 Word，也能导出 LaTeX，
   不必依赖 AIWrite 那套「LaTeX → 正则剥离 → Word」的脆弱转换。
2. 去掉 Figure/Table 独立模型，图表改为正文里的占位符
   `{{FIGURE:标题:说明}}` / `{{TABLE:标题:说明}}`，由导出器统一按章编号。
3. 增加 cover（封面字段）与 outline_raw（用户原始大纲文本），便于回显与重解析。

轻量标记（写作模型只需遵守这几种）：

    ## 1.1 研究背景          → 节标题（level 2）
    ### 1.1.1 数据来源       → 条标题（level 3）
    普通段落文字……            → 正文段落（空行分段）
    {{FIGURE:图题:说明}}      → 图占位
    {{TABLE:表题:说明}}       → 表占位
    [1] [2]                  → 引用序号（右上角上标）
"""
from __future__ import annotations

from typing import Literal
import uuid

from pydantic import BaseModel, Field

# 特殊区段关键词：这些区段不由写作模型逐章生成
SPECIAL_KEYWORDS = ('摘要', 'abstract', '参考文献', 'references',
                    '致谢', 'acknowledg', '附录', 'appendix', '目录')

Level = Literal[0, 1, 2, 3]


class Section(BaseModel):
    """章节。level：0=特殊区段（摘要/参考文献/致谢/附录），1=章，2=节，3=条。"""
    id: str
    title: str
    level: int = Field(default=1, ge=0, le=3)
    target_words: int | None = None
    notes: str | None = None
    children: list['Section'] = Field(default_factory=list)
    draft: str | None = None          # 写作模型产出的草稿
    final: str | None = None          # 润色后的终稿（跳过润色时等于 draft）
    refined: bool = False             # final 是否经过润色
    error: str | None = None          # 最近一次生成失败原因
    checklist: list[str] = Field(default_factory=list)  # 章末「待补材料」清单
    history: list[dict] = Field(default_factory=list)   # 正文版本历史

    def walk(self) -> list['Section']:
        out = [self]
        for c in self.children:
            out.extend(c.walk())
        return out

    def find(self, section_id: str) -> 'Section | None':
        if self.id == section_id:
            return self
        for c in self.children:
            hit = c.find(section_id)
            if hit:
                return hit
        return None

    @property
    def content(self) -> str | None:
        """导出用内容：优先终稿，其次草稿。"""
        return self.final or self.draft

    @property
    def is_special(self) -> bool:
        t = self.title.lower()
        return self.level == 0 or any(k in t for k in SPECIAL_KEYWORDS)


Section.model_rebuild()


class Cover(BaseModel):
    """封面字段，对应 docx_kit.COVER_LABELS 的顺序。"""
    title: str = ''
    department: str = '经济管理学院'
    major: str = '电子商务'
    klass: str = ''
    author: str = ''
    student_no: str = ''
    advisor: str = ''
    advisor_title: str = ''
    outside_advisor: str = ''
    outside_advisor_duty: str = ''
    outside_advisor_org: str = ''
    finished_at: str = ''

    def values(self) -> list[str]:
        return [self.title, self.department, self.major, self.klass,
                self.author, self.student_no, self.advisor, self.advisor_title,
                self.outside_advisor, self.outside_advisor_duty,
                self.outside_advisor_org, self.finished_at]


class Reference(BaseModel):
    """项目文献库条目。正文用 [@id] 引用，定稿同步为 [1] 形式。"""
    id: str = Field(default_factory=lambda: 'ref_' + uuid.uuid4().hex[:10])
    authors: str = ''
    year: int | None = Field(default=None, ge=0, le=2200)
    title: str = ''
    source: str = ''
    type: str = 'J'
    volume: str = ''
    issue: str = ''
    pages: str = ''
    doi: str = ''
    url: str = ''
    note: str = ''
    verified: bool = False
    citation_number: int | None = None

    def formatted(self) -> str:
        """按 GB/T 7714 顺序编码制生成可人工复核的基本条目。"""
        bits = []
        if self.authors.strip(): bits.append(self.authors.strip())
        if self.title.strip(): bits.append(self.title.strip())
        if self.source.strip(): bits.append(self.source.strip())
        if self.year:
            detail = str(self.year)
            if self.volume:
                detail += ',' + self.volume + (f'({self.issue})' if self.issue else '')
                if self.pages: detail += ': ' + self.pages
            bits.append(detail)
        elif self.volume:
            bits.append(self.volume + (f'({self.issue})' if self.issue else '') + ((': ' + self.pages) if self.pages else ''))
        if self.doi.strip(): bits.append('DOI:' + self.doi.strip())
        return '. '.join(bits) if bits else '待补文献条目'


class Paper(BaseModel):
    id: str
    title: str
    outline_raw: str = ''                       # 用户输入的原始大纲文本
    keywords: list[str] = Field(default_factory=list)
    keywords_en: list[str] = Field(default_factory=list)
    references: list[Reference] = Field(default_factory=list)
    research: dict = Field(default_factory=dict)
    research_versions: list[dict] = Field(default_factory=list)
    data_assets: list[dict] = Field(default_factory=list)
    versions: list[dict] = Field(default_factory=list)
    feedback: list[dict] = Field(default_factory=list)
    abstract_cn: str | None = None
    abstract_en: str | None = None
    target_words: int = 12000                   # 学校口径：全文约 1.2 万字
    status: str = 'outline'                     # outline/draft/final
    sections: list[Section] = Field(default_factory=list)
    cover: Cover = Field(default_factory=Cover)
    created_at: str = ''
    updated_at: str = ''

    # ---------- 便捷访问 ----------
    def walk(self) -> list[Section]:
        out: list[Section] = []
        for s in self.sections:
            out.extend(s.walk())
        return out

    def find(self, section_id: str) -> Section | None:
        for s in self.sections:
            hit = s.find(section_id)
            if hit:
                return hit
        return None

    def chapters(self) -> list[Section]:
        """需要写作模型逐章撰写的章（level=1 且非特殊区段）。"""
        return [s for s in self.sections if s.level == 1 and not s.is_special]

    def specials(self) -> list[Section]:
        return [s for s in self.sections if s.is_special]

    def chapter_index(self, chapter: Section) -> int:
        """章序号（从 1 开始），用于图表按章编号（图2-3 / 表2-3）。"""
        chs = self.chapters()
        for i, c in enumerate(chs, 1):
            if c.id == chapter.id:
                return i
        return 0

    def word_count(self) -> int:
        """正文字数（不含摘要、参考文献、致谢、附录）。"""
        n = 0
        for ch in self.chapters():
            for sec in ch.walk():
                if sec.content:
                    n += count_cjk(sec.content)
        return n

    def progress(self) -> dict:
        chs = self.chapters()
        drafted = sum(1 for c in chs if c.draft)
        refined = sum(1 for c in chs if c.final and c.refined)
        return {
            'chapters': len(chs),
            'drafted': drafted,
            'refined': refined,
            'words': self.word_count(),
            'target_words': self.target_words,
            'abstract': bool(self.abstract_cn),
            'abstract_en': bool(self.abstract_en),
        }


def count_cjk(text: str) -> int:
    """粗略字数：中日韩字符按 1 计，其余连续字母数字按 1 个词计。"""
    import re
    text = re.sub(r'\{\{(FIGURE|TABLE):[^}]*\}\}', '', text)
    text = re.sub(r'^#{1,6}\s.*$', '', text, flags=re.M)
    cjk = len(re.findall(r'[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]', text))
    words = len(re.findall(r'[A-Za-z0-9]+', text))
    return cjk + words
