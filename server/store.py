# -*- coding: utf-8 -*-
"""项目持久化：一个项目一个 JSON 文件，存在 server/projects/。

写入用「临时文件 + 原子替换」，避免生成过程中断电/崩溃导致文件半截。
"""
from __future__ import annotations

import json
import re
import uuid
from pathlib import Path

import config
from models import Paper

_SAFE = re.compile(r'[^0-9A-Za-z_\-]')


def new_id() -> str:
    return uuid.uuid4().hex[:12]


def _path(pid: str) -> Path:
    if not pid or _SAFE.search(pid):
        raise ValueError('非法的项目 id')
    return config.projects_dir() / f'{pid}.json'


def save(paper: Paper) -> Paper:
    p = _path(paper.id)
    tmp = p.with_suffix('.json.tmp')
    tmp.write_text(paper.model_dump_json(indent=2), encoding='utf-8')
    tmp.replace(p)
    return paper


def load(pid: str) -> Paper:
    p = _path(pid)
    if not p.exists():
        raise KeyError(pid)
    return Paper.model_validate_json(p.read_text(encoding='utf-8'))


def exists(pid: str) -> bool:
    try:
        return _path(pid).exists()
    except ValueError:
        return False


def delete(pid: str) -> None:
    p = _path(pid)
    if p.exists():
        p.unlink()


def list_all() -> list[dict]:
    """返回项目摘要列表（不含正文内容），按更新时间倒序。"""
    out = []
    for f in config.projects_dir().glob('*.json'):
        try:
            data = json.loads(f.read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError):
            continue
        sections = data.get('sections') or []
        chapters = [s for s in sections
                    if s.get('level') == 1
                    and not any(k in str(s.get('title', '')).lower()
                                for k in ('摘要', 'abstract', '参考文献',
                                          'references', '致谢', 'acknowledg',
                                          '附录', 'appendix', '目录'))]
        out.append({
            'id': data.get('id'),
            'title': data.get('title'),
            'status': data.get('status'),
            'chapters': len(chapters),
            'drafted': sum(1 for c in chapters if c.get('draft')),
            'updated_at': data.get('updated_at', ''),
            'created_at': data.get('created_at', ''),
        })
    out.sort(key=lambda x: x.get('updated_at') or '', reverse=True)
    return out
