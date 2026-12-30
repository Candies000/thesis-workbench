# -*- coding: utf-8 -*-
"""AI 写作服务（FastAPI）。

启动：
    python server/run.py            # 默认 http://127.0.0.1:8765
    python server/run.py --port 9000

接口概览：
    GET  /api/health                      服务与模型配置状态（不含密钥）
    POST /api/ping                        模型连通性探测
    GET  /api/projects                    项目列表
    POST /api/projects                    新建项目（题目 + 大纲）
    GET  /api/projects/{id}               项目详情
    PUT  /api/projects/{id}               改题目/关键词/封面/目标字数
    DELETE /api/projects/{id}             删除项目
    PUT  /api/projects/{id}/outline       保存人工修改后的大纲
    POST /api/projects/{id}/plan          思考模型规划小节
    POST /api/projects/{id}/draft         写作模型写正文（支持断点续写/单章重跑）
    POST /api/projects/{id}/refine        润色（支持跳过）
    POST /api/projects/{id}/abstract      生成中英文摘要
    GET  /api/projects/{id}/export/docx   导出 Word
    GET  /api/projects/{id}/export/tex    导出 LaTeX

根路径直接提供 src/index.html，多文件资源由本服务提供。
"""
from __future__ import annotations

import re
import json
import csv
import io
import uuid
import zipfile
from pathlib import Path
from typing import Literal

from fastapi import Body, FastAPI, HTTPException, Query, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from pydantic import BaseModel, Field

import config
import llm
import pipeline
import prompts
import render_latex
import store
import citations
import custom_store
import reference_import
from models import Cover, Paper, Reference
from outline import outline_to_text

ROOT = Path(__file__).resolve().parent.parent
# 官方资料原件放在工作区层级（与项目根同级），由 /materials 路由对外提供
DOCS_DIR = (ROOT.parent / '华航毕业论文资料').resolve()

app = FastAPI(title='毕业论文 AI 写作服务', version='1.0.0',
              description='北华航天工业学院 电子商务 本科毕业论文全流程工作台 · AI 写作后端')

# 前端与 API 由同一个本地服务提供，保留 CORS 方便调试自定义前端
JOBS: dict[str, dict] = {}


class AccessTokenMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        if config.auth_enabled() and request.url.path.startswith('/api/') and request.url.path not in {'/api/health', '/api/auth/status'}:
            expected = config.access_token()
            supplied = request.headers.get('authorization', '')
            if not expected or supplied != 'Bearer ' + expected:
                return JSONResponse({'detail': '需要访问令牌'}, status_code=401)
        return await call_next(request)


app.add_middleware(AccessTokenMiddleware)


def _job_start(job_id: str | None, pid: str, operation: str, total: int = 1):
    if job_id:
        JOBS[job_id] = {'job_id': job_id, 'pid': pid, 'operation': operation,
                        'phase': '准备中', 'current': 0, 'total': total,
                        'status': 'running', 'message': '', 'updated_at': pipeline.now()}


def _job_update(job_id: str | None, **values):
    if job_id and job_id in JOBS:
        JOBS[job_id].update(values)
        JOBS[job_id]['updated_at'] = pipeline.now()


def _job_finish(job_id: str | None, status: str = 'done', message: str = ''):
    _job_update(job_id, status=status, phase='完成' if status == 'done' else '失败', message=message)


app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'],
    allow_credentials=False,
    allow_methods=['*'],
    allow_headers=['*'],
)


# --------------------------------------------------------------------------
# 请求体
# --------------------------------------------------------------------------
class CreateProject(BaseModel):
    title: str = Field(..., min_length=2, max_length=60)
    outline: str = ''
    keywords: list[str] = Field(default_factory=list)
    target_words: int = Field(default=12000, ge=3000, le=40000)
    cover: Cover | None = None


class ReferenceBody(BaseModel):
    id: str | None = None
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


class ReferenceImportBody(BaseModel):
    text: str = ''
    items: list[ReferenceBody] = Field(default_factory=list)


class UpdateProject(BaseModel):
    title: str | None = None
    keywords: list[str] | None = None
    target_words: int | None = Field(default=None, ge=3000, le=40000)
    cover: Cover | None = None
    abstract_cn: str | None = None
    abstract_en: str | None = None


class OutlineBody(BaseModel):
    outline: str


class ChapterContentBody(BaseModel):
    content: str = ''
    kind: Literal['draft', 'final'] = 'draft'


class ResearchBody(BaseModel):
    research_questions: str = ''
    objectives: str = ''
    variables: str = ''
    hypotheses: str = ''
    data_source: str = ''
    sample_size: str = ''
    analysis_method: str = ''
    ethics_note: str = ''


class FeedbackBody(BaseModel):
    location: str = ''
    content: str
    status: str = 'open'


class SnapshotBody(BaseModel):
    title: str = ''
    note: str = ''


class PlanBody(BaseModel):
    job_id: str | None = None


class DraftBody(BaseModel):
    chapter_id: str | None = None
    job_id: str | None = None      # 指定则只写这一章
    force: bool = False                # 单章重跑：忽略已有草稿


class RefineBody(BaseModel):
    chapter_id: str | None = None
    job_id: str | None = None
    force: bool = False
    skip: bool = False                 # 跳过润色：final 直接取 draft


class AbstractBody(BaseModel):
    force: bool = False
    job_id: str | None = None


class PingBody(BaseModel):
    role: Literal['thinking', 'writing'] = 'writing'


class ModelConfigBody(BaseModel):
    thinking: dict = Field(default_factory=dict)
    writing: dict = Field(default_factory=dict)


# --------------------------------------------------------------------------
# 工具
# --------------------------------------------------------------------------
def _get(pid: str) -> Paper:
    try:
        return store.load(pid)
    except KeyError:
        raise HTTPException(status_code=404, detail=f'项目不存在：{pid}') from None
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None


def _view(paper: Paper) -> dict:
    """给前端的完整视图：模型数据 + 大纲文本 + 进度 + 题目合规检查。"""
    data = paper.model_dump()
    data['outline_text'] = outline_to_text(paper.sections)
    data['progress'] = paper.progress()
    data['title_problems'] = prompts.check_title(paper.title)
    return data


def _safe_name(title: str) -> str:
    name = re.sub(r'[\\/:*?"<>|\s　]+', '_', title).strip('_')
    return name[:40] or '论文'


# --------------------------------------------------------------------------
# 基础
# --------------------------------------------------------------------------
@app.get('/api/health')
def health() -> dict:
    st = config.status()
    st['service'] = 'ok'
    st['projects'] = len(store.list_all())
    st['active_rule_set'] = custom_store.active_rule()
    st['active_template'] = next((x for x in custom_store.list_templates() if x.get('active')), None)
    st['rules'] = {
        'title_max_chars': 25,
        'abstract_cn_max_words': 800,
        'keywords': '3～5 个',
        'conclusion_words': '约 800 字',
        'references': '正文 ≥13 篇（期刊 ≥5、外文 ≥2）',
        'total_words': '约 1.2 万字',
    }
    return st


@app.get('/api/auth/status')
def auth_status() -> dict:
    return {'enabled': config.auth_enabled(), 'configured': bool(config.access_token())}


@app.get('/api/model-config')
def get_model_config() -> dict:
    st = config.status()
    return {'thinking': st['thinking'], 'writing': st['writing'], 'env_source': st['env_source']}


@app.put('/api/model-config')
def update_model_config(body: ModelConfigBody) -> dict:
    for role in ('thinking', 'writing'):
        item = getattr(body, role) or {}
        current = config.thinking_config() if role == 'thinking' else config.writing_config()
        base_url = str(item.get('base_url') or current.base_url).strip()
        api_key = str(item.get('api_key') or current.api_key).strip()
        model = str(item.get('model') or '').strip()
        if not model:
            raise HTTPException(status_code=400, detail=f'{role} 模型名称不能为空')
        config.set_model(role, base_url, api_key, model)
    return get_model_config()


@app.post('/api/ping')
def ping(body: PingBody) -> dict:
    try:
        return llm.ping(body.role)
    except llm.LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from None


# --------------------------------------------------------------------------
# 用户模板与规则版本
# --------------------------------------------------------------------------
@app.get('/api/templates')
def list_custom_templates() -> dict:
    return {'items': custom_store.list_templates()}


@app.post('/api/templates', status_code=201)
async def upload_custom_template(file: UploadFile = File(...), title: str = Form(''),
                                description: str = Form('')) -> dict:
    name = file.filename or ''
    if Path(name).suffix.lower() not in {'.docx', '.dotx'}:
        raise HTTPException(status_code=400, detail='模板只支持 .docx 或 .dotx 文件')
    data = await file.read()
    if len(data) > 25 * 1024 * 1024:
        raise HTTPException(status_code=413, detail='模板文件不能超过 25MB')
    return custom_store.add_template(name, title, description, data)


@app.post('/api/templates/{tid}/activate')
def activate_custom_template(tid: str) -> dict:
    try: return custom_store.set_active_template(tid)
    except KeyError: raise HTTPException(status_code=404, detail='模板不存在') from None


@app.delete('/api/templates/{tid}')
def remove_custom_template(tid: str) -> dict:
    try: custom_store.delete_template(tid)
    except KeyError: raise HTTPException(status_code=404, detail='模板不存在') from None
    return {'deleted': tid}


@app.get('/api/rule-sets')
def list_rule_sets() -> dict:
    return {'items': custom_store.list_rules(), 'active': custom_store.active_rule()}


@app.post('/api/rule-sets', status_code=201)
async def upload_rule_set(file: UploadFile = File(...), title: str = Form(''),
                          year: str = Form(''), effective_date: str = Form(''),
                          notes: str = Form(''), metrics_json: str = Form('{}')) -> dict:
    name = file.filename or ''
    if Path(name).suffix.lower() not in {'.pdf', '.docx', '.doc', '.txt', '.md'}:
        raise HTTPException(status_code=400, detail='规则原件支持 PDF、Word、TXT 或 Markdown')
    try: metrics = json.loads(metrics_json or '{}')
    except ValueError: raise HTTPException(status_code=400, detail='关键指标必须是合法 JSON') from None
    if not isinstance(metrics, dict):
        raise HTTPException(status_code=400, detail='关键指标必须是 JSON 对象')
    data = await file.read()
    if len(data) > 50 * 1024 * 1024:
        raise HTTPException(status_code=413, detail='规则原件不能超过 50MB')
    return custom_store.add_rule(title, year, effective_date, notes, metrics, name, data)


@app.post('/api/rule-sets/{rid}/activate')
def activate_rule_set(rid: str) -> dict:
    try: return custom_store.set_active_rule(rid)
    except KeyError: raise HTTPException(status_code=404, detail='规则版本不存在') from None


@app.delete('/api/rule-sets/{rid}')
def remove_rule_set(rid: str) -> dict:
    try: custom_store.delete_rule(rid)
    except KeyError: raise HTTPException(status_code=404, detail='规则版本不存在') from None
    return {'deleted': rid}


@app.get('/user-templates/{filename}')
def user_template_file(filename: str):
    item = next((x for x in custom_store.list_templates() if x.get('filename') == filename), None)
    if not item: raise HTTPException(status_code=404, detail='模板不存在')
    target = (config.user_templates_dir() / filename).resolve()
    if not target.is_file(): raise HTTPException(status_code=404, detail='模板文件不存在')
    return FileResponse(str(target), filename=item.get('original_name') or filename,
                        media_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document')


@app.get('/rule-sources/{filename}')
def rule_source_file(filename: str):
    item = next((x for x in custom_store.list_rules() if x.get('filename') == filename), None)
    if not item: raise HTTPException(status_code=404, detail='规则原件不存在')
    target = (config.rule_sources_dir() / filename).resolve()
    if not target.is_file(): raise HTTPException(status_code=404, detail='规则原件不存在')
    return FileResponse(str(target), filename=item.get('original_name') or filename,
                        content_disposition_type='inline')


# --------------------------------------------------------------------------
# 项目
# --------------------------------------------------------------------------
@app.get('/api/projects')
def list_projects() -> dict:
    return {'items': store.list_all()}


@app.post('/api/projects', status_code=201)
def create_project(body: CreateProject) -> dict:
    paper = Paper(
        id=store.new_id(),
        title=body.title.strip(),
        keywords=[k.strip() for k in body.keywords if k.strip()][:5],
        target_words=body.target_words,
        created_at=pipeline.now(),
        updated_at=pipeline.now(),
    )
    paper.cover = body.cover or Cover()
    paper.cover.title = paper.title
    if body.outline.strip():
        try:
            pipeline.apply_outline_text(paper, body.outline)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
    store.save(paper)
    return _view(paper)


@app.get('/api/projects/{pid}')
def get_project(pid: str) -> dict:
    return _view(_get(pid))


@app.put('/api/projects/{pid}')
def update_project(pid: str, body: UpdateProject) -> dict:
    paper = _get(pid)
    if body.title is not None:
        paper.title = body.title.strip()
        paper.cover.title = paper.title
    if body.keywords is not None:
        paper.keywords = [k.strip() for k in body.keywords if k.strip()][:5]
    if body.target_words is not None:
        paper.target_words = body.target_words
    if body.cover is not None:
        paper.cover = body.cover
        paper.cover.title = paper.title
    if body.abstract_cn is not None:
        paper.abstract_cn = body.abstract_cn.strip() or None
    if body.abstract_en is not None:
        paper.abstract_en = body.abstract_en.strip() or None
    paper.updated_at = pipeline.now()
    store.save(paper)
    return _view(paper)


@app.get('/api/projects/{pid}/references')
def list_references(pid: str) -> dict:
    paper = _get(pid)
    return {'items': [r.model_dump() | {'formatted': r.formatted(),
                                      'token': citations.citation_token(r.id)}
                      for r in paper.references]}


@app.post('/api/projects/{pid}/references', status_code=201)
def add_reference(pid: str, body: ReferenceBody) -> dict:
    paper = _get(pid)
    if not body.title.strip():
        raise HTTPException(status_code=400, detail='文献题名不能为空')
    ref = Reference(**body.model_dump(exclude={'id'}))
    paper.references.append(ref)
    paper.updated_at = pipeline.now()
    store.save(paper)
    return ref.model_dump() | {'formatted': ref.formatted(), 'token': citations.citation_token(ref.id)}


@app.post('/api/projects/{pid}/references/parse')
def parse_references(pid: str, body: ReferenceImportBody) -> dict:
    _get(pid)
    items = reference_import.parse_text(body.text)
    return {'items': items, 'count': len(items)}


@app.post('/api/projects/{pid}/references/import')
def import_references(pid: str, body: ReferenceImportBody) -> dict:
    paper = _get(pid)
    items = body.items or reference_import.parse_text(body.text)
    def normalized(value: object) -> str:
        return str(value or '').strip().lower().rstrip('.,;。；）)]}')

    existing = {(normalized(r.title), r.year, normalized(r.doi)) for r in paper.references}
    added, skipped = [], 0
    for raw in items:
        item = raw.model_dump(exclude={'id'}) if isinstance(raw, ReferenceBody) else raw
        key = (normalized(item.get('title')), item.get('year'), normalized(item.get('doi')))
        if not key[0] or key in existing:
            skipped += 1
            continue
        ref = Reference(**item)
        paper.references.append(ref); existing.add(key); added.append(ref.model_dump() | {'formatted': ref.formatted(), 'token': citations.citation_token(ref.id)})
    paper.updated_at = pipeline.now(); store.save(paper)
    return {'added': added, 'added_count': len(added), 'skipped': skipped, 'total': len(paper.references)}


@app.post('/api/projects/{pid}/references/import-file')
async def import_reference_file(pid: str, file: UploadFile = File(...)) -> dict:
    data = await file.read()
    try:
        text = data.decode('utf-8-sig')
    except UnicodeDecodeError:
        text = data.decode('gb18030', errors='replace')
    return import_references(pid, ReferenceImportBody(text=text))


@app.put('/api/projects/{pid}/references/{rid}')
def update_reference(pid: str, rid: str, body: ReferenceBody) -> dict:
    paper = _get(pid)
    ref = next((r for r in paper.references if r.id == rid), None)
    if ref is None:
        raise HTTPException(status_code=404, detail='文献不存在')
    for key, value in body.model_dump(exclude={'id'}).items():
        setattr(ref, key, value)
    paper.updated_at = pipeline.now()
    store.save(paper)
    return ref.model_dump() | {'formatted': ref.formatted(), 'token': citations.citation_token(ref.id)}


@app.delete('/api/projects/{pid}/references/{rid}')
def delete_reference(pid: str, rid: str) -> dict:
    paper = _get(pid)
    before = len(paper.references)
    paper.references = [r for r in paper.references if r.id != rid]
    if len(paper.references) == before:
        raise HTTPException(status_code=404, detail='文献不存在')
    paper.updated_at = pipeline.now()
    store.save(paper)
    return {'deleted': rid}


@app.post('/api/projects/{pid}/citations/sync')
def sync_citations(pid: str) -> dict:
    paper = _get(pid)
    result = citations.sync(paper)
    store.save(paper)
    result['references'] = [r.model_dump() | {'formatted': r.formatted()}
                            for r in paper.references]
    return result


@app.delete('/api/projects/{pid}')
def delete_project(pid: str) -> dict:
    _get(pid)
    store.delete(pid)
    return {'deleted': pid}


# --------------------------------------------------------------------------
# 大纲
# --------------------------------------------------------------------------
@app.put('/api/projects/{pid}/outline')
def save_outline(pid: str, body: OutlineBody) -> dict:
    paper = _get(pid)
    try:
        pipeline.apply_outline_text(paper, body.outline)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None
    store.save(paper)
    return _view(paper)


@app.put('/api/projects/{pid}/chapters/{chapter_id}')
def save_chapter_content(pid: str, chapter_id: str, body: ChapterContentBody) -> dict:
    paper = _get(pid)
    chapter = paper.find(chapter_id)
    if chapter is None or chapter not in paper.chapters():
        raise HTTPException(status_code=404, detail='找不到可编辑的章节')
    previous = chapter.final if body.kind == 'final' else chapter.draft
    if previous and previous != body.content:
        chapter.history.append({'id': 'chv_' + uuid.uuid4().hex[:10], 'kind': body.kind,
                                'label': '手动编辑前', 'content': previous,
                                'created_at': pipeline.now()})
    setattr(chapter, body.kind, body.content)
    chapter.history.append({'id': 'chv_' + uuid.uuid4().hex[:10], 'kind': body.kind,
                            'label': '手动保存', 'content': body.content,
                            'created_at': pipeline.now()})
    if body.kind == 'draft' and not chapter.final:
        chapter.refined = False
    chapter.error = None
    paper.updated_at = pipeline.now()
    store.save(paper)
    return _view(paper)


@app.get('/api/projects/{pid}/chapters/{chapter_id}/history')
def chapter_history(pid: str, chapter_id: str) -> dict:
    chapter = _get(pid).find(chapter_id)
    if chapter is None:
        raise HTTPException(status_code=404, detail='找不到章节')
    return {'items': chapter.history}


@app.put('/api/projects/{pid}/research')
def save_research(pid: str, body: ResearchBody) -> dict:
    paper = _get(pid)
    paper.research = body.model_dump()
    paper.updated_at = pipeline.now(); store.save(paper)
    return _view(paper)


@app.get('/api/projects/{pid}/research')
def get_research(pid: str) -> dict:
    return {'research': _get(pid).research}


@app.get('/api/projects/{pid}/research/versions')
def list_research_versions(pid: str) -> dict:
    return {'items': _get(pid).research_versions}


@app.post('/api/projects/{pid}/research/versions', status_code=201)
def create_research_version(pid: str, body: SnapshotBody) -> dict:
    paper = _get(pid)
    item = {
        'id': 'rver_' + uuid.uuid4().hex[:10],
        'title': body.title.strip() or '研究设计快照',
        'note': body.note.strip(),
        'created_at': pipeline.now(),
        'research': dict(paper.research),
    }
    paper.research_versions.append(item)
    paper.updated_at = pipeline.now(); store.save(paper)
    return item


@app.post('/api/projects/{pid}/research/versions/{vid}/restore')
def restore_research_version(pid: str, vid: str) -> dict:
    paper = _get(pid)
    item = next((x for x in paper.research_versions if x.get('id') == vid), None)
    if not item:
        raise HTTPException(status_code=404, detail='研究设计版本不存在')
    paper.research = dict(item.get('research') or {})
    paper.updated_at = pipeline.now(); store.save(paper)
    return {'research': paper.research, 'restored': vid}


@app.delete('/api/projects/{pid}/research/versions/{vid}')
def delete_research_version(pid: str, vid: str) -> dict:
    paper = _get(pid)
    before = len(paper.research_versions)
    paper.research_versions = [x for x in paper.research_versions if x.get('id') != vid]
    if len(paper.research_versions) == before:
        raise HTTPException(status_code=404, detail='研究设计版本不存在')
    paper.updated_at = pipeline.now(); store.save(paper)
    return {'deleted': vid}


@app.post('/api/projects/{pid}/data-assets', status_code=201)
async def upload_data_asset(pid: str, file: UploadFile = File(...), description: str = Form('')) -> dict:
    paper = _get(pid); name = file.filename or ''
    if Path(name).suffix.lower() not in {'.csv', '.txt'}:
        raise HTTPException(status_code=400, detail='当前数据导入支持 CSV 或 TXT，请先从 Excel 导出 CSV')
    data = await file.read()
    if len(data) > 50 * 1024 * 1024: raise HTTPException(status_code=413, detail='数据文件不能超过 50MB')
    folder = config.projects_dir() / f'{pid}_data'; folder.mkdir(parents=True, exist_ok=True)
    asset_id = 'data_' + uuid.uuid4().hex[:10]; stored = asset_id + Path(name).suffix.lower()
    path = folder / stored; path.write_bytes(data)
    try:
        text = data.decode('utf-8-sig')
        rows = list(csv.reader(io.StringIO(text)))
        columns = rows[0] if rows else []; row_count = max(len(rows) - 1, 0)
    except UnicodeDecodeError:
        columns, row_count = [], 0
    asset = {'id': asset_id, 'original_name': name, 'filename': stored,
             'description': description.strip(), 'columns': columns[:100],
             'row_count': row_count, 'size': len(data), 'created_at': pipeline.now()}
    paper.data_assets.append(asset); paper.updated_at = pipeline.now(); store.save(paper)
    return asset


@app.get('/api/projects/{pid}/versions')
def list_versions(pid: str) -> dict:
    return {'items': _get(pid).versions}


@app.post('/api/projects/{pid}/versions', status_code=201)
def create_version(pid: str, body: SnapshotBody) -> dict:
    paper = _get(pid); snap = paper.model_dump()
    item = {'id': 'ver_' + uuid.uuid4().hex[:10], 'title': body.title.strip() or '自动快照',
            'note': body.note.strip(), 'created_at': pipeline.now(), 'paper': snap}
    paper.versions.append({k: v for k, v in item.items() if k != 'paper'})
    # full snapshots are kept separately to avoid bloating project reads
    snap_path = config.versions_dir() / f'{pid}_{item["id"]}.json'
    snap_path.write_text(json.dumps(item, ensure_ascii=False, indent=2), encoding='utf-8')
    paper.updated_at = pipeline.now(); store.save(paper)
    return {k: v for k, v in item.items() if k != 'paper'}


@app.post('/api/projects/{pid}/versions/{vid}/restore')
def restore_version(pid: str, vid: str) -> dict:
    paper = _get(pid)
    path = config.versions_dir() / f'{pid}_{vid}.json'
    if not path.is_file(): raise HTTPException(status_code=404, detail='版本快照不存在')
    try: payload = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError): raise HTTPException(status_code=400, detail='版本快照损坏') from None
    restored = Paper.model_validate(payload.get('paper') or {})
    restored.id = pid; restored.versions = paper.versions; restored.feedback = paper.feedback
    restored.updated_at = pipeline.now(); store.save(restored)
    return _view(restored)


@app.delete('/api/projects/{pid}/versions/{vid}')
def delete_version(pid: str, vid: str) -> dict:
    paper = _get(pid)
    before = len(paper.versions)
    paper.versions = [v for v in paper.versions if v.get('id') != vid]
    if len(paper.versions) == before:
        raise HTTPException(status_code=404, detail='版本不存在')
    path = config.versions_dir() / f'{pid}_{vid}.json'
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass
    paper.updated_at = pipeline.now(); store.save(paper)
    return {'deleted': vid}


@app.get('/api/projects/{pid}/feedback')
def list_feedback(pid: str) -> dict:
    return {'items': _get(pid).feedback}


@app.post('/api/projects/{pid}/feedback', status_code=201)
def add_feedback(pid: str, body: FeedbackBody) -> dict:
    paper = _get(pid); item = {'id': 'fb_' + uuid.uuid4().hex[:10], **body.model_dump(), 'created_at': pipeline.now()}
    paper.feedback.append(item); paper.updated_at = pipeline.now(); store.save(paper); return item


@app.put('/api/projects/{pid}/feedback/{fid}')
def update_feedback(pid: str, fid: str, body: FeedbackBody) -> dict:
    paper = _get(pid); item = next((x for x in paper.feedback if x.get('id') == fid), None)
    if not item: raise HTTPException(status_code=404, detail='反馈不存在')
    item.update(body.model_dump()); paper.updated_at = pipeline.now(); store.save(paper); return item


@app.delete('/api/projects/{pid}/feedback/{fid}')
def delete_feedback(pid: str, fid: str) -> dict:
    paper = _get(pid)
    before = len(paper.feedback)
    paper.feedback = [x for x in paper.feedback if x.get('id') != fid]
    if len(paper.feedback) == before:
        raise HTTPException(status_code=404, detail='反馈不存在')
    paper.updated_at = pipeline.now(); store.save(paper)
    return {'deleted': fid}


@app.get('/api/projects/{pid}/progress/{job_id}')
def get_job_progress(pid: str, job_id: str) -> dict:
    job = JOBS.get(job_id)
    if not job or job.get('pid') != pid: raise HTTPException(status_code=404, detail='进度任务不存在')
    return job


@app.post('/api/projects/{pid}/plan')
def plan(pid: str, body: PlanBody = Body(default=PlanBody())) -> dict:
    paper = _get(pid)
    job_id = body.job_id
    _job_start(job_id, pid, '规划大纲', 1)
    if not paper.sections:
        raise HTTPException(status_code=400,
                            detail='请先填写大纲（至少一行章节标题），再让 AI 规划小节')
    try:
        _job_update(job_id, phase='AI 规划章节', current=0, total=1)
        paper, warnings = pipeline.plan_outline(paper)
        _job_finish(job_id)
    except llm.LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from None
    store.save(paper)
    view = _view(paper)
    view['warnings'] = warnings
    return view


# --------------------------------------------------------------------------
# 写作
# --------------------------------------------------------------------------
@app.post('/api/projects/{pid}/draft')
def draft(pid: str, body: DraftBody = Body(default=DraftBody())) -> dict:
    paper = _get(pid)
    chapters = paper.chapters()
    _job_start(body.job_id, pid, '逐章写作', len(chapters))
    if not chapters:
        raise HTTPException(status_code=400, detail='大纲里没有可写的章，请先规划章节')

    if body.chapter_id:
        target = paper.find(body.chapter_id)
        if target is None or target not in chapters:
            raise HTTPException(status_code=404,
                                detail=f'找不到章节：{body.chapter_id}')
        targets = [target]
    else:
        targets = chapters

    results = []
    for index, ch in enumerate(targets, 1):
        _job_update(body.job_id, phase='写作：' + ch.title, current=index-1, total=len(targets), message='模型正在生成本章')
        _, info = pipeline.draft_chapter(paper, ch, force=body.force)
        results.append(info)
        store.save(paper)          # 每章落盘，中断也能续写
        _job_update(body.job_id, current=index, message='本章已返回')
        if info.get('error'):
            _job_finish(body.job_id, 'error', info.get('error','')); break

    if body.job_id and JOBS.get(body.job_id, {}).get('status') == 'running': _job_finish(body.job_id)
    view = _view(paper)
    view['results'] = results
    return view


@app.post('/api/projects/{pid}/refine')
def refine(pid: str, body: RefineBody = Body(default=RefineBody())) -> dict:
    paper = _get(pid)
    chapters = paper.chapters()
    _job_start(body.job_id, pid, '润色正文', len(chapters))
    if body.chapter_id:
        target = paper.find(body.chapter_id)
        if target is None or target not in chapters:
            raise HTTPException(status_code=404,
                                detail=f'找不到章节：{body.chapter_id}')
        targets = [target]
    else:
        targets = chapters

    results = []
    for index, ch in enumerate(targets, 1):
        _job_update(body.job_id, phase='润色：' + ch.title, current=index-1, total=len(targets))
        before = ch.draft or ch.final or ''
        _, info = pipeline.refine_chapter(paper, ch, skip=body.skip,
                                          force=body.force)
        after = ch.final or ch.draft or ''
        if before and after and before != after:
            ch.history.append({'id': 'chv_' + uuid.uuid4().hex[:10], 'kind': 'final',
                               'label': '润色前', 'content': before,
                               'created_at': pipeline.now()})
            ch.history.append({'id': 'chv_' + uuid.uuid4().hex[:10], 'kind': 'final',
                               'label': '润色后', 'content': after,
                               'created_at': pipeline.now()})
        results.append(info)
        store.save(paper)
        _job_update(body.job_id, current=index)

    _job_finish(body.job_id)
    view = _view(paper)
    view['results'] = results
    return view


@app.post('/api/projects/{pid}/abstract')
def abstract(pid: str, body: AbstractBody = Body(default=AbstractBody())) -> dict:
    paper = _get(pid)
    _job_start(body.job_id, pid, '生成摘要', 1)
    try:
        _job_update(body.job_id, phase='生成中英文摘要')
        result = pipeline.generate_abstract(paper, force=body.force)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None
    except llm.LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from None
    store.save(paper)
    _job_finish(body.job_id)
    view = _view(paper)
    view['result'] = result
    return view


# --------------------------------------------------------------------------
# 导出
# --------------------------------------------------------------------------
@app.get('/api/projects/{pid}/export/docx')
def export_docx(pid: str, template_id: str | None = Query(default=None)) -> FileResponse:
    paper = _get(pid)
    try:
        import render_docx
    except ModuleNotFoundError as exc:
        if exc.name == 'docx':
            raise HTTPException(status_code=503,
                                detail='Word 导出需要 python-docx。请运行 pip install python-docx') from None
        raise
    path = config.exports_dir() / f'{paper.id}.docx'
    selected = custom_store.get_template(template_id) if template_id else next((x for x in custom_store.list_templates() if x.get('active')), None)
    if template_id and not selected:
        raise HTTPException(status_code=404, detail='指定的自定义模板不存在')
    template_path = (config.user_templates_dir() / selected['filename']) if selected else None
    render_docx.build(paper, path, template_path=template_path)
    return FileResponse(
        path=str(path),
        media_type='application/vnd.openxmlformats-officedocument'
                   '.wordprocessingml.document',
        filename=f'{_safe_name(paper.title)}.docx',
    )


@app.get('/api/projects/{pid}/export/tex')
def export_tex(pid: str) -> FileResponse:
    paper = _get(pid)
    path = config.exports_dir() / f'{paper.id}.tex'
    render_latex.build(paper, path)
    return FileResponse(
        path=str(path),
        media_type='application/x-tex; charset=utf-8',
        filename=f'{_safe_name(paper.title)}.tex',
    )


@app.get('/api/projects/{pid}/checklist')
def checklist(pid: str) -> dict:
    """汇总所有章的「待补材料」清单。"""
    paper = _get(pid)
    items = []
    for ch in paper.chapters():
        for item in ch.checklist:
            items.append({'chapter': ch.title, 'item': item})
    return {'items': items, 'total': len(items)}


# --------------------------------------------------------------------------
# 全量备份
# --------------------------------------------------------------------------
@app.get('/api/backup')
def create_backup() -> FileResponse:
    path = config.exports_dir() / f"workbench-backup-{pipeline.now().replace(':', '-')}.zip"
    roots = [('projects', config.projects_dir()), ('exports', config.exports_dir()),
             ('versions', config.versions_dir()), ('user_templates', config.user_templates_dir()), ('rule_sources', config.rule_sources_dir())]
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        for label, root in roots:
            for file in root.rglob('*'):
                if file.is_file() and file != path:
                    z.write(file, f'{label}/{file.relative_to(root)}')
    return FileResponse(str(path), filename=path.name, media_type='application/zip')


@app.post('/api/backup/restore')
async def restore_backup(file: UploadFile = File(...)) -> dict:
    if Path(file.filename or '').suffix.lower() != '.zip':
        raise HTTPException(status_code=400, detail='备份必须是 ZIP 文件')
    raw = await file.read()
    if len(raw) > 200 * 1024 * 1024: raise HTTPException(status_code=413, detail='备份不能超过 200MB')
    roots = {'projects': config.projects_dir(), 'exports': config.exports_dir(),
             'versions': config.versions_dir(), 'user_templates': config.user_templates_dir(), 'rule_sources': config.rule_sources_dir()}
    count = 0
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            for info in z.infolist():
                parts = Path(info.filename).parts
                if len(parts) < 2 or parts[0] not in roots or any(x in {'', '..'} for x in parts):
                    raise HTTPException(status_code=400, detail='备份包含非法路径')
                target = (roots[parts[0]] / Path(*parts[1:])).resolve()
                if roots[parts[0]] not in target.parents: raise HTTPException(status_code=400, detail='备份路径越界')
                if info.is_dir(): target.mkdir(parents=True, exist_ok=True); continue
                target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(z.read(info)); count += 1
    except zipfile.BadZipFile: raise HTTPException(status_code=400, detail='备份文件损坏') from None
    return {'restored_files': count}


# --------------------------------------------------------------------------
# 静态：把工作台挂在根路径
# --------------------------------------------------------------------------
@app.get('/')
def index():
    source = ROOT / 'src' / 'index.html'
    if source.exists():
        return FileResponse(str(source), media_type='text/html; charset=utf-8', headers={'Cache-Control': 'no-store'})
    return JSONResponse({
        'service': 'ok',
        'message': 'AI 写作服务已启动，请访问根地址。',
        'docs': '/docs',
    })


@app.get('/styles/{path:path}')
def style_files(path: str):
    target = (ROOT / 'src' / 'styles' / path).resolve()
    base = (ROOT / 'src' / 'styles').resolve()
    if target != base and base not in target.parents:
        raise HTTPException(status_code=403, detail='forbidden')
    if not target.is_file(): raise HTTPException(status_code=404, detail='not found')
    return FileResponse(str(target), headers={'Cache-Control': 'no-store'})


@app.get('/scripts/{path:path}')
def script_files(path: str):
    target = (ROOT / 'src' / 'scripts' / path).resolve()
    base = (ROOT / 'src' / 'scripts').resolve()
    if target != base and base not in target.parents:
        raise HTTPException(status_code=403, detail='forbidden')
    if not target.is_file(): raise HTTPException(status_code=404, detail='not found')
    return FileResponse(str(target), headers={'Cache-Control': 'no-store'})


@app.get('/src/{path:path}')
def src_files(path: str):
    """开发期直接读 src/ 下的资源（仅本机使用）。"""
    target = (ROOT / 'src' / path).resolve()
    if not str(target).startswith(str((ROOT / 'src').resolve())):
        raise HTTPException(status_code=403, detail='forbidden')
    if not target.is_file():
        raise HTTPException(status_code=404, detail='not found')
    return FileResponse(str(target))


@app.get('/assets/{path:path}')
def assets(path: str):
    target = (ROOT / 'assets' / path).resolve()
    if not str(target).startswith(str((ROOT / 'assets').resolve())):
        raise HTTPException(status_code=403, detail='forbidden')
    if not target.is_file():
        raise HTTPException(status_code=404, detail='not found')
    return FileResponse(str(target))


@app.get('/materials/{path:path}')
def materials(path: str):
    """官方资料原件（PDF）。

    工作台若以 http 方式打开，页面里的相对路径 `../../华航毕业论文资料/`
    会被浏览器收敛到站点根目录而失效，因此这里显式提供同内容的路由。
    只允许读取该目录下的文件，禁止穿越到别处。
    """
    if not DOCS_DIR.is_dir():
        raise HTTPException(status_code=404, detail='未找到官方资料目录')

    try:
        target = (DOCS_DIR / path).resolve()
    except (OSError, ValueError):
        raise HTTPException(status_code=400, detail='非法路径') from None

    # Windows 下大小写不敏感，统一按解析后的真实路径判断是否越界
    if target != DOCS_DIR and DOCS_DIR not in target.parents:
        raise HTTPException(status_code=403, detail='forbidden')
    if not target.is_file():
        raise HTTPException(status_code=404, detail=f'资料不存在：{path}')

    # 不指定 filename，让浏览器按 PDF 内联预览而不是下载
    return FileResponse(str(target), content_disposition_type='inline')


@app.get('/华航毕业论文资料/{path:path}')
def materials_legacy(path: str):
    """兼容旧页面：浏览器把 `../../华航毕业论文资料/x.pdf` 收敛成的绝对路径。

    新版前端已改走 /materials，但用户浏览器里可能还缓存着旧版 dist，
    保留这条路由可让旧页面同样能打开资料，不必强制刷新。
    """
    return materials(path)


if __name__ == '__main__':
    import uvicorn
    uvicorn.run(app, host='127.0.0.1', port=8765)
