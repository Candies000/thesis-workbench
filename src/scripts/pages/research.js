/* 研究设计与真实数据页 */
(function (TW) {
  'use strict';
  var esc = TW.dom.esc;
  var S = { inited: false, projects: [], pid: '', research: {}, assets: [], versions: [], error: '', notice: '', busy: false, checks: null };
  function rerender() { if (TW.app.current === 'research') TW.app.render(); }
  function run(fn) { if (S.busy) return; S.busy = true; S.error = ''; rerender(); Promise.resolve().then(fn).catch(function (e) { S.error = e.message || String(e); }).then(function () { S.busy = false; rerender(); }); }
  function load() { return TW.api.listProjects().then(function (r) { S.projects = r.items || []; if (!S.pid && S.projects.length) S.pid = S.projects[0].id; if (!S.pid) return null; return Promise.all([TW.api.getProject(S.pid), TW.api.listResearchVersions(S.pid)]).then(function (x) { S.research = x[0].research || {}; S.assets = x[0].data_assets || []; S.versions = x[1].items || []; }); }); }
  function humanTime(value) { var d = new Date(value); if (isNaN(d.getTime())) return value || ''; var diff = Math.max(0, Date.now() - d.getTime()), min = Math.floor(diff / 60000), hour = Math.floor(min / 60), day = Math.floor(hour / 24); if (min < 1) return '刚刚'; if (min < 60) return min + '分钟前'; if (hour < 24) return hour + '小时前'; if (day < 7) return day + '天前'; return d.getFullYear() + '年' + (d.getMonth() + 1) + '月' + d.getDate() + '日 ' + String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0'); }
  TW.research = TW.research || {};
  TW.research.init = function () { if (S.inited) return; S.inited = true; run(load); };
  TW.research.select = function (id) { S.pid = id; run(load); };
  function val(k) { var e = TW.dom.byId('research-' + k); return e ? e.value : ''; }
  TW.research.save = function () { if (!S.pid) return; var body = { research_questions: val('research_questions'), objectives: val('objectives'), variables: val('variables'), hypotheses: val('hypotheses'), data_source: val('data_source'), sample_size: val('sample_size'), analysis_method: val('analysis_method'), ethics_note: val('ethics_note') }; run(function () { return TW.api.saveResearch(S.pid, body).then(function () { S.notice = '研究设计已保存'; return load(); }); }); };
  TW.research.check = function () {
    var labels = { research_questions: '研究问题', objectives: '研究目标', variables: '变量与测量指标', hypotheses: '研究假设', data_source: '数据来源', sample_size: '样本量 / 样本说明', analysis_method: '分析方法' };
    var items = Object.keys(labels).map(function (k) {
      return val(k).trim() ? { ok: true, text: labels[k] + '已填写' } : { ok: false, text: '还缺少' + labels[k] };
    });
    var vars = val('variables').trim();
    var hyps = val('hypotheses').trim();
    if (vars && hyps) {
      var terms = vars.split(/[，,、；;\n]/).map(function (x) { return x.trim(); }).filter(function (x) { return x.length >= 2; });
      var matched = terms.filter(function (x) { return hyps.indexOf(x) >= 0; });
      items.push(matched.length ? { ok: true, text: '变量名称在研究假设中有对应表述' } :
        { ok: false, text: '变量名称没有在研究假设中找到对应表述，请检查命名是否统一' });
    }
    if (val('analysis_method').trim() && !/(回归|结构方程|SEM|方差|实验|内容分析|描述性|相关|中介|调节|扎根|案例)/i.test(val('analysis_method'))) {
      items.push({ ok: false, text: '分析方法表述较笼统，建议写明具体统计或质性方法' });
    }
    S.checks = items;
    rerender();
  };
  TW.research.snapshot = function () { if (!S.pid) return; var title = (TW.dom.byId('researchVersionTitle') || {}).value || ''; var note = (TW.dom.byId('researchVersionNote') || {}).value || ''; run(function () { return TW.api.createResearchVersion(S.pid, { title: title, note: note }).then(function () { S.notice = '研究设计版本已保存'; return load(); }); }); };
  TW.research.restoreVersion = function (id) { if (!confirm('恢复后会覆盖当前研究设计，确定继续吗？')) return; run(function () { return TW.api.restoreResearchVersion(S.pid, id).then(function () { S.notice = '研究设计已恢复'; return load(); }); }); };
  TW.research.deleteVersion = function (id) { if (!confirm('确定删除这个研究设计版本吗？')) return; run(function () { return TW.api.deleteResearchVersion(S.pid, id).then(function () { S.notice = '研究设计版本已删除'; return load(); }); }); };
  TW.research.upload = function () { var f = TW.dom.byId('dataFile'); if (!f || !f.files[0]) { S.error = '请选择 CSV 或 TXT 数据文件'; rerender(); return; } var fd = new FormData(); fd.append('file', f.files[0]); fd.append('description', (TW.dom.byId('dataDesc') || {}).value || ''); run(function () { return TW.api.uploadDataAsset(S.pid, fd).then(function (a) { S.notice = '数据已导入：' + a.original_name + '，' + a.row_count + ' 行'; return load(); }); }); };
  function select() { return '<div class="fld"><label>当前论文项目</label><select onchange="TW.research.select(this.value)">' + (S.projects.length ? S.projects.map(function (p) { return '<option value="' + esc(p.id) + '"' + (p.id === S.pid ? ' selected' : '') + '>' + esc(p.title) + '</option>'; }).join('') : '<option>请先在 AI 写作页创建项目</option>') + '</select></div>'; }
  function field(k, label, rows) { return '<div class="fld"><label>' + label + '</label><textarea id="research-' + k + '" rows="' + (rows || 3) + '">' + esc(S.research[k] || '') + '</textarea></div>'; }
  function versionCard() { if (!S.versions.length) return '<div class="note" style="margin-top:12px">还没有研究设计历史版本。建议在重大修改前先保存一个版本。</div>'; return '<div class="tw" style="margin-top:12px"><table class="tb"><thead><tr><th>版本</th><th>说明</th><th>时间</th><th>操作</th></tr></thead><tbody>' + S.versions.slice().reverse().map(function (v) { return '<tr><td>' + esc(v.title) + '</td><td>' + esc(v.note || '') + '</td><td title="' + esc(v.created_at) + '">' + esc(humanTime(v.created_at)) + '</td><td><button class="btn sm" onclick="TW.research.restoreVersion(\'' + esc(v.id) + '\')">恢复</button> <button class="btn sm" onclick="TW.research.deleteVersion(\'' + esc(v.id) + '\')">删除</button></td></tr>'; }).join('') + '</tbody></table></div>'; }
  function checksHtml() { if (!S.checks) return ''; var good = S.checks.filter(function (x) { return x.ok; }).length; return '<div class="research-checks"><div class="sub">检查结果：' + good + ' / ' + S.checks.length + ' 项通过</div>' + S.checks.map(function (x) { return '<div class="research-check ' + (x.ok ? 'ok' : 'bad') + '"><b>' + (x.ok ? '✓' : '！') + '</b><span>' + esc(x.text) + '</span></div>'; }).join('') + '</div>'; }
  TW.pages.research = function () { if (!S.inited) setTimeout(TW.research.init, 0); return '<div class="card"><h2>研究设计与真实数据</h2><p class="sub">记录研究问题、变量、假设、数据来源和分析方法。AI 只能解释你导入的真实数据，不能替你生成统计结果。</p>' + (S.error ? '<div class="src bad">' + esc(S.error) + '</div>' : '') + (S.notice ? '<div class="note">' + esc(S.notice) + '</div>' : '') + select() + '</div>' + '<div class="card"><h3>研究设计</h3>' + field('research_questions', '研究问题') + field('objectives', '研究目标') + field('variables', '变量与测量指标') + field('hypotheses', '研究假设') + '<div class="grid g2">' + field('data_source', '数据来源') + field('sample_size', '样本量 / 样本说明') + field('analysis_method', '分析方法') + field('ethics_note', '伦理与隐私说明') + '</div><div style="display:flex;gap:8px;flex-wrap:wrap"><button class="btn pri" onclick="TW.research.save()">保存研究设计</button><button class="btn" onclick="TW.research.check()">检查研究设计</button></div>' + checksHtml() + '</div>' + '<div class="card"><h3>研究设计版本管理</h3><p class="sub">在修改研究问题、变量或假设前保存版本，之后可以查看历史并恢复。</p><div class="grid g2"><div class="fld"><label>版本名称</label><input id="researchVersionTitle" placeholder="例如：加入服务失败调节变量"></div><div class="fld"><label>说明</label><input id="researchVersionNote" placeholder="本次修改了哪些研究设计内容"></div></div><button class="btn pri" onclick="TW.research.snapshot()">保存研究设计版本</button>' + versionCard() + '</div>' + '<div class="card"><h3>真实数据文件</h3><p class="sub">当前支持 CSV / TXT。建议从 Excel 或 SPSS 导出 CSV 后导入，系统只读取列名和行数，不自动修改原始文件。</p><div class="grid g2"><div class="fld"><label>数据文件</label><input id="dataFile" type="file" accept=".csv,.txt"></div><div class="fld"><label>说明</label><input id="dataDesc" placeholder="问卷数据、回归结果或编码表"></div></div><button class="btn pri" onclick="TW.research.upload()">导入数据文件</button>' + (S.assets.length ? '<div class="tw" style="margin-top:12px"><table class="tb"><thead><tr><th>文件</th><th>行数</th><th>列名</th><th>说明</th></tr></thead><tbody>' + S.assets.map(function (a) { return '<tr><td>' + esc(a.original_name) + '</td><td>' + esc(a.row_count) + '</td><td>' + esc((a.columns || []).join('、')) + '</td><td>' + esc(a.description || '') + '</td></tr>'; }).join('') + '</tbody></table></div>' : '<div class="note" style="margin-top:12px">还没有导入数据。</div>') + '</div>'; };
})(globalThis.TW || (globalThis.TW = {}));
