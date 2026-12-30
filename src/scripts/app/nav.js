/* ==========================================================================
   导航：页面清单、侧栏渲染、总进度刷新
   ========================================================================== */

(function (TW) {
  'use strict';

  var esc = TW.dom.esc;

  /** 页面清单。stage 字段标记该页对应某个环节（侧栏显示百分比） */
  TW.app.pages = [
    { id: 'project', ico: '◆', name: '项目管理', group: '项目总览' },
    { id: 'overview', ico: '◆', name: '快速总览', group: '项目总览' },
    { id: 'timeline', ico: '◆', name: '时间轴', group: '项目总览' }
  ].concat(TW.data.stages.map(function (s) {
    return { id: s.id, ico: s.ico, name: s.name, stage: s.id, group: '论文流程' };
  })).concat([
    { id: 'aiwrite', ico: '◆', name: 'AI 写作', group: '写作工作区' },
    { id: 'references', ico: '◆', name: '文献库', group: '写作工作区' },
    { id: 'research', ico: '◆', name: '研究设计', group: '写作工作区' },
    { id: 'feedback', ico: '◆', name: '版本与反馈', group: '写作工作区' },
    { id: 'checker', ico: '◆', name: '文本自查', group: '检查与规范' },
    { id: 'compliance', ico: '◆', name: '合规总检查', group: '检查与规范' },
    { id: 'rules', ico: '◆', name: '规则库', group: '检查与规范' },
    { id: 'files', ico: '◆', name: '模板与资料', group: '资料工具' },
    { id: 'promptlib', ico: '◆', name: '提示词库', group: '资料工具' }
  ]);

  var ROUTE_KEY = 'nciae_workbench_route';
  function validRoute(id) { return !!TW.app.pages.filter(function (p) { return p.id === id; })[0]; }

  TW.app.current = 'overview';

  TW.app.readRoute = function () {
    var hash = String(globalThis.location && globalThis.location.hash || '').replace(/^#\/?/, '');
    var saved = '';
    try { saved = globalThis.localStorage.getItem(ROUTE_KEY) || ''; } catch (e) { /* ignore */ }
    return validRoute(hash) ? hash : (validRoute(saved) ? saved : 'overview');
  };

  TW.app.rememberRoute = function (id) {
    try { globalThis.localStorage.setItem(ROUTE_KEY, id); } catch (e) { /* ignore */ }
  };

  TW.app.findPage = function (id) {
    return TW.app.pages.filter(function (p) { return p.id === id; })[0] || null;
  };

  TW.app.renderNav = function () {
    var group = '';
    var html = '';
    TW.app.pages.forEach(function (p) {
      if (p.group !== group) {
        group = p.group;
        html += '<div class="grp">' + esc(group) + '</div>';
      }
      html += '<div class="nav' + (p.id === TW.app.current ? ' on' : '') +
        '" onclick="TW.app.go(\'' + p.id + '\')"><span class="ico">' + p.ico + '</span>' +
        '<span>' + esc(p.name) + '</span>' +
        (p.stage ? '<span class="pct" id="pct-' + p.id + '">0%</span>' : '') + '</div>';
    });
    TW.dom.byId('nav').innerHTML = html;
    TW.app.refreshProgress();
  };

  /** 刷新侧栏各环节百分比与总进度条 */
  TW.app.refreshProgress = function () {
    var t = TW.progress.total();
    var pctEl = TW.dom.byId('totPct');
    if (pctEl) pctEl.textContent = t.pct + '%';

    var bar = TW.dom.byId('totBar');
    if (bar) {
      bar.firstElementChild.style.width = t.pct + '%';
      bar.className = 'bar' + (t.pct === 100 ? ' ok' : '');
    }

    var hint = TW.dom.byId('totHint');
    if (hint) {
      hint.textContent = (t.tot && t.done === t.tot)
        ? '全部完成 🎉'
        : '已完成 ' + t.done + ' / ' + t.tot + ' 项';
    }

    TW.app.pages.forEach(function (p) {
      if (!p.stage) return;
      var el = TW.dom.byId('pct-' + p.id);
      if (el) el.textContent = TW.progress.stage(p.id).pct + '%';
    });
  };
})(globalThis.TW || (globalThis.TW = {}));
