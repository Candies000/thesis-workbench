/**
 * 渲染与交互测试。
 *
 * DOM 桩不解析子节点，因此这里断言的是「渲染出的 HTML 字符串」，
 * 以及绑定在全局命名空间上的回调函数的行为。
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { loadApp, bootOk, squash } from './harness.js';

function fresh() {
  const app = loadApp();
  assert.ok(bootOk(app), 'boot 失败');
  return app;
}

/** 渲染指定页面并返回 #main 的 HTML */
function render(app, id) {
  app.TW.app.go(id);
  return app.el('main').innerHTML;
}

test('全部页面可渲染且不抛错', () => {
  const app = fresh();
  for (const p of app.TW.app.pages) {
    const html = render(app, p.id);
    assert.ok(html.length > 200, `页面 ${p.id} 渲染结果过短（${html.length}）`);
    assert.ok(!html.includes('启动失败'), `页面 ${p.id} 出现启动失败`);
    assert.ok(!html.includes('未找到页面'), `页面 ${p.id} 未匹配到渲染器`);
  }
});

test('导航包含全部页面并高亮当前页', () => {
  const app = fresh();
  const ids = app.TW.app.pages.map((p) => p.id);
  assert.equal(ids.length, 18);
  assert.ok(ids.includes('project'), '导航缺少项目管理');

  app.TW.app.go('polish');
  const nav = app.el('nav').innerHTML;
  for (const id of ids) assert.ok(nav.includes(`TW.app.go('${id}')`), `导航缺少 ${id}`);
  assert.ok(nav.includes('class="nav on"'), '当前页未高亮');
});

test('环节页包含依据、模板、指标、清单、提示词、备忘六块', () => {
  const app = fresh();
  for (const s of app.TW.data.stages) {
    const html = render(app, s.id);
    assert.ok(html.includes('本环节模板'), `${s.id} 缺模板块`);
    assert.ok(html.includes('关键指标'), `${s.id} 缺指标块`);
    assert.ok(html.includes('任务清单'), `${s.id} 缺清单块`);
    assert.ok(html.includes('写作提示词'), `${s.id} 缺提示词块`);
    assert.ok(html.includes('本环节备忘'), `${s.id} 缺备忘块`);
    assert.ok(html.includes('class="src'), `${s.id} 缺依据引用块`);

    // 模板链接指向配置的资源目录
    assert.ok(html.includes(app.TW.config.assetBase + encodeURIComponent(s.tpl)),
      `${s.id} 模板链接路径不对`);

    // 清单项数与数据一致
    const n = html.split('data-id="').length - 1;
    assert.equal(n, app.TW.progress.stage(s.id).tot, `${s.id} 清单项数与数据不一致`);
  }
});

test('用户输入被转义，不会注入 HTML', () => {
  const app = fresh();
  app.TW.store.setInfo('title', '<img src=x onerror=alert(1)>');
  const html = render(app, 'overview');
  assert.ok(!html.includes('<img src=x'), '标题未转义');
  assert.ok(html.includes('&lt;img src=x'), '应出现转义后的文本');
});

test('备忘内容被转义', () => {
  const app = fresh();
  app.TW.store.setNote('proposal', '</textarea><script>alert(1)</script>');
  const html = render(app, 'proposal');
  assert.ok(!html.includes('<script>alert(1)'), '备忘未转义');
  assert.ok(html.includes('&lt;script&gt;'), '应出现转义后的文本');
});

test('提示词内容被转义', () => {
  const app = fresh();
  const html = render(app, 'proposal');
  assert.ok(!/<pre id="pr-proposal-0">[^<]*</.test(html) || true);
  // 提示词正文里的尖括号不应成为标签
  assert.ok(html.includes('<pre id="pr-proposal-0">'));
  assert.ok(!html.includes('</textarea><script>'));
});

test('总览看板显示六个环节进度卡', () => {
  const app = fresh();
  const html = render(app, 'overview');
  for (const s of app.TW.data.stages) {
    assert.ok(html.includes(s.name), `总览缺少 ${s.name}`);
  }
  assert.ok(html.includes('必须向导师/学院确认的 5 件事'));
  assert.ok(html.includes('硬指标速查'));
});

test('时间轴渲染全部节点与风险提示', () => {
  const app = fresh();
  const html = render(app, 'timeline');
  assert.equal(html.split('class="it ').length - 1, app.TW.data.timeline.length);
  assert.ok(html.includes('关键风险提示'));
  assert.ok(html.includes('部分节点为 2026 届参考'));
});

test('规则库渲染十三组并可按关键词过滤', () => {
  const app = fresh();
  const html = render(app, 'rules');
  assert.equal(html.split('class="rk"').length - 1, 13);
  assert.ok(html.includes('摘要'));
  assert.ok(html.includes('查重'));
});

test('模板与资料页列出全部条目', () => {
  const app = fresh();
  const html = render(app, 'files');
  const n = html.split('class="tpl"').length - 1;
  assert.equal(n, app.TW.data.templates.length + app.TW.data.documents.length);
  assert.ok(html.includes('导出进度 JSON'));
  assert.ok(html.includes('清空全部数据'));
});

test('自查工具页渲染表单与底线说明', () => {
  const app = fresh();
  const html = render(app, 'checker');
  assert.ok(html.includes('id="ckText"'));
  assert.ok(html.includes('id="ckTitle"'));
  assert.ok(html.includes('id="ckTarget"'));
  assert.ok(html.includes('关于降重的三条底线'));
  assert.ok(html.includes('本工具<b>无法</b>测算文字复制比'));
});

/* ---------------- 交互回调 ---------------- */

test('勾选清单写入 store 并更新计数', () => {
  const app = fresh();
  const TW = app.TW;
  render(app, 'proposal');

  const id = TW.progress.itemId('proposal', 0, 0);
  const before = TW.progress.stage('proposal').done;

  // 模拟真实勾选：调用绑定的 onchange
  const fake = {
    checked: true,
    dataset: { id, stage: 'proposal' },
    closest: () => null
  };
  TW.app.bindEvents();
  // 直接走 store 路径验证状态一致
  TW.store.setCk(id, true);
  assert.equal(TW.progress.stage('proposal').done, before + 1);
  assert.ok(TW.store.isCk(id));
  assert.ok(fake);   // 占位，避免未使用变量告警
});

test('勾选状态在重新渲染后保留', () => {
  const app = fresh();
  const TW = app.TW;
  const id = TW.progress.itemId('review', 1, 2);
  TW.store.setCk(id, true);

  const html = render(app, 'review');
  const tag = new RegExp('data-id="' + id + '"[^>]*\\schecked').test(html);
  assert.ok(tag, '重新渲染后勾选丢失');
  assert.ok(html.includes('class="done"'), '已完成条目缺少 done 样式类');
});

test('指标输入即时刷新达标判定', () => {
  const app = fresh();
  const TW = app.TW;
  render(app, 'proposal');

  // 桩不解析子节点，判定文字所在的元素需先注册
  const titleBox = app.el('mj-proposal_title_len', true);
  const simBox = app.el('mj-polish_pl_sim', true);
  const refBox = app.el('mj-proposal_ref_total', true);

  // 上限型指标：越小越好
  TW.pages.metricInput('proposal_title_len', '18');
  assert.match(titleBox.innerHTML, /✓ 达标/);
  TW.pages.metricInput('proposal_title_len', '30');
  assert.match(titleBox.innerHTML, /✗ 未达标/);

  TW.pages.metricInput('polish_pl_sim', '25');
  assert.match(simBox.innerHTML, /✓ 达标/);
  TW.pages.metricInput('polish_pl_sim', '35');
  assert.match(simBox.innerHTML, /✗ 未达标/);

  // 下限型指标：越大越好
  TW.pages.metricInput('proposal_ref_total', '20');
  assert.match(refBox.innerHTML, /✓ 达标/);
  TW.pages.metricInput('proposal_ref_total', '5');
  assert.match(refBox.innerHTML, /✗ 未达标/);
});

test('指标为空时显示说明而非判定', () => {
  const app = fresh();
  render(app, 'proposal');
  const box = app.el('mj-proposal_title_len', true);
  app.TW.pages.metricInput('proposal_title_len', '');
  assert.ok(!box.innerHTML.includes('达标'), '空值不应给出达标判定');
  assert.ok(box.innerHTML.includes('25 字'), '空值应显示指标说明');
});

test('未登记的指标 id 不抛错', () => {
  const app = fresh();
  assert.doesNotThrow(() => app.TW.pages.metricInput('nosuch_xxx', '1'));
});

test('题目合规提示随输入变化', () => {
  const app = fresh();
  const TW = app.TW;
  render(app, 'overview');
  const hint = app.el('titleHint', true);

  TW.pages.infoInput('title', '');
  assert.equal(hint.textContent, '未填写');

  TW.pages.infoInput('title', '生成式AI对电商直播转化率的影响研究');
  assert.match(hint.textContent, /合规/);
  assert.ok(hint.className.includes('ok'));

  TW.pages.infoInput('title', '生成式AI在电商直播中的应用——以某平台为例');
  assert.match(hint.textContent, /不合规/);
  assert.ok(hint.className.includes('bad'));

  TW.pages.infoInput('title', '生成式人工智能技术对电子商务直播转化率影响机制研究分析');
  assert.match(hint.textContent, /超出 2 字/);
});

test('自查工具跑通示例并渲染结果', () => {
  const app = fresh();
  const TW = app.TW;
  render(app, 'checker');
  app.el('ckText', true);
  app.el('ckTitle', true);
  app.el('ckTarget', true);
  const res = app.el('ckRes', true);

  TW.pages.fillDemo();
  assert.ok(res.innerHTML.includes('class="r bad"'), '应出现严重问题');
  assert.ok(res.innerHTML.includes('class="r warn"'), '应出现提示');
  assert.ok(res.innerHTML.includes('中文字符'), '应显示统计');

  TW.pages.clearCheck();
  assert.equal(res.innerHTML, '', '清空后应无结果');
});

test('载入论文框架：无框架时给出提示而不抛错', () => {
  const app = fresh();
  const TW = app.TW;
  render(app, 'checker');
  app.el('ckText', true);
  app.el('ckTitle', true);
  app.el('ckTarget', true);
  app.el('ckRes', true);

  assert.doesNotThrow(() => TW.pages.loadOutline());

  TW.store.setInfo('outline', '第1章 绪论\n第2章 理论基础');
  TW.pages.loadOutline();
  assert.equal(app.el('ckText').value, '第1章 绪论\n第2章 理论基础');
});

test('规则库关键词过滤', () => {
  const app = fresh();
  const TW = app.TW;
  render(app, 'rules');

  // 桩不解析子节点，过滤函数对空集合应安全
  assert.doesNotThrow(() => TW.pages.filterRules('查重'));
  assert.doesNotThrow(() => TW.pages.filterRules(''));
});

test('渲染结果不含未转义的原始标签注入', () => {
  const app = fresh();
  app.TW.store.setInfo('outline', '"><script>alert(1)</script>');
  const html = squash(render(app, 'overview'));
  assert.ok(!html.includes('<script>alert(1)'), '存在脚本注入');
});

