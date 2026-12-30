# -*- coding: utf-8 -*-
"""文献库与正文引用同步。"""
from __future__ import annotations
import re
from models import Paper, Reference

TOKEN = re.compile(r"\[@([A-Za-z0-9_-]+)\]")
NUMERIC = re.compile(r"\[(\d+(?:\s*[,，]\s*\d+)*)\]")


def _walk_content(paper: Paper):
    for chapter in paper.chapters():
        for section in chapter.walk():
            for field in ('draft', 'final'):
                text = getattr(section, field, None)
                if text:
                    yield section, field, text


def sync(paper: Paper) -> dict:
    """按正文首次出现顺序给稳定引用编号，并替换为 [n]。"""
    refs = {r.id: r for r in paper.references}
    order: list[str] = []
    missing: list[str] = []
    numeric_count = 0
    changed = 0

    # 只扫描最终内容。没有终稿的章节使用草稿，避免同一章重复计数。
    seen_sections = set()
    chunks = []
    for chapter in paper.chapters():
        for section in chapter.walk():
            text = section.final or section.draft
            if text:
                chunks.append((section, 'final' if section.final else 'draft', text))

    for section, field, text in chunks:
        for rid in TOKEN.findall(text):
            if rid not in refs:
                if rid not in missing: missing.append(rid)
                continue
            if rid not in order:
                order.append(rid)
        numeric_count += len(NUMERIC.findall(text))

    numbers = {rid: i + 1 for i, rid in enumerate(order)}
    for ref in paper.references:
        ref.citation_number = numbers.get(ref.id)

    for section, field, text in chunks:
        def repl(match):
            rid = match.group(1)
            return '[' + str(numbers[rid]) + ']' if rid in numbers else match.group(0)
        new = TOKEN.sub(repl, text)
        if new != text:
            setattr(section, field, new)
            changed += 1

    paper.updated_at = __import__('datetime').datetime.now().isoformat(timespec='seconds')
    return {
        'changed_sections': changed,
        'used': len(order),
        'total_references': len(paper.references),
        'order': order,
        'missing_tokens': missing,
        'numeric_citations': numeric_count,
        'unreferenced': [r.id for r in paper.references if r.id not in numbers],
        'warning': '已有 [n] 数字引用无法自动判断对应哪篇文献，请人工核对。' if numeric_count else '',
    }


def citation_token(ref_id: str) -> str:
    return '[@' + ref_id + ']'
