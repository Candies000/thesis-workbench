/**
 * 自查引擎测试：每条规则的正向（应命中）与反向（不应误报）用例。
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { loadApp } from './harness.js';

const { TW } = loadApp();

/** 跑一次检查，返回命中的规则标题数组 */
function hit(text, opts = {}) {
  return TW.checker.run({ text, type: 'body', ...opts }).hits.map((h) => h.t);
}

function has(text, title, opts) {
  return hit(text, opts).includes(title);
}

/* ---------------- 题目 ---------------- */

test('题目：超 25 字被拦截', () => {
  const title = '生成式人工智能技术对电子商务直播转化率影响机制研究';   // 25 字，边界
  assert.equal(Array.from(title).length, 25);
  const r = TW.checker.run({ title, text: '' });
  assert.ok(!r.hits.some((h) => h.t === '题目不合规'), '恰好 25 字不应被拦截');

  const r2 = TW.checker.run({ title: title + '分析', text: '' });       // 27 字
  const h = r2.hits.find((x) => x.t === '题目不合规');
  assert.ok(h && h.msg.includes('超出 2 字'), '应提示超出 2 字，实际：' + (h && h.msg));
});

test('题目：含副标题破折号被拦截', () => {
  const r = TW.checker.run({ title: '生成式AI在电商直播中的应用——以某平台为例', text: '' });
  const h = r.hits.find((x) => x.t === '题目不合规');
  assert.ok(h && h.msg.includes('标点'));
});

test('题目：合规题目不误报', () => {
  const r = TW.checker.run({ title: '生成式AI对电商直播转化率的影响研究', text: '' });
  assert.ok(!r.hits.some((h) => h.t === '题目不合规'));
});

test('题目：空题目不报', () => {
  const r = TW.checker.run({ title: '   ', text: '' });
  assert.ok(!r.hits.some((h) => h.t === '题目不合规'));
});

/* ---------------- 标点 ---------------- */

test('标点：顺序词后顿号', () => {
  assert.ok(has('首先、我们；其次、他们', '顺序词后误用顿号'));
  assert.ok(!has('首先，我们；其次，他们', '顺序词后误用顿号'));
});

test('标点：英文字母后顿号', () => {
  assert.ok(has('变量 A、B 与 C', '英文字母后误用顿号'));
  assert.ok(!has('变量 A，B 与 C', '英文字母后误用顿号'));
});

test('标点：连续减号当破折号', () => {
  assert.ok(has('这是一个-----破折号', '破折号误用连续减号'));
  assert.ok(!has('这是一个——破折号', '破折号误用连续减号'));
});

test('标点：数字区间用连字符', () => {
  assert.ok(has('取值范围为0-30', '数字区间误用连字符或一字线'));
  assert.ok(!has('取值范围为0～30', '数字区间误用连字符或一字线'));
});

test('标点：图表公式编号不被误判为区间', () => {
  for (const s of ['如图2-3所示', '如表3-1所示', '见式（2-3）', '附录2-3 术语表']) {
    assert.ok(!has(s, '数字区间误用连字符或一字线'), `误报：${s}`);
  }
});

test('标点：参考文献页码区间不判（GB/T 7714 用半字线）', () => {
  const r = TW.checker.run({ text: '机械工程学报, 2017, 53(7): 69-75.', type: 'refs' });
  assert.ok(!r.hits.some((h) => h.t === '数字区间误用连字符或一字线'));
});

test('标点：乘号误用星号或字母 x', () => {
  assert.ok(has('计算式为 3*4 与 5x6', '乘号误用星号或字母 x'));
  assert.ok(!has('计算式为 3×4', '乘号误用星号或字母 x'));
});

test('标点：全角数字', () => {
  assert.ok(has('样本量 １２３ 条', '全角数字'));
  assert.ok(!has('样本量 123 条', '全角数字'));
});

/* ---------------- 引用 ---------------- */

test('引用：标注位于标题行', () => {
  assert.ok(has('第1章 绪论[1]\n正文内容', '引用标注位于标题行'));
  assert.ok(has('1.1 研究背景[2]\n正文内容', '引用标注位于标题行'));
  assert.ok(!has('正文引用了结论[1]。\n第1章 绪论', '引用标注位于标题行'));
});

test('引用：合法多篇引用不误报', () => {
  assert.ok(!has('相关研究指出[2,3]，结论一致[11-13]。', '引用标注格式可疑'));
});

test('引用：全角括号与中文逗号被拦截', () => {
  assert.ok(has('研究指出［1］', '引用标注格式可疑'));
  assert.ok(has('研究指出[1，2]', '引用标注格式可疑'));
  assert.ok(has('研究指出[1、2]', '引用标注格式可疑'));
});

test('引用：参考文献序号写法', () => {
  assert.ok(has('1. 张三. 题名[J]. 刊名, 2020, 1(1): 1-5.', '参考文献条目格式可疑'));
  assert.ok(!has('[1] 张三. 题名[J]. 刊名, 2020, 1(1): 1-5.', '参考文献条目格式可疑'));
});

/* ---------------- 风格 ---------------- */

test('风格：模板化表述密度过高', () => {
  const text = '随着人工智能技术的不断发展，综上所述，值得注意的是，本研究具有重要意义，' +
    '提供了新的思路，在数字化转型背景下，总而言之';
  assert.ok(has(text, '模板化/AI 腔表述偏多'));
});

test('风格：正常学术表述不误报', () => {
  assert.ok(!has('本文采用实证方法，收集 3 000 条样本，检验了三个假设。', '模板化/AI 腔表述偏多'));
});

test('风格：口语化表述', () => {
  assert.ok(has('众所周知，这是一个优势', '口语化表述'));
  assert.ok(!has('研究表明这是一个优势', '口语化表述'));
});

test('风格：欧化长句', () => {
  const long = '这是一个非常长的句子'.repeat(12);
  assert.ok(has(long, '疑似欧化长句'));
});

test('风格：段落过长', () => {
  const p = '这是一段话。'.repeat(120);
  assert.ok(has(p, '段落过长'));
});

test('风格：重复用词', () => {
  assert.ok(has('研究研究研究表明', '重复用词'));
});

/* ---------------- 图表 ---------------- */

test('图表：有编号无引用表述', () => {
  assert.ok(has('图2-3 展示了结果', '图表引用表述缺失'));
  assert.ok(!has('如图2-3所示，结果明显', '图表引用表述缺失'));
  assert.ok(has('表3-1 列出了变量', '图表引用表述缺失'));
  assert.ok(!has('如表3-1所示，变量清晰', '图表引用表述缺失'));
});

test('图表：编号未按章', () => {
  assert.ok(has('见表 1 所示', '图表编号未按章编号'));
  assert.ok(!has('见表3-1 所示', '图表编号未按章编号'));
});

/* ---------------- 摘要 ---------------- */

test('摘要：含引用编号或图表号', () => {
  assert.ok(has('本文研究了[1]的问题', '摘要中出现公式、图表或引用编号', { type: 'abstract' }));
  assert.ok(has('如图2-3所示', '摘要中出现公式、图表或引用编号', { type: 'abstract' }));
  assert.ok(!has('本文研究了核心问题', '摘要中出现公式、图表或引用编号', { type: 'abstract' }));
});

test('摘要：超过 800 字', () => {
  const t = '字'.repeat(900);
  const r = TW.checker.run({ text: t, type: 'abstract' });
  const h = r.hits.find((x) => x.t === '中文摘要超过 800 字');
  assert.ok(h && h.msg.includes('超出 100 字'));
});

test('摘要：未超字数不报', () => {
  assert.ok(!has('字'.repeat(700), '中文摘要超过 800 字', { type: 'abstract' }));
});

test('摘要规则在正文类型下不生效', () => {
  assert.ok(!has('本文研究了[1]的问题', '摘要中出现公式、图表或引用编号'));
  assert.ok(!has('字'.repeat(900), '中文摘要超过 800 字'));
});

test('摘要类型不跑字数偏离规则', () => {
  assert.ok(!has('字'.repeat(300), '字数偏离目标', { type: 'abstract' }));
});

/* ---------------- 关键词 ---------------- */

test('关键词：数量不在 3～5 个', () => {
  assert.ok(has('关键词：A B', '关键词数量不在 3～5 个'));
  assert.ok(has('关键词：A B C D E F', '关键词数量不在 3～5 个'));
  assert.ok(!has('关键词：生成式AI 电商 直播 转化率', '关键词数量不在 3～5 个'));
});

test('关键词：在正文类型下同样生效', () => {
  assert.ok(has('关键词：A B', '关键词数量不在 3～5 个'));
});

/* ---------------- 篇幅 ---------------- */

test('篇幅：偏离目标', () => {
  const short = '这是一段正文内容。'.repeat(20);   // 约 180 字，低于阈值不判
  assert.ok(!has(short, '字数偏离目标'));

  const mid = '这是一段正文内容。'.repeat(400);   // 约 3600 字
  assert.ok(has(mid, '字数偏离目标'));
});

test('篇幅：自定义目标值生效', () => {
  const text = '字'.repeat(1000);
  const r = TW.checker.run({ text, type: 'body', target: 1000 });
  assert.ok(!r.hits.some((h) => h.t === '字数偏离目标'));
});

/* ---------------- 类型筛选与统计 ---------------- */

test('参考文献类型只跑引用与标点规则', () => {
  const r = TW.checker.run({ text: '众所周知，这是一段很长的话'.repeat(20), type: 'refs' });
  const titles = r.hits.map((h) => h.t);
  assert.ok(!titles.includes('口语化表述'));
  assert.ok(!titles.includes('字数偏离目标'));
});

test('统计字段正确', () => {
  const r = TW.checker.run({ text: '中文内容 with English words\n\n第二段内容' });
  assert.equal(r.stats.cjk, 9);          // 中文内容(4) + 第二段内容(5)，句号不计
  assert.equal(r.stats.words, 3);
  assert.equal(r.stats.paragraphs, 2);
  assert.equal(r.stats.lines, 3);
});

test('严重与提示计数正确', () => {
  const r = TW.checker.run({ title: '生成式AI在电商直播中的应用——以某平台为例', text: '首先、我们' });
  assert.equal(r.stats.bad, 1);
  assert.equal(r.stats.warn, 1);
});

test('空输入不产生命中', () => {
  assert.equal(TW.checker.run({ text: '', title: '' }).hits.length, 0);
});

test('规则集无重复标题', () => {
  const titles = TW.checker.rules.map((r) => r.t);
  assert.equal(new Set(titles).size, titles.length);
});

test('每条规则都是纯函数且签名正确', () => {
  const v = TW.checker.buildContext({ text: '测试文本', title: '测试题目' });
  for (const r of TW.checker.rules) {
    assert.ok(['bad', 'warn'].includes(r.lv), `${r.t} 级别非法`);
    assert.ok(typeof r.f === 'function');
    const out = r.f(v);
    assert.ok(out === null || typeof out === 'string', `${r.t} 返回值类型错误：${typeof out}`);
  }
});

test('规则上下文未被规则函数污染', () => {
  const v = TW.checker.buildContext({ text: '如图2-3所示，首先、我们' });
  const before = JSON.stringify(v);
  TW.checker.rules.forEach((r) => r.f(v));
  assert.equal(JSON.stringify(v), before);
});
