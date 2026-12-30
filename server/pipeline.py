# -*- coding: utf-8 -*-
"""写作流水线：规划 → 逐章写作 → 润色 → 摘要。

对应 AIWrite 的 OutlineSuggestStep / ChapterDraftStep / SectionRefineStep /
AbstractGenerateStep，去掉了图片识别与 Mermaid 环节（工作台不做图）。

三个关键行为与 AIWrite 一致：

- **断点续写**：章草稿非空即跳过，只把它的前 200 字摘要喂给后续章节做上下文。
- **单章重跑**：指定 chapter_id 且 force=True 时，只重写这一章。
- **跳过润色**：refine 时 final 直接取 draft，refined 标记为 False。
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone

import llm
import prompts
from models import Paper, Section, count_cjk
from outline import distribute_words, parse_outline

SEP = '----'          # 章末待补清单分隔线
SUMMARY_CHARS = 200

# 润色时模型偶尔会把提示词的小标题当成正文重述，这些标题一律剔除
ECHO_HEADINGS = ('论文题目', '章节标题', '草稿', '任务', '输出格式',
                 '写作要求', '要求', '论文信息', '当前章节', '润色后正文',
                 '润色结果', '正文')


def strip_echo(text: str, drop_lines: tuple[str, ...] = ()) -> str:
    """去掉模型复述提示词产生的伪标题及其紧随的短段落。

    只处理出现在正文开头、且标题文字命中 ECHO_HEADINGS 的区块；
    正文里真正的小节标题（如「1.1 研究背景」）不受影响。
    drop_lines 里的字符串（通常是论文题目与章标题）作为独立段落出现时一并删除。
    """
    drop = {d.strip() for d in drop_lines if d and d.strip()}
    lines = text.split('\n')
    out: list[str] = []
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i].strip()
        m = re.match(r'^#{1,3}\s*(.+?)\s*$', line)
        if m and m.group(1).strip('：: ') in ECHO_HEADINGS:
            # 跳过该标题，以及紧随其后直到下一个标题/空行之前的短段落
            i += 1
            while i < n:
                nxt = lines[i].strip()
                if not nxt:
                    i += 1
                    break
                if re.match(r'^#{1,3}\s', nxt) or nxt.startswith('{{'):
                    break
                i += 1
            continue
        if line and line in drop:
            i += 1
            continue
        out.append(lines[i])
        i += 1
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(out)).strip()


def now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds')


# --------------------------------------------------------------------------
# 输出清洗
# --------------------------------------------------------------------------
_RE_FENCE = re.compile(r'^\s*```[a-zA-Z]*\s*$', re.M)


def clean_markup(text: str) -> str:
    """去掉代码块围栏、首尾空白与模型多余的「好的，以下是」开场白。"""
    text = _RE_FENCE.sub('', text)
    text = re.sub(r'^(好的|当然|以下是|下面是)[^\n]{0,40}[：:]\s*\n+', '', text.strip())
    # 章标题（#）由系统统一输出，模型偶尔会重复写，删掉
    text = re.sub(r'^#\s+.*$', '', text, flags=re.M)
    # 压缩三个以上空行
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def split_checklist(text: str) -> tuple[str, list[str]]:
    """把「正文 + ---- + 待补清单」拆开，返回 (正文, 清单)。"""
    if SEP not in text:
        return text.strip(), []
    body, _, tail = text.partition(SEP)
    items = []
    for line in tail.splitlines():
        line = line.strip()
        if line.startswith('- '):
            line = line[2:].strip()
        elif line.startswith('* '):
            line = line[2:].strip()
        if line and line != '无':
            items.append(line)
    return body.strip(), items


def extract_summary(title: str, content: str, limit: int = SUMMARY_CHARS) -> str:
    """取章节前若干字作为后续章节的上下文摘要。"""
    clean = re.sub(r'\{\{(FIGURE|TABLE):[^}]*\}\}', '', content)
    clean = re.sub(r'^#{1,6}\s.*$', '', clean, flags=re.M)
    clean = re.sub(r'\s+', ' ', clean).strip()
    head = clean[:limit] + ('…' if len(clean) > limit else '')
    return f'{title}：{head}'


def collect_full_content(paper: Paper) -> str:
    """拼出全文正文（供摘要生成）。"""
    parts: list[str] = []
    for ch in paper.chapters():
        for sec in ch.walk():
            if sec.content:
                parts.append(sec.content.strip())
    return '\n\n'.join(parts)


# --------------------------------------------------------------------------
# 1. 大纲：解析 / 规划
# --------------------------------------------------------------------------
def apply_outline_text(paper: Paper, raw: str) -> Paper:
    """用用户给的大纲文本重建章节树（人工改完大纲后调用）。"""
    sections = parse_outline(raw)
    if not sections:
        raise ValueError('大纲解析结果为空，请至少写一行章节标题')
    distribute_words(sections, paper.target_words)
    paper.sections = sections
    paper.outline_raw = raw
    paper.status = 'outline'
    paper.updated_at = now()
    return paper


def plan_outline(paper: Paper) -> tuple[Paper, list[str]]:
    """调用思考模型，为已有的章骨架补齐小节与字数。

    模型只负责「补小节」，章标题以用户骨架为准；模型输出解析失败时
    保持原大纲不变并返回警告，绝不静默丢章节。
    """
    warnings: list[str] = []
    prompt = prompts.build_outline_prompt(paper)
    raw = llm.chat('thinking', prompt, temperature=0.2)
    data = _parse_json(raw)
    if not data or 'chapters' not in data:
        warnings.append('思考模型返回的大纲无法解析，已保留原大纲')
        return paper, warnings

    by_title = {}
    for c in data.get('chapters') or []:
        if isinstance(c, dict) and c.get('title'):
            by_title[_norm(c['title'])] = c
    new_sections: list[Section] = []
    for top in paper.sections:
        if top.is_special:
            new_sections.append(top)
            continue
        planned = by_title.get(_norm(top.title)) or _fuzzy_match(by_title, top.title)
        if not planned:
            warnings.append(f'模型未规划「{top.title}」，保留原结构')
            new_sections.append(top)
            continue
        children: list[Section] = []
        for i, s in enumerate(planned.get('sections') or [], 1):
            if not isinstance(s, dict) or not s.get('title'):
                continue
            sec = Section(
                id=f'{top.id}.{i}',
                title=_strip_num(str(s['title'])),
                level=2,
                target_words=_int(s.get('target_words')),
                notes=_str(s.get('notes')),
            )
            for j, it in enumerate(s.get('items') or [], 1):
                if not isinstance(it, dict) or not it.get('title'):
                    continue
                sec.children.append(Section(
                    id=f'{top.id}.{i}.{j}',
                    title=_strip_num(str(it['title'])),
                    level=3,
                    target_words=_int(it.get('target_words')),
                    notes=_str(it.get('notes')),
                ))
            children.append(sec)
        if not children:
            warnings.append(f'「{top.title}」模型未给出小节，保留原结构')
            new_sections.append(top)
            continue
        top.children = children
        top.target_words = sum(c.target_words or 500 for c in children)
        new_sections.append(top)

    # 保留模型没提到的章；对被改写的章重新编号
    from outline import _renumber  # noqa: PLC0415  （复用编号逻辑）
    _renumber(new_sections)
    paper.sections = new_sections
    paper.updated_at = now()
    return paper, warnings


def _norm(title: str) -> str:
    return re.sub(r'[\s　第章节篇部分0-9一二三四五六七八九十、.．]', '', str(title)).lower()


def _fuzzy_match(pool: dict, title: str) -> dict | None:
    key = _norm(title)
    for k, v in pool.items():
        if k and (k in key or key in k):
            return v
    return None


def _strip_num(title: str) -> str:
    return re.sub(r'^\s*(?:\d+\.)*\d+\s*[、.．]?\s*', '', title).strip() or title


def _parse_json(text: str) -> dict | None:
    """从模型输出里挖出 JSON 对象（容忍代码块围栏与前后废话）。"""
    text = text.strip()
    text = re.sub(r'^```[a-zA-Z]*\s*', '', text)
    text = re.sub(r'\s*```$', '', text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    start = text.find('{')
    end = text.rfind('}')
    if start >= 0 and end > start:
        try:
            return json.loads(text[start:end + 1])
        except json.JSONDecodeError:
            return None
    return None


def _int(v) -> int | None:
    try:
        n = int(v)
        return n if n > 0 else None
    except (TypeError, ValueError):
        return None


def _str(v) -> str | None:
    s = str(v).strip() if v is not None else ''
    return s or None


# --------------------------------------------------------------------------
# 2. 逐章写作（断点续写 / 单章重跑）
# --------------------------------------------------------------------------
def draft_chapter(paper: Paper, chapter: Section, *,
                  force: bool = False) -> tuple[Section, dict]:
    """写一章草稿。已有草稿且未 force 时直接跳过（断点续写）。"""
    info = {'id': chapter.id, 'title': chapter.title, 'skipped': False}
    if chapter.draft and not force:
        info['skipped'] = True
        info['words'] = count_cjk(chapter.draft)
        return chapter, info

    previous: list[str] = []
    for ch in paper.chapters():
        if ch.id == chapter.id:
            break
        if ch.draft:
            previous.append(extract_summary(ch.title, ch.draft))

    prompt = prompts.build_draft_prompt(paper, chapter, previous or None)
    try:
        raw = llm.chat('writing', prompt)
    except llm.LLMError as exc:
        chapter.error = str(exc)
        info['error'] = str(exc)
        return chapter, info

    body, checklist = split_checklist(clean_markup(raw))
    if not body:
        chapter.error = '模型返回内容为空'
        info['error'] = chapter.error
        return chapter, info

    chapter.draft = body
    chapter.final = None          # 草稿变了，终稿作废
    chapter.refined = False
    chapter.error = None
    chapter.checklist = checklist
    info['words'] = count_cjk(body)
    info['checklist'] = checklist
    paper.status = 'draft'
    paper.updated_at = now()
    return chapter, info


# --------------------------------------------------------------------------
# 3. 润色（可跳过）
# --------------------------------------------------------------------------
def refine_chapter(paper: Paper, chapter: Section, *,
                   skip: bool = False, force: bool = False) -> tuple[Section, dict]:
    """润色一章。skip=True 时直接定稿（final=draft）。"""
    info = {'id': chapter.id, 'title': chapter.title, 'skipped': False,
            'refined': False}
    if not chapter.draft:
        info['skipped'] = True
        info['reason'] = '本章还没有草稿'
        return chapter, info
    if chapter.final and chapter.refined and not force:
        info['skipped'] = True
        info['reason'] = '本章已润色'
        return chapter, info

    if skip:
        chapter.final = chapter.draft
        chapter.refined = False
        chapter.error = None
        info['skipped'] = True
        info['reason'] = '按要求跳过润色'
        info['words'] = count_cjk(chapter.final)
        paper.updated_at = now()
        return chapter, info

    prompt = prompts.build_refine_prompt(paper, chapter, chapter.draft)
    try:
        raw = llm.chat('writing', prompt, temperature=0.2)
    except llm.LLMError as exc:
        # 润色失败回退草稿，不丢内容（与 AIWrite 行为一致）
        chapter.final = chapter.draft
        chapter.refined = False
        chapter.error = f'润色失败，已回退草稿：{exc}'
        info['error'] = chapter.error
        info['words'] = count_cjk(chapter.final)
        return chapter, info

    body, checklist = split_checklist(strip_echo(
        clean_markup(raw), drop_lines=(paper.title, chapter.title)))
    if not body:
        chapter.final = chapter.draft
        chapter.refined = False
        chapter.error = '润色返回为空，已回退草稿'
        info['error'] = chapter.error
        return chapter, info

    chapter.final = body
    chapter.refined = True
    chapter.error = None
    # 润色提示词不要求重列清单；模型若额外给了非空清单则采纳，否则保留草稿清单
    if checklist:
        chapter.checklist = checklist
    info['refined'] = True
    info['words'] = count_cjk(body)
    info['checklist'] = chapter.checklist
    paper.status = 'final'
    paper.updated_at = now()
    return chapter, info


# --------------------------------------------------------------------------
# 4. 摘要（中 + 英）与英文关键词
# --------------------------------------------------------------------------
def generate_abstract(paper: Paper, *, force: bool = False) -> dict:
    """生成中文摘要 → 翻译英文摘要 → 翻译英文关键词。"""
    result = {'abstract_cn': False, 'abstract_en': False, 'keywords_en': False}
    full = collect_full_content(paper)
    if not full:
        raise ValueError('还没有任何章节正文，无法生成摘要')

    if paper.abstract_cn and not force:
        result['abstract_cn'] = True
        result['skipped_cn'] = True
    else:
        text = llm.chat('thinking', prompts.build_abstract_cn_prompt(paper, full),
                        temperature=0.2)
        paper.abstract_cn = _plain(text)
        result['abstract_cn'] = True

    if paper.abstract_en and not force:
        result['abstract_en'] = True
        result['skipped_en'] = True
    else:
        text = llm.chat('writing', prompts.build_abstract_en_prompt(
            paper, paper.abstract_cn or ''), temperature=0.1)
        paper.abstract_en = _plain(text)
        result['abstract_en'] = True

    if paper.keywords and not paper.keywords_en:
        try:
            text = llm.chat('writing',
                            prompts.build_keywords_en_prompt(paper.keywords),
                            temperature=0.1, max_tokens=200)
            paper.keywords_en = [k.strip() for k in re.split(r'[\s,，;；]{2,}|[,，;；]',
                                                             _plain(text)) if k.strip()]
            result['keywords_en'] = True
        except llm.LLMError:
            result['keywords_en'] = False   # 关键词翻译失败不阻塞主流程

    result['words_cn'] = count_cjk(paper.abstract_cn or '')
    result['words_en'] = len((paper.abstract_en or '').split())
    paper.updated_at = now()
    return result


def _plain(text: str) -> str:
    """摘要要纯文本：去围栏、去标题前缀、去引用占位。"""
    text = clean_markup(text)
    text = re.sub(r'^(摘要|Abstract)\s*[：:]?\s*', '', text, flags=re.I)
    text = re.sub(r'\[\d+\]', '', text)
    return text.strip()
