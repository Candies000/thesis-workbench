/**
 * 数据层测试：结构完整性、规则出处、文件清单一致性。
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { existsSync } from 'node:fs';
import { join } from 'node:path';
import { loadApp, bootOk, plain, ROOT_DIR } from './harness.js';

const app = loadApp();
const TW = app.TW;

const STAGE_IDS = ['proposal', 'review', 'translate', 'midterm', 'polish', 'final'];

test('启动成功且数据自检通过', () => {
  assert.ok(bootOk(app), 'boot 失败：' + app.el('main').innerHTML.slice(0, 300));
  assert.deepEqual(plain(TW.data.validate()), []);
});

test('六个环节齐全且顺序正确', () => {
  assert.deepEqual(plain(TW.data.stages.map((s) => s.id)), STAGE_IDS);
});

test('每个环节字段完整', () => {
  for (const s of TW.data.stages) {
    for (const k of ['id', 'ico', 'name', 'tpl', 'tplName', 'tplDesc', 'lead']) {
      assert.ok(s[k], `${s.id} 缺少 ${k}`);
    }
    assert.ok(s.groups.length > 0, `${s.id} 无任务清单`);
    assert.ok(s.srcs.length >= 2, `${s.id} 依据不足 2 条`);
    assert.ok(s.metrics.length > 0, `${s.id} 无指标`);
    assert.ok(s.prompts.length > 0, `${s.id} 无提示词`);
  }
});

test('每条依据都标注了出处', () => {
  for (const s of TW.data.stages) {
    s.srcs.forEach((x, i) => {
      assert.ok(x[0] && x[0].length > 10, `${s.id} 第 ${i + 1} 条依据正文过短`);
      assert.ok(x[1] && x[1].length > 5, `${s.id} 第 ${i + 1} 条依据缺少出处`);
    });
  }
});

test('依据级别取值合法', () => {
  const allowed = [undefined, 'warn', 'bad'];
  for (const s of TW.data.stages) {
    for (const x of s.srcs) assert.ok(allowed.includes(x[2]), `${s.id} 级别非法：${x[2]}`);
  }
});

test('指标结构为 [key, 名称, 目标值, 单位, 说明]', () => {
  const seen = new Set();
  for (const s of TW.data.stages) {
    for (const m of s.metrics) {
      assert.equal(typeof m[0], 'string', `${s.id} 指标 key 应为字符串`);
      assert.ok(m[0], `${s.id} 指标 key 为空`);
      assert.equal(typeof m[1], 'string');
      assert.equal(typeof m[2], 'number', `${s.id}.${m[0]} 目标值应为数字`);
      assert.ok(m[3], `${s.id}.${m[0]} 缺少单位`);
      assert.ok(m[4], `${s.id}.${m[0]} 缺少说明`);
      const id = s.id + '_' + m[0];
      assert.ok(!seen.has(id), `指标 id 重复：${id}`);
      seen.add(id);
    }
  }
});

test('提示词结构为 [标题, 正文] 且带防代写护栏', () => {
  for (const s of TW.data.stages) {
    for (const p of s.prompts) {
      assert.ok(p[0], `${s.id} 提示词缺标题`);
      assert.ok(p[1] && p[1].length > 40, `${s.id} 提示词正文过短`);
      // 关键不变量：每条提示词都必须带「要求：」约束，防止 AI 直接代写或编造
      assert.match(p[1], /要求[：:]/, `${s.id} 的提示词「${p[0]}」缺少「要求：」约束`);
    }
  }
});

test('需要用户填内容的提示词必须留占位符', () => {
  for (const s of TW.data.stages) {
    for (const p of s.prompts) {
      // 只对明确要求「粘贴 / 填写 / 我的…」的提示词要求占位符；
      // 自包含的咨询型提示词（如边界自查）不需要
      const needsInput = /粘贴|填写|我的/.test(p[1]);
      if (needsInput) {
        assert.match(p[1], /\{[^}]+\}/, `${s.id} 的提示词「${p[0]}」需要用户填内容但没有占位符`);
      }
    }
  }
});

test('任务清单条目 id 唯一', () => {
  const ids = TW.progress.allItemIds();
  assert.equal(new Set(ids).size, ids.length, '存在重复条目 id');
  assert.equal(ids.length, TW.progress.total().tot);
});

test('清单条目均为 [标题, 说明] 二元组', () => {
  for (const s of TW.data.stages) {
    s.groups.forEach((g, gi) => {
      assert.ok(g.t, `${s.id} 第 ${gi + 1} 组缺标题`);
      g.items.forEach((it, ii) => {
        assert.ok(Array.isArray(it) && it.length === 2, `${s.id}-${gi}-${ii} 结构错误`);
        assert.ok(it[0], `${s.id}-${gi}-${ii} 标题为空`);
        assert.equal(typeof it[1], 'string', `${s.id}-${gi}-${ii} 说明应为字符串`);
      });
    });
  }
});

test('环节模板文件真实存在', () => {
  for (const s of TW.data.stages) {
    const p = join(ROOT_DIR, 'assets', 'templates', s.tpl);
    assert.ok(existsSync(p), `缺少模板文件：${s.tpl}`);
  }
});

test('模板清单与磁盘文件一一对应', () => {
  const declared = TW.data.templates.map((t) => t[0]).sort();
  for (const f of declared) {
    assert.ok(existsSync(join(ROOT_DIR, 'assets', 'templates', f)), `缺少模板：${f}`);
  }
  // 环节页引用的模板必须在总清单里
  for (const s of TW.data.stages) {
    assert.ok(declared.includes(s.tpl), `环节 ${s.id} 的模板未登记到总清单：${s.tpl}`);
  }
});

test('官方资料原件存在', () => {
  // 资料目录在工作区层级，按平台配置的相对路径从 src 解析
  const docsDir = join(ROOT_DIR, 'src', TW.config.docsBase);
  for (const d of TW.data.documents) {
    assert.ok(existsSync(join(docsDir, d[0])), `缺少资料原件：${d[0]}`);
  }
});

test('规则库覆盖十三组且每条有出处', () => {
  assert.equal(TW.data.ruleGroups.length, 13);
  for (const g of TW.data.ruleGroups) {
    assert.ok(g[0], '规则组缺标题');
    assert.ok(g[1].length > 0, `${g[0]} 无条款`);
    for (const x of g[1]) {
      assert.ok(x[0] && x[1], `${g[0]} 条款缺正文或出处`);
    }
  }
});

test('时间轴节点结构完整', () => {
  assert.ok(TW.data.timeline.length >= 10);
  for (const x of TW.data.timeline) {
    assert.ok(['', 'past', 'now'].includes(x[0]), `非法状态：${x[0]}`);
    assert.ok(x[1] && x[2] && x[3], '时间轴节点缺字段');
  }
});

test('硬指标速查表与目标配置一致', () => {
  const g = TW.config.goal;
  const map = Object.fromEntries(TW.data.quickRef.map((r) => [r[0], r[1]]));
  assert.match(map['题目'], new RegExp(String(g.titleMaxLen)));
  assert.match(map['全文篇幅'], /1\.2\s*万字/);
  assert.match(map['中文摘要'], new RegExp(String(g.abstractWords)));
  assert.match(map['查重'], new RegExp(String(g.similarityPass)));
});

test('资源相对路径配置正确', () => {
  assert.equal(TW.config.assetBase, '../assets/templates/');
  assert.equal(TW.config.docsBase, '../../华航毕业论文资料/');
  // src 与 dist 同层级，两个入口都能解析到同一路径
  assert.ok(existsSync(join(ROOT_DIR, 'src', TW.config.assetBase, '02_开题报告模板.docx')));
  assert.ok(existsSync(join(ROOT_DIR, 'src', TW.config.docsBase, '02_本科生毕业设计报告（论文）撰写规范_2022修订.pdf')));
});

test('默认走相对路径（file:// 场景不受影响）', () => {
  assert.equal(TW.config.servedByApi, false);
  assert.equal(TW.config.baseFor('pdf', TW.config.docsBase), TW.config.docsBase);
  assert.equal(TW.config.baseFor('docx', TW.config.assetBase), TW.config.assetBase);
});

test('经服务打开时资料改走 /materials 路由', () => {
  // 相对路径 `../../华航毕业论文资料/` 在 http 下会被收敛到站点根目录而 404
  TW.config.servedByApi = true;
  try {
    assert.equal(TW.config.baseFor('pdf', TW.config.docsBase), '/materials/');
    assert.equal(TW.config.baseFor('docx', TW.config.assetBase), '/assets/templates/');

    const html = TW.pages.files();
    assert.ok(html.includes('/materials/' + encodeURIComponent(TW.data.documents[0][0])),
      '资料链接未指向 /materials');
    assert.ok(!html.includes(TW.config.docsBase), '仍残留失效的相对路径');
  } finally {
    TW.config.servedByApi = false;
  }
});
