# -*- coding: utf-8 -*-
"""用户上传模板和规则版本的安全持久化。"""
from __future__ import annotations
import json, re, uuid
from datetime import datetime
from pathlib import Path
import config
TEMPLATE_INDEX='index.json'; RULE_INDEX='index.json'; SAFE=re.compile(r'[^0-9A-Za-z._-]')
def now(): return datetime.now().isoformat(timespec='seconds')
def _read(path, default):
    try: return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError): return default
def _write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True); tmp=path.with_suffix(path.suffix+'.tmp'); tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8'); tmp.replace(path)
def _safe_filename(name, fallback): return (SAFE.sub('_',Path(name or fallback).name)[:120] or fallback)
def template_index(): return config.user_templates_dir()/TEMPLATE_INDEX
def rule_index(): return config.rule_sources_dir()/RULE_INDEX
def list_templates(): return sorted(_read(template_index(),[]),key=lambda x:x.get('created_at',''),reverse=True)
def add_template(filename,title,description,data):
    tid='tpl_'+uuid.uuid4().hex[:10]; stored=tid+Path(filename).suffix.lower(); (config.user_templates_dir()/stored).write_bytes(data); item={'id':tid,'title':title.strip() or Path(filename).stem,'description':description.strip(),'original_name':filename,'filename':stored,'created_at':now(),'active':False}; items=list_templates(); items.append(item); _write(template_index(),items); return item
def get_template(tid): return next((x for x in list_templates() if x.get('id')==tid),None)
def set_active_template(tid):
    items=list_templates(); found=False
    for x in items: x['active']=x.get('id')==tid; found=found or x['active']
    if not found: raise KeyError(tid)
    _write(template_index(),items); return get_template(tid)
def delete_template(tid):
    item=get_template(tid)
    if not item: raise KeyError(tid)
    try: (config.user_templates_dir()/item['filename']).unlink(missing_ok=True)
    except OSError: pass
    _write(template_index(),[x for x in list_templates() if x.get('id')!=tid])
def list_rules(): return sorted(_read(rule_index(),[]),key=lambda x:x.get('created_at',''),reverse=True)
def add_rule(title,year,effective_date,notes,metrics,filename,data):
    rid='rule_'+uuid.uuid4().hex[:10]; stored=rid+Path(filename).suffix.lower(); (config.rule_sources_dir()/stored).write_bytes(data); item={'id':rid,'title':title.strip() or Path(filename).stem,'year':year.strip(),'effective_date':effective_date.strip(),'notes':notes.strip(),'metrics':metrics,'original_name':filename,'filename':stored,'created_at':now(),'active':False}; items=list_rules(); items.append(item); _write(rule_index(),items); return item
def get_rule(rid): return next((x for x in list_rules() if x.get('id')==rid),None)
def set_active_rule(rid):
    items=list_rules(); found=False
    for x in items: x['active']=x.get('id')==rid; found=found or x['active']
    if not found: raise KeyError(rid)
    _write(rule_index(),items); return get_rule(rid)
def active_rule(): return next((x for x in list_rules() if x.get('active')),None)
def delete_rule(rid):
    item=get_rule(rid)
    if not item: raise KeyError(rid)
    try: (config.rule_sources_dir()/item['filename']).unlink(missing_ok=True)
    except OSError: pass
    _write(rule_index(),[x for x in list_rules() if x.get('id')!=rid])
