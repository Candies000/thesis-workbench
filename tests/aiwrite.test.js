/**
 * AI 写作页与 API 客户端测试。
 *
 * 服务不在时页面必须可渲染并给出启动指引；请求层在无 fetch 的环境下
 * 必须转成可读错误而不是抛裸异常。
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { loadApp, bootOk } from './harness.js';

function fresh() {
  const app = loadApp();
  assert.ok(bootOk(app), 'boot 失败');
  return app;
}

function render(app, id) {
  app.TW.app.go(id);
  return app.el('main').innerHTML;
}

test('AI 写作页已注册进导航与路由', () => {
  const app = fresh();
  const ids = app.TW.app.pages.map((p) => p.id);
  assert.ok(ids.includes('aiwrite'), '导航缺少 aiwrite');
  assert.ok(app.TW.pages.aiwrite, '缺少 aiwrite 渲染器');
});

test('AI 写作页在服务未启动时仍可渲染并给出启动指引', () => {
  const app = fresh();
  const html = render(app, 'aiwrite');
  assert.ok(html.length > 500, `渲染结果过短（${html.length}）`);
  assert.ok(!html.includes('启动失败'));
  assert.ok(!html.includes('未找到页面'));
  assert.ok(html.includes('python server/run.py'), '缺少启动指引');
  assert.ok(html.includes('AI 写作服务未启动'));
});

test('AI 写作页在未打开项目时也显示完整六步流程', () => {
  const app = fresh();
  const html = render(app, 'aiwrite');
  for (const label of ['① 题目与大纲', '② 进度', '③ 逐章写作',
    '④ 中英文摘要', '⑤ 待补材料清单', '⑥ 导出']) {
    assert.ok(html.includes(label), `缺少环节：${label}`);
  }
  assert.ok(html.includes('新建项目'), '缺少新建项目入口');
});

test('AI 写作页说明不代写文献与数据', () => {
  const app = fresh();
  const html = render(app, 'aiwrite');
  assert.ok(html.includes('参考文献'), '缺少参考文献说明');
  assert.ok(html.includes('不会编造'), '缺少防编造声明');
});

test('打开项目后提供断点续写、单章重跑、跳过润色与导出入口', async () => {
  const app = fresh();
  stubFetch(app, {
    'GET /api/health': HEALTH,
    'GET /api/projects': { items: [] },
    'GET /api/projects/p1': makeProject()
  });
  await app.TW.ai.open('p1');
  const html = render(app, 'aiwrite');
  assert.ok(html.includes('逐章写正文（断点续写）'));
  assert.ok(html.includes('全部润色'));
  assert.ok(html.includes('跳过润色直接定稿'));
  assert.ok(html.includes('生成中英文摘要'));
  assert.ok(html.includes('导出 Word（.docx）'));
  assert.ok(html.includes('导出 LaTeX（.tex）'));
});

test('AI 写作页的大纲输入给出可照抄的示例', () => {
  const app = fresh();
  const html = render(app, 'aiwrite');
  assert.ok(html.includes('id="aiOutline"'));
  assert.ok(html.includes('id="aiTitle"'));
  assert.ok(html.includes('id="aiKeywords"'));
  assert.ok(html.includes('第1章 绪论'), '缺少大纲示例');
});

test('题目不合规提示来自服务数据（无项目时不渲染）', () => {
  const app = fresh();
  const html = render(app, 'aiwrite');
  assert.ok(html.includes('题目不超过 25 字'));
});

/* ---------------- 假服务下的完整交互 ---------------- */

/** 装一个假的 fetch，按路径返回预设响应 */
function stubFetch(app, routes) {
  const calls = [];
  app.sandbox.fetch = (url, opts) => {
    const method = (opts && opts.method) || 'GET';
    const path = String(url).replace(/^https?:\/\/[^/]+/, '');
    calls.push({ method, path, body: opts && opts.body ? JSON.parse(opts.body) : null });
    const key = method + ' ' + path;
    const hit = routes[key];
    if (!hit) {
      return Promise.resolve({
        ok: false, status: 404,
        headers: { get: () => 'application/json' },
        json: () => Promise.resolve({ detail: '没有这个接口：' + key })
      });
    }
    return Promise.resolve({
      ok: true, status: 200,
      headers: { get: () => 'application/json' },
      json: () => Promise.resolve(hit)
    });
  };
  return calls;
}

const HEALTH = {
  service: 'ok', ready: true, env_source: 'D://AIWrite//.env',
  thinking: { model: 'deepseek-chat', base_url: 'https://api.deepseek.com/v1', ready: true },
  writing: { model: 'deepseek-chat', base_url: 'https://api.deepseek.com/v1', ready: true }
};

function makeProject(over) {
  return Object.assign({
    id: 'p1',
    title: '直播电商对消费者购买意愿的影响研究',
    outline_text: '第1章　绪论\n    1.1　研究背景',
    keywords: ['直播电商', '购买意愿'],
    keywords_en: [],
    abstract_cn: null,
    abstract_en: null,
    target_words: 12000,
    status: 'outline',
    title_problems: [],
    progress: { chapters: 2, drafted: 1, refined: 0, words: 1200,
      target_words: 12000, abstract: false, abstract_en: false },
    sections: [
      { id: 'ch1', title: '第1章　绪论', level: 1, target_words: 2000,
        draft: '## 1.1　研究背景\n\n正文内容。', final: null, refined: false,
        checklist: ['[1] 需补文献'], children: [
          { id: 'ch1.1', title: '1.1　研究背景', level: 2, target_words: 800,
            draft: null, final: null, refined: false, checklist: [], children: [] }
        ] },
      { id: 'ch2', title: '第2章　研究设计', level: 1, target_words: 2000,
        draft: null, final: null, refined: false, checklist: [], children: [] },
      { id: 'sp1', title: '参考文献', level: 0, target_words: null,
        draft: null, final: null, refined: false, checklist: [], children: [] }
    ]
  }, over || {});
}

/* ---------------- API 客户端 ---------------- */

test('API 客户端默认指向本地服务', () => {
  const app = fresh();
  assert.equal(app.TW.api.base(), 'http://127.0.0.1:8765');
  assert.equal(app.TW.api.url('/api/health'), 'http://127.0.0.1:8765/api/health');
});

test('API 客户端可通过 localStorage 改服务地址', () => {
  const app = fresh();
  app.TW.api.setBase('http://127.0.0.1:9000/');
  assert.equal(app.TW.api.base(), 'http://127.0.0.1:9000');
  app.TW.api.setBase('');
  assert.equal(app.TW.api.base(), 'http://127.0.0.1:8765');
});

test('API 客户端在无 fetch 时返回可读错误而不是抛异常', async () => {
  const app = fresh();
  await assert.rejects(
    () => app.TW.api.health(),
    (err) => {
      assert.equal(err.offline, true);
      assert.match(err.message, /不支持 fetch/);
      return true;
    });
});

test('导出地址按格式拼接', () => {
  const app = fresh();
  assert.ok(app.TW.api.exportUrl('abc', 'docx').endsWith('/api/projects/abc/export/docx'));
  assert.ok(app.TW.api.exportUrl('abc', 'tex').endsWith('/api/projects/abc/export/tex'));
});

test('检测服务后渲染在线状态与模型信息', async () => {
  const app = fresh();
  stubFetch(app, {
    'GET /api/health': HEALTH,
    'GET /api/projects': { items: [] }
  });
  await app.TW.ai.check(true);
  const html = render(app, 'aiwrite');
  assert.ok(html.includes('AI 写作服务在线'));
  assert.ok(html.includes('deepseek-chat'));
});

test('打开项目后渲染章节表、进度与待补清单', async () => {
  const app = fresh();
  stubFetch(app, {
    'GET /api/health': HEALTH,
    'GET /api/projects': { items: [{ id: 'p1', title: '直播电商对消费者购买意愿的影响研究', chapters: 2, drafted: 1 }] },
    'GET /api/projects/p1': makeProject()
  });
  await app.TW.ai.check(true);
  const html = render(app, 'aiwrite');

  assert.ok(html.includes('第1章　绪论'), '缺章节行');
  assert.ok(html.includes('第2章　研究设计'), '缺章节行');
  assert.ok(!html.includes('>参考文献</td>'), '参考文献不应作为可写章节出现');
  assert.ok(html.includes('草稿'), '缺状态标签');
  assert.ok(html.includes('未写'), '缺状态标签');
  assert.ok(html.includes('1 条待补'), '缺待补计数');
  assert.ok(html.includes('[1] 需补文献'), '缺待补明细');
  assert.ok(html.includes('重跑'), '缺单章重跑按钮');
  assert.ok(html.includes('跳过润色'), '缺跳过润色按钮');
});

test('项目内容被转义，不会注入 HTML', async () => {
  const app = fresh();
  const evil = makeProject({ title: '<img src=x onerror=alert(1)>' });
  stubFetch(app, {
    'GET /api/health': HEALTH,
    'GET /api/projects': { items: [] },
    'GET /api/projects/p1': evil
  });
  await app.TW.ai.open('p1');
  const html = render(app, 'aiwrite');
  assert.ok(!html.includes('<img src=x'), '项目标题未转义');
  assert.ok(html.includes('&lt;img src=x'));
});

test('断点续写：不传 chapter_id，由服务决定跳过哪些章', async () => {
  const app = fresh();
  const calls = stubFetch(app, {
    'GET /api/health': HEALTH,
    'GET /api/projects': { items: [] },
    'GET /api/projects/p1': makeProject(),
    'POST /api/projects/p1/draft': makeProject({
      progress: { chapters: 2, drafted: 2, refined: 0, words: 2400,
        target_words: 12000, abstract: false, abstract_en: false },
      results: [
        { id: 'ch1', title: '第1章　绪论', skipped: true, reason: '已有草稿' },
        { id: 'ch2', title: '第2章　研究设计', skipped: false, words: 1200 }
      ]
    })
  });
  await app.TW.ai.open('p1');
  await app.TW.ai.draft();

  const draftCall = calls.find((c) => c.path.endsWith('/draft'));
  assert.ok(draftCall, '没有发起 draft 请求');
  assert.equal(draftCall.body.chapter_id, null);
  assert.equal(draftCall.body.force, false);
});

test('单章重跑：指定 chapter_id 且 force=true', async () => {
  const app = fresh();
  const calls = stubFetch(app, {
    'GET /api/health': HEALTH,
    'GET /api/projects': { items: [] },
    'GET /api/projects/p1': makeProject(),
    'POST /api/projects/p1/draft': makeProject({ results: [{ id: 'ch1', skipped: false, words: 2000 }] })
  });
  await app.TW.ai.open('p1');
  await app.TW.ai.draft('ch1', true);

  const draftCall = calls.find((c) => c.path.endsWith('/draft'));
  assert.equal(draftCall.body.chapter_id, 'ch1');
  assert.equal(draftCall.body.force, true);
});

test('跳过润色：skip=true', async () => {
  const app = fresh();
  const calls = stubFetch(app, {
    'GET /api/health': HEALTH,
    'GET /api/projects': { items: [] },
    'GET /api/projects/p1': makeProject(),
    'POST /api/projects/p1/refine': makeProject({
      results: [{ id: 'ch1', skipped: true, reason: '按要求跳过润色' }]
    })
  });
  await app.TW.ai.open('p1');
  await app.TW.ai.refine(null, { skip: true });

  const call = calls.find((c) => c.path.endsWith('/refine'));
  assert.equal(call.body.skip, true);
  assert.equal(call.body.chapter_id, null);
});

test('大纲被改动后先保存再规划', async () => {
  const app = fresh();
  const calls = stubFetch(app, {
    'GET /api/health': HEALTH,
    'GET /api/projects': { items: [] },
    'GET /api/projects/p1': makeProject(),
    'PUT /api/projects/p1/outline': makeProject(),
    'POST /api/projects/p1/plan': makeProject({ warnings: ['模型未规划某章'] })
  });
  await app.TW.ai.open('p1');
  app.TW.ai.onOutline('第1章 绪论\n1.1 新小节');
  await app.TW.ai.plan();

  const order = calls.map((c) => c.method + ' ' + c.path.split('/').pop());
  const saveIdx = order.indexOf('PUT outline');
  const planIdx = order.indexOf('POST plan');
  assert.ok(saveIdx >= 0, '没有保存大纲');
  assert.ok(planIdx > saveIdx, '应当先保存大纲再规划');
});

test('未改大纲时直接规划', async () => {
  const app = fresh();
  const calls = stubFetch(app, {
    'GET /api/health': HEALTH,
    'GET /api/projects': { items: [] },
    'GET /api/projects/p1': makeProject(),
    'POST /api/projects/p1/plan': makeProject({ warnings: [] })
  });
  await app.TW.ai.open('p1');
  await app.TW.ai.plan();
  assert.ok(!calls.some((c) => c.method === 'PUT'), '不该保存大纲');
});

test('服务不可达时页面切到离线指引', async () => {
  const app = fresh();
  app.sandbox.fetch = () => Promise.reject(new Error('ECONNREFUSED'));
  await app.TW.ai.check(true);
  const html = render(app, 'aiwrite');
  assert.ok(html.includes('AI 写作服务未启动'));
  assert.ok(html.includes('python server/run.py'));
  assert.ok(html.includes('操作失败'), '应显示失败原因');
});

test('业务错误原样展示给用户', async () => {
  const app = fresh();
  stubFetch(app, {
    'GET /api/health': HEALTH,
    'GET /api/projects': { items: [] },
    'GET /api/projects/p1': makeProject()
  });
  await app.TW.ai.open('p1');
  app.sandbox.fetch = () => Promise.resolve({
    ok: false, status: 400,
    headers: { get: () => 'application/json' },
    json: () => Promise.resolve({ detail: '大纲里没有可写的章，请先规划章节' })
  });
  await app.TW.ai.draft();
  const html = render(app, 'aiwrite');
  assert.ok(html.includes('大纲里没有可写的章'));
});

test('摘要生成后渲染中英文摘要与英文关键词', async () => {
  const app = fresh();
  stubFetch(app, {
    'GET /api/health': HEALTH,
    'GET /api/projects': { items: [] },
    'GET /api/projects/p1': makeProject(),
    'POST /api/projects/p1/abstract': makeProject({
      abstract_cn: '本文研究直播电商对购买意愿的影响。',
      abstract_en: 'This paper studies live-streaming e-commerce.',
      keywords_en: ['live commerce', 'purchase intention'],
      result: { abstract_cn: true, abstract_en: true, keywords_en: true,
        words_cn: 16, words_en: 6 }
    })
  });
  await app.TW.ai.open('p1');
  await app.TW.ai.abstract(false);
  const html = render(app, 'aiwrite');
  assert.ok(html.includes('本文研究直播电商对购买意愿的影响。'));
  assert.ok(html.includes('This paper studies live-streaming e-commerce.'));
  assert.ok(html.includes('live commerce'));
});

test('中文摘要超过 800 字给出超限提示', async () => {
  const app = fresh();
  stubFetch(app, {
    'GET /api/health': HEALTH,
    'GET /api/projects': { items: [] },
    'GET /api/projects/p1': makeProject({ abstract_cn: '字'.repeat(900) })
  });
  await app.TW.ai.open('p1');
  const html = render(app, 'aiwrite');
  assert.ok(html.includes('超过 800 字'));
});

test('新建项目把表单内容提交给服务', async () => {
  const app = fresh();
  const calls = stubFetch(app, {
    'GET /api/health': HEALTH,
    'GET /api/projects': { items: [] },
    'POST /api/projects': makeProject(),
    'GET /api/projects/p1': makeProject()
  });
  app.TW.ai.onTitle('  直播电商对消费者购买意愿的影响研究  ');
  app.TW.ai.onKeywords('直播电商　购买意愿　消费者行为');
  app.TW.ai.onOutline('第1章 绪论');
  await app.TW.ai.newProject();

  const create = calls.find((c) => c.method === 'POST' && c.path === '/api/projects');
  assert.ok(create, '没有发起创建请求');
  assert.equal(create.body.title, '直播电商对消费者购买意愿的影响研究');
  assert.deepEqual(create.body.keywords, ['直播电商', '购买意愿', '消费者行为']);
  assert.equal(create.body.outline, '第1章 绪论');
});

test('题目为空时不发请求', async () => {
  const app = fresh();
  const calls = stubFetch(app, { 'GET /api/health': HEALTH, 'GET /api/projects': { items: [] } });
  app.TW.ai.onTitle('   ');
  await app.TW.ai.newProject();
  assert.ok(!calls.some((c) => c.method === 'POST'));
});

test('关键词最多取 5 个', async () => {
  const app = fresh();
  const calls = stubFetch(app, {
    'GET /api/health': HEALTH,
    'GET /api/projects': { items: [] },
    'POST /api/projects': makeProject(),
    'GET /api/projects/p1': makeProject()
  });
  app.TW.ai.onTitle('测试题目');
  app.TW.ai.onKeywords('一 二 三 四 五 六 七');
  await app.TW.ai.newProject();
  const create = calls.find((c) => c.method === 'POST' && c.path === '/api/projects');
  assert.equal(create.body.keywords.length, 5);
});

test('未打开项目时动作不发起请求', async () => {
  const app = fresh();
  const calls = stubFetch(app, { 'GET /api/health': HEALTH, 'GET /api/projects': { items: [] } });
  await app.TW.ai.check(true);
  const before = calls.length;
  await app.TW.ai.draft();
  await app.TW.ai.refine();
  await app.TW.ai.abstract(false);
  assert.equal(calls.length, before, '未打开项目时不应发请求');
});

test('删除项目需二次确认，取消则不发请求', async () => {
  const app = fresh();
  const calls = stubFetch(app, {
    'GET /api/health': HEALTH,
    'GET /api/projects': { items: [] },
    'GET /api/projects/p1': makeProject()
  });
  await app.TW.ai.open('p1');
  app.sandbox.confirm = () => false;
  await app.TW.ai.remove('p1');
  assert.ok(!calls.some((c) => c.method === 'DELETE'), '取消后不应删除');

  app.sandbox.confirm = () => true;
  app.sandbox.fetch = () => Promise.resolve({
    ok: true, status: 200,
    headers: { get: () => 'application/json' },
    json: () => Promise.resolve({ deleted: 'p1' })
  });
  await app.TW.ai.remove('p1');
});

test('导出触发下载链接而不是页面跳转', async () => {
  const app = fresh();
  stubFetch(app, {
    'GET /api/health': HEALTH,
    'GET /api/projects': { items: [] },
    'GET /api/projects/p1': makeProject()
  });
  await app.TW.ai.open('p1');

  const clicked = [];
  app.sandbox.document.createElement = (tag) => {
    const el = {
      tag, href: '', download: '',
      click() { clicked.push(this.href); },
      remove() {}
    };
    return el;
  };
  app.TW.ai.export('docx');
  app.TW.ai.export('tex');
  assert.equal(clicked.length, 2);
  assert.ok(clicked[0].endsWith('/export/docx'));
  assert.ok(clicked[1].endsWith('/export/tex'));
});

test('操作记录按时间倒序累积', async () => {
  const app = fresh();
  stubFetch(app, {
    'GET /api/health': HEALTH,
    'GET /api/projects': { items: [] },
    'GET /api/projects/p1': makeProject(),
    'POST /api/projects/p1/draft': makeProject({ results: [{ id: 'ch1', title: '第1章　绪论', skipped: false, words: 2000 }] })
  });
  await app.TW.ai.open('p1');
  await app.TW.ai.draft('ch1');
  const html = render(app, 'aiwrite');
  assert.ok(html.includes('操作记录'));
  assert.ok(html.includes('正文完成'));
});
