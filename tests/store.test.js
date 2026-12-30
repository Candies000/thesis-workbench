/**
 * 状态与持久化测试：读写、迁移、导入导出、进度计算。
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { loadApp, plain } from './harness.js';

test('初始状态为空', () => {
  const { TW } = loadApp();
  assert.deepEqual(plain(TW.store.snapshot()).ck, {});
  assert.deepEqual(plain(TW.store.snapshot()).metrics, {});
  assert.equal(TW.progress.total().done, 0);
});

test('勾选、指标、备忘、信息各自读写', () => {
  const app = loadApp();
  const { TW, storage } = app;

  TW.store.setCk('proposal-0-1', true);
  TW.store.setMetric('proposal_title_len', '22');
  TW.store.setNote('proposal', '导师说题目要再收窄');
  TW.store.setInfo('title', '生成式AI对电商直播转化率的影响研究');

  assert.ok(TW.store.isCk('proposal-0-1'));
  assert.equal(TW.store.metric('proposal_title_len'), '22');
  assert.equal(TW.store.note('proposal'), '导师说题目要再收窄');
  assert.equal(TW.store.info('title'), '生成式AI对电商直播转化率的影响研究');

  // 已落盘
  const raw = JSON.parse(storage.get(TW.store.KEY));
  assert.ok(raw.ck['proposal-0-1']);
  assert.equal(raw.metrics.proposal_title_len, '22');
});

test('取消勾选写回 false', () => {
  const { TW } = loadApp();
  TW.store.setCk('review-0-0', true);
  assert.ok(TW.store.isCk('review-0-0'));
  TW.store.setCk('review-0-0', false);
  assert.ok(!TW.store.isCk('review-0-0'));
});

test('进度按环节与全局正确统计', () => {
  const { TW } = loadApp();
  const p0 = TW.progress.stage('proposal');
  assert.equal(p0.done, 0);
  assert.equal(p0.pct, 0);

  TW.store.setCk('proposal-0-0', true);
  TW.store.setCk('proposal-0-1', true);
  const p1 = TW.progress.stage('proposal');
  assert.equal(p1.done, 2);
  assert.equal(p1.tot, p0.tot);
  assert.equal(p1.pct, Math.round(2 / p0.tot * 100));

  const t = TW.progress.total();
  assert.equal(t.done, 2);
  assert.equal(t.tot, TW.progress.allItemIds().length);
});

test('未知环节的进度为零而非报错', () => {
  const { TW } = loadApp();
  assert.deepEqual(plain(TW.progress.stage('nosuch')), { tot: 0, done: 0, pct: 0 });
  assert.equal(TW.progress.findStage('nosuch'), null);
});

test('条目 id 生成规则稳定', () => {
  const { TW } = loadApp();
  assert.equal(TW.progress.itemId('proposal', 2, 5), 'proposal-2-5');
  assert.ok(TW.progress.allItemIds().includes('proposal-2-5'));
});

test('全部勾选后总进度为 100%', () => {
  const { TW } = loadApp();
  TW.progress.allItemIds().forEach((id) => TW.store.setCk(id, true));
  const t = TW.progress.total();
  assert.equal(t.pct, 100);
  assert.equal(t.done, t.tot);
});

/* ---------------- 迁移 ---------------- */

test('从单文件版本 v1 迁移数据', () => {
  const legacy = {
    info: { title: '旧题目' },
    ck: { 'proposal-0-0': true },
    metrics: { proposal_title_len: '20' },
    notes: { proposal: '旧备忘' }
  };
  const app = loadApp({ seed: { nciae_thesis_v1: JSON.stringify(legacy) } });
  const { TW, storage } = app;

  assert.equal(TW.store.info('title'), '旧题目');
  assert.ok(TW.store.isCk('proposal-0-0'));
  assert.equal(TW.store.metric('proposal_title_len'), '20');
  assert.equal(TW.store.note('proposal'), '旧备忘');

  // 迁移后写入 v2 并删除旧键
  assert.ok(storage.has(TW.store.KEY), '未写入 v2');
  assert.ok(!storage.has('nciae_thesis_v1'), '未清理旧键');

  const raw = JSON.parse(storage.get(TW.store.KEY));
  assert.equal(raw.meta.migratedFrom, 'nciae_thesis_v1');
});

test('迁移后进度照常计算', () => {
  const app = loadApp({
    seed: { nciae_thesis_v1: JSON.stringify({ ck: { 'proposal-0-0': true, 'final-2-1': true } }) }
  });
  assert.equal(app.TW.progress.total().done, 2);
});

test('损坏的存储内容不会导致启动失败', () => {
  const app = loadApp({ seed: { nciae_thesis_v2: '{不是合法 JSON' } });
  assert.deepEqual(plain(app.TW.store.snapshot().ck), {});
  assert.equal(app.TW.progress.total().done, 0);
});

test('v2 数据优先于 v1', () => {
  const app = loadApp({
    seed: {
      nciae_thesis_v2: JSON.stringify({ info: { title: '新' } }),
      nciae_thesis_v1: JSON.stringify({ info: { title: '旧' } })
    }
  });
  assert.equal(app.TW.store.info('title'), '新');
});

/* ---------------- 导入导出 ---------------- */

test('导入合法 JSON 成功', () => {
  const { TW } = loadApp();
  const ok = TW.io.applyImport(JSON.stringify({
    info: { title: '导入的题目' },
    ck: { 'final-0-0': true },
    metrics: {},
    notes: { final: '导入的备忘' }
  }));
  assert.ok(ok);
  assert.equal(TW.store.info('title'), '导入的题目');
  assert.ok(TW.store.isCk('final-0-0'));
  assert.equal(TW.store.note('final'), '导入的备忘');
});

test('导入非法内容返回 false 且不破坏现有状态', () => {
  const { TW } = loadApp();
  TW.store.setCk('proposal-0-0', true);
  assert.equal(TW.io.applyImport('{不是 JSON'), false);
  assert.equal(TW.io.applyImport('null'), false);
  assert.equal(TW.io.applyImport('"字符串"'), false);
  assert.ok(TW.store.isCk('proposal-0-0'), '现有状态被破坏');
});

test('导入缺失字段的 JSON 按空值补齐', () => {
  const { TW } = loadApp();
  assert.ok(TW.io.applyImport('{"ck":{"review-0-0":true}}'));
  assert.ok(TW.store.isCk('review-0-0'));
  assert.deepEqual(plain(TW.store.snapshot()).metrics, {});
});

test('导出快照可完整还原', () => {
  const { TW } = loadApp();
  TW.store.setCk('midterm-1-1', true);
  TW.store.setMetric('midterm_mt_words', '7000');
  TW.store.setNote('midterm', '进度正常');
  TW.store.setInfo('teacher', '王老师');

  const snap = TW.store.snapshot();
  TW.store.reset();
  assert.equal(TW.progress.total().done, 0);

  TW.store.replace(snap);
  assert.ok(TW.store.isCk('midterm-1-1'));
  assert.equal(TW.store.metric('midterm_mt_words'), '7000');
  assert.equal(TW.store.note('midterm'), '进度正常');
  assert.equal(TW.store.info('teacher'), '王老师');
});

test('快照是深拷贝，修改不影响内部状态', () => {
  const { TW } = loadApp();
  TW.store.setCk('proposal-0-0', true);
  const snap = TW.store.snapshot();
  snap.ck['proposal-0-0'] = false;
  assert.ok(TW.store.isCk('proposal-0-0'), '内部状态被快照修改影响');
});

test('清空后状态归零', () => {
  const { TW } = loadApp();
  TW.store.setCk('proposal-0-0', true);
  TW.store.setInfo('title', '某题目');
  TW.store.reset();
  assert.equal(TW.progress.total().done, 0);
  assert.equal(TW.store.info('title'), '');
  assert.deepEqual(plain(TW.store.snapshot()).ck, {});
});
