/* 论文提交前合规总检查 */
(function (TW) {
  'use strict';
  var esc = TW.dom.esc, S = { loaded: false, project: null, error: '' };
  function load() { return TW.api.listProjects().then(function (r) { var p = (r.items || [])[0]; return p ? TW.api.getProject(p.id).then(function (x) { S.project = x; }) : null; }).catch(function (e) { S.error = e.message || String(e); }); }
  function check(label, ok, detail) { return '<div class="r ' + (ok ? 'ok' : 'bad') + '"><span class="tag ' + (ok ? 'ok' : 'bad') + '">' + (ok ? '通过' : '待补') + '</span><div class="bd"><b>' + esc(label) + '</b><div class="ex" style="font-family:inherit">' + esc(detail) + '</div></div></div>'; }
  TW.pages.compliance = function () {
    if (!S.loaded) { S.loaded = true; load().then(function () { if (TW.app.current === 'compliance') TW.app.render(); }); }
    if (!S.project) return '<div class="card"><h2>论文提交前合规总检查</h2><p class="sub">正在读取当前项目，并准备检查题目、章节、文献、摘要、关键词和待补材料。</p><div class="note">请先在 AI 写作页创建或打开论文项目。检查结果用于提交前自查，不能替代导师审核、格式人工复核和学校查重系统。项目打开后，系统会逐项显示通过或待补，并给出当前数据和修改方向。</div>' + (S.error ? '<div class="src bad">' + esc(S.error) + '</div>' : '') + '</div>';
    var p = S.project, sections = p.sections || [], chapters = sections.filter(function (x) { return x.level === 1; }), written = chapters.filter(function (x) { return x.draft || x.final; }), refs = p.references || [], titleOk = p.title && p.title.length <= 25 && !/[，。！？：；、]/.test(p.title);
    var items = [
      check('论文题目格式', !!titleOk, titleOk ? '题目长度和标点符合当前规则' : '请检查题目长度、标点和副标题'),
      check('论文框架', sections.length >= 3, '当前有 ' + sections.length + ' 个结构节点'),
      check('正文写作进度', written.length === chapters.length && chapters.length > 0, '已完成 ' + written.length + ' / ' + chapters.length + ' 章'),
      check('参考文献数量', refs.length >= 13, '当前文献库有 ' + refs.length + ' 条，学校口径建议正文不少于 13 篇'),
      check('中文摘要', !!p.abstract_cn && TW.dom.countCjk(p.abstract_cn) <= 800, p.abstract_cn ? '当前 ' + TW.dom.countCjk(p.abstract_cn) + ' 字' : '尚未生成中文摘要'),
      check('关键词数量', (p.keywords || []).length >= 3 && (p.keywords || []).length <= 5, '当前 ' + (p.keywords || []).length + ' 个关键词'),
      check('真实数据与待补材料', !(chapters.some(function (x) { return (x.checklist || []).length; })), '请逐项补齐章节末尾列出的真实材料')
    ];
    return '<div class="card"><h2>论文提交前合规总检查</h2><p class="sub">检查结果用于提交前自查，不能替代导师审核和学校查重系统。</p><div class="res">' + items.join('') + '</div><div class="note">检查范围包括题目、结构、写作进度、文献、摘要、关键词和待补材料。</div></div>';
  };
})(globalThis.TW || (globalThis.TW = {}));
