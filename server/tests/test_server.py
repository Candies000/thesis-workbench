# -*- coding: utf-8 -*-
"""AI 写作后端的离线测试（不调用真实模型）。

覆盖：大纲解析、字数分配、标记解析、提示词护栏、输出清洗、
断点续写 / 单章重跑 / 跳过润色、Word 与 LaTeX 导出、接口 CRUD。

运行：python -m pytest server/tests -q
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import pytest

SERVER = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SERVER))

_TMP = tempfile.mkdtemp(prefix='aiwrite_test_')
os.environ['AIWRITE_PROJECTS_DIR'] = os.path.join(_TMP, 'projects')
os.environ['AIWRITE_EXPORTS_DIR'] = os.path.join(_TMP, 'exports')

import app as api          # noqa: E402
import markup              # noqa: E402
import pipeline            # noqa: E402
import prompts             # noqa: E402
import store               # noqa: E402
from models import Paper, Section, count_cjk   # noqa: E402
from outline import distribute_words, outline_to_text, parse_outline  # noqa: E402


# --------------------------------------------------------------------------
# 大纲
# --------------------------------------------------------------------------
RAW = """摘要
第1章 绪论
1.1 研究背景与意义
1.1.1 现实背景
1.2 国内外研究现状
第2章 研究设计
2.1 模型构建
第5章 结论与建议
5.1 主要结论
参考文献
致谢
"""


def test_parse_outline_levels():
    secs = parse_outline(RAW)
    titles = [s.title for s in secs]
    assert titles[0] == '摘要'
    assert titles[-1] == '致谢'
    ch = [s for s in secs if not s.is_special]
    assert len(ch) == 3
    # 编号按真实顺序重排：原文写「第5章」但实际是第 3 章
    assert ch[2].title.startswith('第3章')
    assert ch[0].children[0].title.startswith('1.1')
    assert ch[0].children[0].children[0].title.startswith('1.1.1')
    # 特殊区段 level=0
    assert all(s.level == 0 for s in secs if s.is_special)


def test_parse_outline_markdown():
    secs = parse_outline('# 第1章 绪论\n## 1.1 研究背景\n### 1.1.1 现实背景\n')
    assert len(secs) == 1
    assert secs[0].children[0].level == 2
    assert secs[0].children[0].children[0].level == 3


def test_parse_outline_notes_and_words():
    secs = parse_outline('第1章 绪论\n1.1 研究背景 [800字]（备注：说明选题价值）\n')
    sec = secs[0].children[0]
    assert sec.target_words == 800
    assert sec.notes == '说明选题价值'


def test_parse_outline_empty():
    assert parse_outline('') == []
    assert parse_outline('   \n\n  ') == []


def test_distribute_words_conclusion_fixed():
    secs = parse_outline(RAW)
    distribute_words(secs, 12000)
    conclusion = [s for s in secs if '结论' in s.title][0]
    assert conclusion.target_words == 800
    # 叶子节点都有字数
    for ch in [s for s in secs if not s.is_special]:
        for sec in ch.walk():
            assert sec.target_words, f'{sec.title} 没有字数'


def test_distribute_words_respects_specified():
    secs = parse_outline('第1章 绪论\n1.1 背景 [1500字]\n1.2 现状\n第2章 结论\n2.1 小结\n')
    distribute_words(secs, 12000)
    assert secs[0].children[0].target_words == 1500
    assert secs[0].children[1].target_words > 0


def test_outline_roundtrip():
    secs = parse_outline(RAW)
    distribute_words(secs, 12000)
    text = outline_to_text(secs)
    again = parse_outline(text)
    assert len(again) == len(secs)


# --------------------------------------------------------------------------
# 标记解析
# --------------------------------------------------------------------------
def test_parse_blocks():
    blocks = markup.parse(
        '## 1.1 背景\n\n正文一[1]。\n\n### 1.1.1 现实\n\n正文二。\n\n'
        '{{FIGURE:图1-1 链路:说明}}\n\n{{TABLE:表1-1 变量:说明}}\n')
    kinds = [b[0] for b in blocks]
    assert kinds == ['h2', 'p', 'h3', 'p', 'fig', 'tab']
    assert blocks[4][1] == '图1-1 链路'
    assert blocks[5][2] == '说明'


def test_parse_strips_checklist():
    blocks = markup.parse('正文。\n----\n- [1] 需补文献\n- 图1-1 需补图\n')
    assert len(blocks) == 1
    assert blocks[0][1] == '正文。'


def test_parse_merges_wrapped_lines():
    blocks = markup.parse('这是一段\n被拆成两行的文字。\n')
    assert len(blocks) == 1
    assert blocks[0][1] == '这是一段 被拆成两行的文字。'


def test_split_cites():
    parts = markup.split_cites('研究[1]与实践[2,3]表明[4-6]。')
    assert [p[1] for p in parts] == [False, True, False, True, False, True, False]


def test_normalize_heading():
    assert markup.normalize_heading('1.1 研究背景') == '1.1\u3000研究背景'
    assert markup.normalize_heading('1.1\u3000研究背景') == '1.1\u3000研究背景'
    assert markup.normalize_heading('1.2.1 现状') == '1.2.1\u3000现状'
    assert markup.normalize_heading('研究背景') == '研究背景'
    # 解析时即归一化
    blocks = markup.parse('## 1.1 背景\n\n正文。')
    assert blocks[0] == ('h2', '1.1\u3000背景')


def test_normalize_caption():
    assert markup.normalize_caption('图1-1 链路', 'fig', 1, 1) == '图1-1　链路'
    # 章号不符时按实际章重排
    assert markup.normalize_caption('图9-9 链路', 'fig', 2, 3) == '图2-3　链路'
    # 缺编号时补上
    assert markup.normalize_caption('系统架构图', 'fig', 2, 3) == '图2-3　系统架构图'


# --------------------------------------------------------------------------
# 提示词护栏
# --------------------------------------------------------------------------
def test_prompts_contain_school_rules_and_guardrail():
    paper = Paper(id='p', title='直播电商对消费者购买意愿的影响研究')
    paper.sections = parse_outline(RAW)
    for prompt in (prompts.build_draft_prompt(paper, paper.chapters()[0]),
                   prompts.build_refine_prompt(paper, paper.chapters()[0], '草稿')):
        assert '要求：' in prompt
        assert '严禁编造' in prompt
        assert '不得编造参考文献条目' in prompt
        assert 'GB/T 7714' in prompt
        assert '过渡' in prompt


def test_prompts_no_placeholder_leak():
    """所有 {name} 占位符都必须被 format 填掉，不能漏到发给模型的文本里。"""
    import re
    paper = Paper(id='p', title='测试题目')
    paper.sections = parse_outline(RAW)
    for prompt in (prompts.build_outline_prompt(paper),
                   prompts.build_draft_prompt(paper, paper.chapters()[0]),
                   prompts.build_refine_prompt(paper, paper.chapters()[0], '草稿'),
                   prompts.build_abstract_cn_prompt(paper, '正文'),
                   prompts.build_abstract_en_prompt(paper, '中文摘要'),
                   prompts.build_keywords_en_prompt(['直播电商'])):
        leaked = re.findall(r'(?<!\{)\{[a-z_]+\}(?!\})', prompt)
        assert not leaked, f'未填充的占位符：{leaked}'


def test_title_check():
    assert prompts.check_title('直播电商对消费者购买意愿的影响研究') == []
    assert '题目超过 25 字' in prompts.check_title('直' * 30)
    assert '题目含标点符号' in prompts.check_title('直播电商：购买意愿')
    assert '题目为空' in prompts.check_title('  ')


# --------------------------------------------------------------------------
# 输出清洗
# --------------------------------------------------------------------------
def test_clean_markup():
    out = pipeline.clean_markup('```latex\n## 1.1 背景\n\n正文。\n```')
    assert '```' not in out
    assert out.startswith('## 1.1 背景')


def test_clean_markup_drops_chapter_heading():
    out = pipeline.clean_markup('# 第1章 绪论\n\n正文。')
    assert '# 第1章' not in out


def test_split_checklist():
    body, items = pipeline.split_checklist('正文。\n----\n- [1] 需补文献\n- 图1-1 需补图')
    assert body == '正文。'
    assert items == ['[1] 需补文献', '图1-1 需补图']


def test_split_checklist_none():
    body, items = pipeline.split_checklist('正文。')
    assert body == '正文。'
    assert items == []


def test_strip_echo():
    bad = ('## 论文题目\n\n某题目\n\n## 章节标题\n\n第1章　绪论\n\n'
           '## 草稿\n\n真正的正文。\n\n## 1.1 背景\n\n正文二。')
    out = pipeline.strip_echo(bad, drop_lines=('某题目', '第1章　绪论'))
    assert '论文题目' not in out
    assert '章节标题' not in out
    assert '某题目' not in out
    assert '真正的正文。' in out
    assert '## 1.1 背景' in out


def test_strip_echo_keeps_normal_content():
    ok = '直播电商重塑了购物路径。\n\n## 1.1 研究背景\n\n正文。'
    assert pipeline.strip_echo(ok) == ok


def test_extract_summary():
    s = pipeline.extract_summary('第1章', '## 标题\n\n' + '字' * 500)
    assert s.startswith('第1章：')
    assert len(s) < 300


def test_count_cjk():
    assert count_cjk('直播电商') == 4
    assert count_cjk('## 1.1 标题') == 0       # 标题行整行不计入
    assert count_cjk('{{FIGURE:图1-1 链路:说明}}') == 0
    assert count_cjk('abc def') == 2


# --------------------------------------------------------------------------
# 断点续写 / 单章重跑 / 跳过润色（用假模型）
# --------------------------------------------------------------------------
class FakeLLM:
    """记录调用次数的假模型。"""

    def __init__(self, reply='## 1.1 背景\n\n正文。\n----\n- [1] 需补文献'):
        self.reply = reply
        self.calls = 0

    def __call__(self, role, prompt, **kw):
        self.calls += 1
        return self.reply


@pytest.fixture()
def paper():
    p = Paper(id='t', title='直播电商对消费者购买意愿的影响研究')
    p.sections = parse_outline(RAW)
    distribute_words(p.sections, 12000)
    return p


def test_draft_resumes(monkeypatch, paper):
    fake = FakeLLM()
    monkeypatch.setattr(pipeline.llm, 'chat', fake)
    ch = paper.chapters()[0]

    pipeline.draft_chapter(paper, ch)
    assert fake.calls == 1
    assert ch.draft

    # 第二次不 force：跳过，不再调模型
    _, info = pipeline.draft_chapter(paper, ch)
    assert fake.calls == 1
    assert info['skipped'] is True

    # force：单章重跑
    _, info = pipeline.draft_chapter(paper, ch, force=True)
    assert fake.calls == 2
    assert info['skipped'] is False


def test_draft_clears_final(monkeypatch, paper):
    monkeypatch.setattr(pipeline.llm, 'chat', FakeLLM())
    ch = paper.chapters()[0]
    ch.draft = '旧草稿'
    ch.final = '旧终稿'
    ch.refined = True
    pipeline.draft_chapter(paper, ch, force=True)
    assert ch.final is None
    assert ch.refined is False


def test_draft_records_error(monkeypatch, paper):
    def boom(role, prompt, **kw):
        raise pipeline.llm.LLMError('模型挂了')
    monkeypatch.setattr(pipeline.llm, 'chat', boom)
    ch = paper.chapters()[0]
    _, info = pipeline.draft_chapter(paper, ch)
    assert '模型挂了' in info['error']
    assert ch.error
    assert ch.draft is None


def test_refine_skip(monkeypatch, paper):
    monkeypatch.setattr(pipeline.llm, 'chat', FakeLLM())
    ch = paper.chapters()[0]
    ch.draft = '草稿正文'
    _, info = pipeline.refine_chapter(paper, ch, skip=True)
    assert info['skipped'] is True
    assert ch.final == ch.draft
    assert ch.refined is False


def test_refine_falls_back_on_error(monkeypatch, paper):
    def boom(role, prompt, **kw):
        raise pipeline.llm.LLMError('润色失败')
    monkeypatch.setattr(pipeline.llm, 'chat', boom)
    ch = paper.chapters()[0]
    ch.draft = '草稿正文'
    _, info = pipeline.refine_chapter(paper, ch)
    assert ch.final == ch.draft          # 回退草稿，不丢内容
    assert ch.refined is False
    assert '润色失败' in ch.error


def test_refine_keeps_checklist(monkeypatch, paper):
    monkeypatch.setattr(pipeline.llm, 'chat',
                        FakeLLM('## 1.1 背景\n\n润色后的正文。'))
    ch = paper.chapters()[0]
    ch.draft = '草稿'
    ch.checklist = ['[1] 需补文献']
    pipeline.refine_chapter(paper, ch)
    assert ch.refined is True
    assert ch.checklist == ['[1] 需补文献']


def test_refine_skips_without_draft(monkeypatch, paper):
    fake = FakeLLM()
    monkeypatch.setattr(pipeline.llm, 'chat', fake)
    ch = paper.chapters()[0]
    _, info = pipeline.refine_chapter(paper, ch)
    assert info['skipped'] is True
    assert fake.calls == 0


def test_refine_skips_already_refined(monkeypatch, paper):
    fake = FakeLLM()
    monkeypatch.setattr(pipeline.llm, 'chat', fake)
    ch = paper.chapters()[0]
    ch.draft = '草稿'
    ch.final = '终稿'
    ch.refined = True
    _, info = pipeline.refine_chapter(paper, ch)
    assert info['skipped'] is True
    assert fake.calls == 0


def test_generate_abstract_requires_content(monkeypatch, paper):
    monkeypatch.setattr(pipeline.llm, 'chat', FakeLLM())
    with pytest.raises(ValueError):
        pipeline.generate_abstract(paper)


def test_generate_abstract(monkeypatch, paper):
    replies = ['中文摘要内容。', 'English abstract.', 'live commerce  purchase intention']
    it = iter(replies)
    monkeypatch.setattr(pipeline.llm, 'chat', lambda role, prompt, **kw: next(it))
    paper.keywords = ['直播电商', '购买意愿']
    paper.chapters()[0].draft = '正文'
    result = pipeline.generate_abstract(paper)
    assert result['abstract_cn'] and result['abstract_en']
    assert paper.abstract_cn == '中文摘要内容。'
    assert paper.keywords_en == ['live commerce', 'purchase intention']


def test_abstract_strips_citations(monkeypatch, paper):
    monkeypatch.setattr(pipeline.llm, 'chat',
                        lambda role, prompt, **kw: '摘要：[1]研究内容。')
    paper.chapters()[0].draft = '正文'
    pipeline.generate_abstract(paper)
    assert '[1]' not in paper.abstract_cn
    assert not paper.abstract_cn.startswith('摘要')


# --------------------------------------------------------------------------
# 导出
# --------------------------------------------------------------------------
@pytest.fixture()
def full_paper(paper):
    paper.keywords = ['直播电商', '购买意愿']
    paper.keywords_en = ['live commerce', 'purchase intention']
    paper.abstract_cn = '本文研究直播电商对消费者购买意愿的影响。'
    paper.abstract_en = 'This paper studies live-streaming e-commerce.'
    ch = paper.chapters()[0]
    ch.draft = ('## 1.1　研究背景\n\n直播电商重塑决策链路[1]。\n\n'
                '### 1.1.1　现实背景\n\n规模持续扩张[2]。\n\n'
                '{{FIGURE:图1-1 交易链路:展示完整环节}}\n\n'
                '{{TABLE:表1-1 变量定义:列出变量与测量方式}}\n'
                '----\n- [1] 需补文献')
    ch.final = ch.draft
    ch.refined = True
    ch.checklist = ['[1] 需补文献']
    return paper


def test_export_docx(full_paper, tmp_path):
    from docx import Document
    import render_docx
    path = render_docx.build(full_paper, tmp_path / 't.docx')
    assert path.exists() and path.stat().st_size > 10000

    doc = Document(str(path))
    texts = [p.text for p in doc.paragraphs]
    joined = '\n'.join(texts)
    assert '毕业设计报告(论文)' in joined          # 封面
    assert '原创性及知识产权声明' in joined          # 声明
    assert '摘　　要' in joined and 'Abstract' in joined
    assert '目　　录' in joined
    assert '第1章　绪论' in joined
    assert '致　　谢' in joined and '参考文献' in joined
    assert '附　　录' in joined and '成绩单' in joined
    assert '【待补】' in joined                    # 未写部分留占位
    assert '----' not in joined                    # 章末清单不进正文
    assert len(doc.sections) == 4                  # 封面/摘要/目录/正文

    # 标题套用内置样式，目录域才能收录
    styles = {p.style.name for p in doc.paragraphs if p.text.strip()}
    assert 'Heading 1' in styles and 'Heading 2' in styles

    # 引用做成上标
    cite_runs = [r for p in doc.paragraphs for r in p.runs
                 if r.text == '[1]' and r.font.superscript]
    assert cite_runs

    # 图表题按章编号
    assert '图1-1　交易链路' in joined
    assert '表1-1　变量定义' in joined

    # 不代填参考文献
    assert '本系统不会代填任何文献条目' in joined


def test_export_groups_checklist_by_chapter(full_paper, tmp_path):
    """各章的 [n] 占位编号会重复，参考文献区必须按章分组并提醒重新编号。"""
    from docx import Document
    import render_docx
    ch2 = full_paper.chapters()[1]
    ch2.draft = '## 2.1　模型构建\n\n正文[1]。'
    ch2.final = ch2.draft
    ch2.checklist = ['[1] 需补充：第2章的文献']

    path = render_docx.build(full_paper, tmp_path / 't.docx')
    joined = '\n'.join(p.text for p in Document(str(path)).paragraphs)
    assert f'【{full_paper.chapters()[0].title}】引用的待补文献' in joined
    assert f'【{ch2.title}】引用的待补文献' in joined
    assert '编号提醒' in joined


def test_export_latex_groups_checklist(full_paper, tmp_path):
    import render_latex
    ch2 = full_paper.chapters()[1]
    ch2.draft = '## 2.1　模型构建\n\n正文[1]。'
    ch2.final = ch2.draft
    ch2.checklist = ['[1] 需补充：第2章的文献']
    tex = render_latex.build(full_paper, tmp_path / 't.tex').read_text(encoding='utf-8')
    assert f'【{full_paper.chapters()[0].title}】引用的待补文献' in tex
    assert f'【{ch2.title}】引用的待补文献' in tex
    assert '编号提醒' in tex


def test_export_docx_page_numbers(full_paper, tmp_path):
    from docx import Document
    from docx.oxml.ns import qn
    import render_docx
    path = render_docx.build(full_paper, tmp_path / 't.docx')
    doc = Document(str(path))
    fmts = []
    for s in doc.sections:
        pg = s._sectPr.find(qn('w:pgNumType'))
        fmts.append(None if pg is None else pg.get(qn('w:fmt')))
    assert fmts[0] is None                 # 封面无页码
    assert fmts[1] == 'upperRoman'         # 摘要罗马页码
    assert fmts[3] == 'decimal'            # 正文阿拉伯页码


def test_export_latex(full_paper, tmp_path):
    import render_latex
    path = render_latex.build(full_paper, tmp_path / 't.tex')
    tex = path.read_text(encoding='utf-8')
    assert r'\documentclass' in tex
    assert r'\begin{document}' in tex and r'\end{document}' in tex
    assert r'\tableofcontents' in tex
    assert r'\section{绪论}' in tex
    assert r'\subsection{研究背景}' in tex
    assert r'\textsuperscript{[1]}' in tex
    assert r'\caption*{图1-1　交易链路}' in tex
    assert r'\toprule' in tex              # 三线表
    assert '----' not in tex
    assert r'\pending{' in tex


def test_export_latex_escapes(full_paper, tmp_path):
    import render_latex
    full_paper.chapters()[0].draft = '## 1.1　背景\n\n含 100% 与 $ 符号的正文。'
    full_paper.chapters()[0].final = full_paper.chapters()[0].draft
    path = render_latex.build(full_paper, tmp_path / 't.tex')
    tex = path.read_text(encoding='utf-8')
    assert r'100\%' in tex
    assert r'\$' in tex


# --------------------------------------------------------------------------
# 存储
# --------------------------------------------------------------------------
def test_store_roundtrip(full_paper):
    store.save(full_paper)
    loaded = store.load(full_paper.id)
    assert loaded.title == full_paper.title
    assert loaded.chapters()[0].draft == full_paper.chapters()[0].draft
    assert loaded.chapters()[0].checklist == ['[1] 需补文献']
    items = store.list_all()
    assert any(i['id'] == full_paper.id for i in items)
    store.delete(full_paper.id)
    with pytest.raises(KeyError):
        store.load(full_paper.id)


def test_store_rejects_bad_id():
    with pytest.raises(ValueError):
        store.load('../etc/passwd')


# --------------------------------------------------------------------------
# 接口
# --------------------------------------------------------------------------
@pytest.fixture()
def client():
    from fastapi.testclient import TestClient
    return TestClient(api.app)


def test_health(client):
    r = client.get('/api/health')
    assert r.status_code == 200
    body = r.json()
    assert body['service'] == 'ok'
    assert 'api_key' not in str(body)       # 绝不回传密钥
    assert body['rules']['title_max_chars'] == 25


def test_create_and_get(client):
    r = client.post('/api/projects', json={
        'title': '直播电商对消费者购买意愿的影响研究',
        'outline': RAW,
        'keywords': ['直播电商', '购买意愿'],
    })
    assert r.status_code == 201
    body = r.json()
    pid = body['id']
    assert body['title_problems'] == []
    assert body['progress']['chapters'] == 3
    assert 'outline_text' in body

    r = client.get(f'/api/projects/{pid}')
    assert r.status_code == 200
    assert r.json()['id'] == pid

    r = client.get('/api/projects')
    assert any(i['id'] == pid for i in r.json()['items'])

    r = client.delete(f'/api/projects/{pid}')
    assert r.status_code == 200
    assert client.get(f'/api/projects/{pid}').status_code == 404


def test_create_rejects_empty_outline(client):
    r = client.post('/api/projects', json={'title': '测试题目', 'outline': '   '})
    assert r.status_code == 201              # 空大纲允许创建，稍后补
    assert r.json()['sections'] == []


def test_update_cover(client):
    pid = client.post('/api/projects', json={'title': '测试题目'}).json()['id']
    r = client.put(f'/api/projects/{pid}', json={
        'cover': {'author': '张三', 'student_no': '20230101'},
        'keywords': ['甲', '乙', '丙', '丁', '戊', '己'],   # 超过 5 个应截断
    })
    assert r.status_code == 200
    body = r.json()
    assert body['cover']['author'] == '张三'
    assert len(body['keywords']) == 5


def test_save_outline(client):
    pid = client.post('/api/projects', json={'title': '测试题目'}).json()['id']
    r = client.put(f'/api/projects/{pid}/outline',
                   json={'outline': '第1章 绪论\n1.1 背景\n第2章 结论\n'})
    assert r.status_code == 200
    titles = [s['title'] for s in r.json()['sections']]
    assert titles == ['第1章　绪论', '第2章　结论']


def test_save_outline_rejects_empty(client):
    pid = client.post('/api/projects', json={'title': '测试题目'}).json()['id']
    r = client.put(f'/api/projects/{pid}/outline', json={'outline': '  \n '})
    assert r.status_code == 400


def test_plan_requires_outline(client):
    pid = client.post('/api/projects', json={'title': '测试题目'}).json()['id']
    r = client.post(f'/api/projects/{pid}/plan')
    assert r.status_code == 400
    assert '大纲' in r.json()['detail']


def test_draft_requires_chapters(client):
    pid = client.post('/api/projects', json={'title': '测试题目'}).json()['id']
    r = client.post(f'/api/projects/{pid}/draft', json={})
    assert r.status_code == 400


def test_draft_unknown_chapter(client):
    pid = client.post('/api/projects', json={'title': '测试题目', 'outline': RAW}).json()['id']
    r = client.post(f'/api/projects/{pid}/draft', json={'chapter_id': 'nope'})
    assert r.status_code == 404


def test_draft_via_api(monkeypatch, client):
    monkeypatch.setattr(pipeline.llm, 'chat', FakeLLM())
    pid = client.post('/api/projects', json={'title': '测试题目', 'outline': RAW}).json()['id']
    r = client.post(f'/api/projects/{pid}/draft', json={'chapter_id': 'ch1'})
    assert r.status_code == 200
    results = r.json()['results']
    assert len(results) == 1 and results[0]['id'] == 'ch1'
    assert r.json()['progress']['drafted'] == 1


def test_export_endpoints(client, monkeypatch):
    monkeypatch.setattr(pipeline.llm, 'chat', FakeLLM())
    pid = client.post('/api/projects', json={
        'title': '直播电商对消费者购买意愿的影响研究',
        'outline': RAW, 'keywords': ['直播电商'],
    }).json()['id']
    client.post(f'/api/projects/{pid}/draft', json={'chapter_id': 'ch1'})

    r = client.get(f'/api/projects/{pid}/export/docx')
    assert r.status_code == 200
    assert r.content[:2] == b'PK'            # docx 是 zip
    assert '.docx' in r.headers['content-disposition']

    r = client.get(f'/api/projects/{pid}/export/tex')
    assert r.status_code == 200
    assert r'\documentclass' in r.content.decode('utf-8')
    assert '.tex' in r.headers['content-disposition']


def test_checklist_endpoint(client, monkeypatch):
    monkeypatch.setattr(pipeline.llm, 'chat', FakeLLM())
    pid = client.post('/api/projects', json={'title': '测试题目', 'outline': RAW}).json()['id']
    client.post(f'/api/projects/{pid}/draft', json={'chapter_id': 'ch1'})
    r = client.get(f'/api/projects/{pid}/checklist')
    assert r.status_code == 200
    assert r.json()['total'] >= 1


def test_404_for_missing_project(client):
    assert client.get('/api/projects/deadbeef').status_code == 404
    assert client.get('/api/projects/deadbeef/export/docx').status_code == 404


# --------------------------------------------------------------------------
# 静态资源
# --------------------------------------------------------------------------
def test_assets_route_serves_template(client):
    r = client.get('/assets/templates/02_开题报告模板.docx')
    assert r.status_code == 200
    assert r.content[:2] == b'PK'


def test_materials_route_serves_pdf_inline(client):
    """经服务打开工作台时，资料原件必须能从 /materials 取到，且内联预览。"""
    name = '02_本科生毕业设计报告（论文）撰写规范_2022修订.pdf'
    r = client.get('/materials/' + name)
    assert r.status_code == 200
    assert r.content[:4] == b'%PDF'
    assert r.headers['content-type'].startswith('application/pdf')
    assert 'attachment' not in r.headers.get('content-disposition', '')


def test_materials_route_rejects_traversal(client):
    assert client.get('/materials/..%2f..%2fserver/app.py').status_code in (400, 403, 404)
    assert client.get('/materials/不存在.pdf').status_code == 404


def test_materials_legacy_path_still_works(client):
    """旧版页面把相对路径收敛成 /华航毕业论文资料/x.pdf，这条路由必须兜住。"""
    name = '01_关于做好2027届本科毕业设计（论文）工作的通知.pdf'
    r = client.get('/华航毕业论文资料/' + name)
    assert r.status_code == 200
    assert r.content[:4] == b'%PDF'
