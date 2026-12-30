/**
 * 提示词库测试：结构完整性、护栏不变量、页面渲染与筛选交互。
 *
 * 关键不变量：库内提示词来自外部开源项目，但每条都必须带工作台护栏段，
 * 否则会绕过「不代写、不编造」的既有约定。
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { loadApp, bootOk, plain } from './harness.js';

function fresh() {
  const app = loadApp();
  assert.ok(bootOk(app), 'boot 失败：' + app.el('main').innerHTML.slice(0, 300));
  return app;
}

function render(app, id) {
  app.TW.app.go(id);
  return app.el('main').innerHTML;
}

test('提示词库自检通过且已接入启动校验', () => {
  const app = fresh();
  assert.deepEqual(plain(app.TW.data.validatePromptLib()), []);
  // 启动校验必须包含提示词库，缺失数据时会报错而不是静默跳过
  assert.deepEqual(plain(app.TW.data.validate()), []);
});

test('17 条提示词分 7 组且每组非空', () => {
  const app = fresh();
  const { promptGroups, promptItems } = app.TW.data;
  assert.equal(promptGroups.length, 7);
  assert.equal(promptItems.length, 17);
  for (const g of promptGroups) {
    assert.ok(g.items.length > 0, `${g.name} 为空`);
  }
  // 展平列表与分组内容一致
  const flat = promptGroups.reduce((n, g) => n + g.items.length, 0);
  assert.equal(flat, promptItems.length);
});

test('每条提示词都有 id、标题、输入输出说明与使用说明', () => {
  const app = fresh();
  const seen = new Set();
  for (const it of app.TW.data.promptItems) {
    assert.ok(it.id, '缺 id');
    assert.ok(it.title, `${it.id} 缺标题`);
    assert.ok(it.io, `${it.title} 缺输入输出说明`);
    assert.ok(it.note, `${it.title} 缺使用说明`);
    assert.ok(it.body.length > 400, `${it.title} 正文过短（${it.body.length}）`);
    assert.ok(!seen.has(it.id), `id 重复：${it.id}`);
    seen.add(it.id);
  }
});

test('每条提示词都带工作台护栏且位于输入段之前', () => {
  const app = fresh();
  for (const it of app.TW.data.promptItems) {
    const g = it.body.indexOf('工作台护栏');
    // 输入段标题可能是 `# Input` 或 `# Input Methodology`
    const m = it.body.match(/^#\s*Input\b/m);
    assert.ok(g !== -1, `${it.title} 缺少工作台护栏`);
    assert.ok(m, `${it.title} 缺少输入段`);
    assert.ok(g < m.index, `${it.title} 的护栏必须出现在输入段之前`);
  }
});

test('护栏内容包含防编造与学校规范要点', () => {
  const app = fresh();
  for (const it of app.TW.data.promptItems) {
    assert.match(it.body, /严禁编造参考文献/, `${it.title} 护栏缺防编造`);
    assert.match(it.body, /不得写出任何文献的作者/, `${it.title} 护栏缺文献占位约束`);
    assert.match(it.body, /不是代写者/, `${it.title} 护栏缺不代写约束`);
    assert.match(it.body, /25\s*字/, `${it.title} 护栏缺题目字数`);
    assert.match(it.body, /800\s*字/, `${it.title} 护栏缺摘要字数`);
    assert.match(it.body, /GB\/T\s*7714/, `${it.title} 护栏缺引用规范`);
    assert.match(it.body, /图2-3/, `${it.title} 护栏缺图表编号`);
  }
});

test('原文结构未被破坏：保留 # Role / # Task 与约束段', () => {
  const app = fresh();
  for (const it of app.TW.data.promptItems) {
    assert.ok(it.body.includes('# Role'), `${it.title} 缺 # Role`);
    assert.ok(it.body.includes('# Task'), `${it.title} 缺 # Task`);
    // 约束段标题不统一：多数是 # Constraints，「论文架构图」是 # Visual Constraints
    assert.match(it.body, /^# (\w+ )?Constraints\b/m, `${it.title} 缺约束段`);
  }
});

test('每条提示词的适用环节都是真实存在的环节', () => {
  const app = fresh();
  const ids = app.TW.data.stages.map((s) => s.id);
  for (const it of app.TW.data.promptItems) {
    assert.ok(it.stages.length > 0, `${it.title} 未标注适用环节`);
    for (const s of it.stages) {
      assert.ok(ids.includes(s), `${it.title} 引用了不存在的环节：${s}`);
    }
  }
});

test('提示词库已注册进导航与路由', () => {
  const app = fresh();
  const ids = app.TW.app.pages.map((p) => p.id);
  assert.ok(ids.includes('promptlib'), '导航缺少 promptlib');
  assert.ok(app.TW.pages.promptlib, '缺少 promptlib 渲染器');
});

test('提示词库页渲染全部条目与分组', () => {
  const app = fresh();
  const html = render(app, 'promptlib');
  assert.ok(html.includes('提示词库'));
  assert.ok(html.includes('17 条'));
  for (const g of app.TW.data.promptGroups) {
    assert.ok(html.includes(g.name), `缺少分组：${g.name}`);
  }
  for (const it of app.TW.data.promptItems) {
    assert.ok(html.includes(it.title), `缺少提示词：${it.title}`);
  }
  assert.ok(html.includes('awesome-ai-research-writing'), '缺少来源标注');
  assert.ok(html.includes('已内置工作台护栏'), '缺少护栏说明');
});

test('每条提示词都渲染出可复制的 pre 块', () => {
  const app = fresh();
  const html = render(app, 'promptlib');
  for (const it of app.TW.data.promptItems) {
    // 测试桩的 getElementById 只认外壳 id，因此断言渲染出的 HTML 字符串
    assert.ok(html.includes('id="pl-' + it.id + '"'), `${it.title} 缺少复制目标 pl-${it.id}`);
    assert.ok(html.includes("TW.dom.copyEl('pl-" + it.id + "')"),
      `${it.title} 缺少复制按钮`);
  }
});

test('提示词正文被转义，不会注入 HTML', () => {
  const app = fresh();
  // 构造一条含 HTML 的条目，确认渲染时转义
  app.TW.data.promptGroups[0].items[0].title = '<img src=x onerror=alert(1)>';
  const html = render(app, 'promptlib');
  assert.ok(!html.includes('<img src=x'), '标题未转义');
  assert.ok(html.includes('&lt;img src=x'));
});

test('环节对照表列出每个环节的推荐提示词', () => {
  const app = fresh();
  const html = render(app, 'promptlib');
  assert.ok(html.includes('怎么配合各环节用'));
  for (const st of app.TW.data.stages) {
    assert.ok(html.includes(st.name), `对照表缺少环节：${st.name}`);
  }
});

test('筛选函数已挂载且在无 DOM 时不抛错', () => {
  // 真实筛选行为由浏览器冒烟测试验证；这里只确认函数存在且有保护
  const app = fresh();
  render(app, 'promptlib');
  for (const fn of ['filterPrompts', 'filterPromptGroup', 'jumpPrompt']) {
    assert.equal(typeof app.TW.pages[fn], 'function', `缺少 ${fn}`);
  }
  assert.doesNotThrow(() => app.TW.pages.filterPrompts('润色'));
  assert.doesNotThrow(() => app.TW.pages.filterPromptGroup('figure'));
  assert.doesNotThrow(() => app.TW.pages.jumpPrompt('pl08'));
});

test('页面渲染出筛选控件与分组标签', () => {
  const app = fresh();
  const html = render(app, 'promptlib');
  assert.ok(html.includes('id="plSearch"'), '缺少搜索框');
  assert.ok(html.includes('TW.pages.filterPrompts'), '搜索框未绑定筛选');
  assert.ok(html.includes('TW.pages.filterPromptGroup'), '缺少分组筛选');
  assert.ok(html.includes('data-g="figure"'), '缺少图表分组标签');
  // 每条都带 data-group，筛选才能按组生效
  for (const g of app.TW.data.promptGroups) {
    assert.ok(html.includes('data-group="' + g.id + '"'), `分组 ${g.name} 缺 data-group`);
  }
});

test('护栏缺失时自检会报错', () => {
  const app = fresh();
  const it = app.TW.data.promptItems[0];
  const backup = it.body;
  it.body = it.body.replace('工作台护栏', '已删除的标记');
  const problems = plain(app.TW.data.validatePromptLib());
  assert.ok(problems.some((p) => p.includes('缺少工作台护栏')), '护栏缺失未被发现');
  it.body = backup;
});

test('正文结构异常时自检会报错', () => {
  const app = fresh();
  const it = app.TW.data.promptItems[0];
  const backup = it.body;
  it.body = it.body.replace('# Role', '# 角色');
  const problems = plain(app.TW.data.validatePromptLib());
  assert.ok(problems.some((p) => p.includes('结构异常')), '结构异常未被发现');
  it.body = backup;
});

test('id 重复时自检会报错', () => {
  const app = fresh();
  const items = app.TW.data.promptItems;
  const backup = items[1].id;
  items[1].id = items[0].id;
  const problems = plain(app.TW.data.validatePromptLib());
  assert.ok(problems.some((p) => p.includes('id 重复')), 'id 重复未被发现');
  items[1].id = backup;
});
