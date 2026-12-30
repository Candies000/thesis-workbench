/* 文献库与引用同步页 */
(function (TW) {
  'use strict';
  var esc = TW.dom.esc;
  var S = { inited: false, projects: [], pid: '', items: [], error: '', notice: '', busy: false, importPreview: [],
    form: { authors: '', year: '', title: '', source: '', doi: '', url: '', note: '', verified: false } };

  function rerender() { if (TW.app.current === 'references') TW.app.render(); }
  function loadProjects() {
    return TW.api.listProjects().then(function (r) {
      S.projects = r.items || [];
      if (!S.pid && S.projects.length) S.pid = S.projects[0].id;
      return S.pid ? loadRefs() : null;
    });
  }
  function loadRefs() {
    if (!S.pid) { S.items = []; return Promise.resolve(); }
    return TW.api.listReferences(S.pid).then(function (r) { S.items = r.items || []; });
  }
  function run(fn) {
    if (S.busy) return;
    S.busy = true; S.error = ''; S.notice = ''; rerender();
    Promise.resolve().then(fn).catch(function (e) { S.error = e.message || String(e); })
      .then(function () { S.busy = false; rerender(); });
  }
  function readForm() {
    ['authors','year','title','source','doi','url','note'].forEach(function (k) {
      var el = TW.dom.byId('ref-' + k); if (el) S.form[k] = el.value;
    });
    var v = TW.dom.byId('ref-verified'); S.form.verified = !!(v && v.checked);
  }
  function resetForm() {
    S.form = { authors:'', year:'', title:'', source:'', doi:'', url:'', note:'', verified:false };
  }
  TW.refs = TW.refs || {};
  TW.refs.init = function () {
    if (S.inited) return; S.inited = true;
    run(loadProjects);
  };
  TW.refs.select = function (id) { S.pid = id; run(loadRefs); };
  TW.refs.add = function () {
    readForm();
    if (!S.pid) { S.error = '请先创建或选择一个论文项目'; rerender(); return; }
    if (!S.form.title.trim()) { S.error = '文献题名不能为空'; rerender(); return; }
    run(function () { return TW.api.addReference(S.pid, {
      authors:S.form.authors.trim(), year:S.form.year ? parseInt(S.form.year,10) : null,
      title:S.form.title.trim(), source:S.form.source.trim(), type:'J', volume:'', issue:'', pages:'', doi:S.form.doi.trim(),
      url:S.form.url.trim(), note:S.form.note.trim(), verified:S.form.verified
    }).then(function () { resetForm(); return loadRefs().then(function () { S.notice = '文献已加入库中'; }); }); });
  };
  TW.refs.parseImport = function () {
    var el = TW.dom.byId('ref-import-text');
    var text = el ? el.value.trim() : '';
    if (!text) { S.error = '请粘贴参考文献文本'; rerender(); return; }
    run(function () { return TW.api.parseReferences(S.pid, text).then(function (r) {
      S.importPreview = r.items || [];
      S.notice = '已解析 ' + S.importPreview.length + ' 条，请确认后导入';
    }); });
  };
  TW.refs.importParsed = function () {
    if (!S.importPreview.length) { S.error = '请先解析文本'; rerender(); return; }
    run(function () { return TW.api.importReferences(S.pid, { items: S.importPreview }).then(function (r) {
      S.importPreview = [];
      S.notice = '已导入 ' + r.added_count + ' 条，跳过重复 ' + r.skipped + ' 条';
      return loadRefs();
    }); });
  };
  TW.refs.importFile = function (input) {
    if (!input.files || !input.files[0]) return;
    var fd = new FormData(); fd.append('file', input.files[0]);
    run(function () { return TW.api.importReferenceFile(S.pid, fd).then(function (r) {
      S.notice = '文件导入 ' + r.added_count + ' 条，跳过重复 ' + r.skipped + ' 条';
      return loadRefs();
    }); });
  };
  TW.refs.remove = function (id) {
    if (!globalThis.confirm('删除该文献后，正文中的引用标记不会自动删除。确定继续吗？')) return;
    run(function () { return TW.api.deleteReference(S.pid, id).then(function () {
      return loadRefs().then(function () { S.notice = '文献已删除，请检查正文是否仍有引用标记'; });
    }); });
  };
  TW.refs.verify = function (id, value) {
    var item = S.items.filter(function (x) { return x.id === id; })[0]; if (!item) return;
    run(function () { return TW.api.updateReference(S.pid, id, {
      authors:item.authors, year:item.year, title:item.title, source:item.source, type:item.type || 'J', volume:item.volume || '', issue:item.issue || '', pages:item.pages || '',
      doi:item.doi, url:item.url, note:item.note, verified:value
    }).then(loadRefs); });
  };
  TW.refs.copy = function (token) {
    if (TW.dom.copy) TW.dom.copy(token); else if (navigator.clipboard) navigator.clipboard.writeText(token);
    TW.dom.toast('已复制引用标记 ' + token);
  };
  TW.refs.sync = function () {
    if (!S.pid) { S.error = '请先选择论文项目'; rerender(); return; }
    run(function () { return TW.api.syncCitations(S.pid).then(function (r) {
      S.notice = '已同步 ' + r.used + ' 条引用，修改 ' + r.changed_sections + ' 个章节';
      if (r.missing_tokens && r.missing_tokens.length) S.error = '未找到文献：' + r.missing_tokens.join('、');
      if (r.warning) S.notice += '。' + r.warning;
      return loadRefs().then(function () {
        if (TW.ai && TW.ai._open && TW.ai.S_pid === S.pid) return TW.ai._open(S.pid);
      });
    }); });
  };

  function projectSelect() {
    return '<div class="fld"><label>当前论文项目</label><select onchange="TW.refs.select(this.value)">' +
      (S.projects.length ? S.projects.map(function (p) {
        return '<option value="' + esc(p.id) + '"' + (p.id === S.pid ? ' selected' : '') + '>' +
          esc(p.title) + '</option>';
      }).join('') : '<option value="">暂无项目，请先到 AI 写作页新建</option>') + '</select></div>';
  }
  function form() {
    return '<div class="grid g2">' +
      '<div class="fld"><label>作者</label><input id="ref-authors" placeholder="张三，李四"></div>' +
      '<div class="fld"><label>年份</label><input id="ref-year" type="number" min="1900" max="2200" placeholder="2024"></div>' +
      '<div class="fld"><label>题名 *</label><input id="ref-title" placeholder="文献题目"></div>' +
      '<div class="fld"><label>来源</label><input id="ref-source" placeholder="期刊 / 出版社 / 网站名称"></div>' +
      '<div class="fld"><label>DOI</label><input id="ref-doi" placeholder="10.xxxx/xxxxx"></div>' +
      '<div class="fld"><label>URL</label><input id="ref-url" placeholder="https://..."></div>' +
      '</div><div class="fld"><label>备注</label><input id="ref-note" placeholder="研究结论、页码、适用章节等"></div>' +
      '<label style="display:flex;gap:8px;align-items:center;margin:8px 0"><input id="ref-verified" type="checkbox">我已核对这条文献的真实性和书目信息</label>' +
      '<button class="btn pri" onclick="TW.refs.add()">加入文献库</button>';
  }
  function importBox() {
    var preview = S.importPreview.length ? '<div class="note">解析预览（' + S.importPreview.length + ' 条）<br>' +
      S.importPreview.map(function (r, i) { return (i + 1) + '. ' + esc(r.authors + '（' + (r.year || '年份待补') + '）' + r.title + '｜' + r.source); }).join('<br>') +
      '<br><button class="btn pri" onclick="TW.refs.importParsed()">确认导入解析结果</button></div>' : '';
    return '<div class="card ref-import-card"><h3>批量导入文献</h3>' +
      '<p class="sub">支持 GB/T 7714 单行文本，也支持 .txt、.bib、.ris 文件。导入后请逐条核对来源。</p>' +
      '<div class="ref-import-layout"><div class="ref-import-input"><textarea id="ref-import-text" rows="8" placeholder="粘贴类似 [1] 作者. 题名[J]. 期刊, 2024, 1(1): 1-10. DOI:10.xxxx/xxxxx"></textarea>' +
      '<div class="ref-import-actions"><button class="btn" onclick="TW.refs.parseImport()">解析粘贴文本</button>' +
      '<label class="btn">选择文件<input type="file" accept=".txt,.bib,.ris" style="display:none" onchange="TW.refs.importFile(this)"></label></div></div>' +
      (preview ? '<div class="ref-import-preview">' + preview + '</div>' : '') + '</div></div>';
  }
  function list() {
    if (!S.items.length) return '<div class="note">文献库为空。先录入你真实阅读过的文献，再在正文中使用引用标记。</div>';
    return '<div class="tw"><table class="tb"><thead><tr><th>编号</th><th>文献</th><th>引用标记</th><th>状态</th><th>操作</th></tr></thead><tbody>' +
      S.items.map(function (r) { return '<tr><td class="c">' + (r.citation_number || '—') + '</td><td><b>' +
        esc(r.formatted) + '</b>' + (r.note ? '<div class="hint">' + esc(r.note) + '</div>' : '') +
        '</td><td><code>' + esc(r.token) + '</code><br><button class="btn sm" onclick="TW.refs.copy(\'' + esc(r.token) + '\')">复制</button></td>' +
        '<td><label><input type="checkbox" ' + (r.verified ? 'checked ' : '') + 'onchange="TW.refs.verify(\'' + esc(r.id) + '\',this.checked)"> 已核验</label></td>' +
        '<td><button class="btn sm" onclick="TW.refs.remove(\'' + esc(r.id) + '\')">删除</button></td></tr>'; }).join('') +
      '</tbody></table></div>';
  }
  TW.pages.references = function () {
    if (!S.inited && typeof globalThis.setTimeout === 'function') setTimeout(function () { TW.refs.init(); }, 0);
    return '<div class="card"><h2>文献库与引用同步</h2><p class="sub">文献库绑定当前论文项目。正文先使用 <code>[@文献ID]</code> 标记，系统按全文首次出现顺序同步为 <code>[1]</code>、<code>[2]</code>。</p>' +
      '<div class="src warn"><b>只录入真实文献。</b>系统不会替你核验知网、万方或期刊数据库内容。已有的数字引用如 <code>[1]</code> 无法自动判断对应文献，首次同步后必须人工复核。</div>' +
      (S.error ? '<div class="src bad">' + esc(S.error) + '</div>' : '') + (S.notice ? '<div class="note">' + esc(S.notice) + '</div>' : '') +
      projectSelect() + (S.busy ? '<div class="note">正在处理……</div>' : '') + '</div>' +
      '<div class="card"><h3>录入文献</h3>' + (S.pid ? form() : '<div class="note">请先在 AI 写作页创建论文项目。</div>') + '</div>' +
      (S.pid ? importBox() : '') +
      '<div class="card"><h3>项目文献（' + S.items.length + '）</h3>' + list() +
      (S.pid ? '<div style="margin-top:12px"><button class="btn pri" onclick="TW.refs.sync()">同步全文引用编号</button><span class="hint" style="margin-left:8px">同步前请把正文中的引用标记改为文献库提供的 <code>[@...]</code> 形式。</span></div>' : '') + '</div>';
  };
})(globalThis.TW || (globalThis.TW = {}));
