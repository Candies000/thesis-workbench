/* ==========================================================================
   路由与事件绑定
   --------------------------------------------------------------------------
   采用「整页重渲染」而非增量更新：页面规模小（最大约 150 个清单项），
   重渲染成本可忽略，换来的是状态与视图不会不一致。
   ========================================================================== */

(function (TW) {
  'use strict';

  /** 页面 id → 渲染函数 */
  function renderer(id) {
    if (id === 'overview') return TW.pages.overview;
    if (id === 'project') return TW.pages.project;
    if (id === 'timeline') return TW.pages.timeline;
    if (id === 'checker') return TW.pages.checker;
    if (id === 'compliance') return TW.pages.compliance;
    if (id === 'rules') return TW.pages.rules;
    if (id === 'files') return TW.pages.files;
    if (id === 'aiwrite') return TW.pages.aiwrite;
    if (id === 'references') return TW.pages.references;
    if (id === 'research') return TW.pages.research;
    if (id === 'feedback') return TW.pages.review;
    if (id === 'promptlib') return TW.pages.promptlib;
    var st = TW.progress.findStage(id);
    return st ? function () { return TW.pages.stage(st); } : null;
  }

  TW.app.render = function () {
    var main = TW.dom.byId('main');
    var fn = renderer(TW.app.current);
    main.innerHTML = fn ? fn() : '<div class="card"><p>未找到页面：' +
      TW.dom.esc(TW.app.current) + '</p></div>';
    TW.app.bindEvents();
    if (TW.app.current === 'aiwrite' && TW.ai && TW.ai.bindEditorState) {
      TW.ai.bindEditorState();
    }
  };

  TW.app.go = function (id) {
    if (!TW.app.findPage(id)) return;
    TW.app.current = id;
    TW.app.rememberRoute(id);
    if (globalThis.location && globalThis.location.hash !== '#' + id) {
      globalThis.location.hash = id;
    }
    TW.app.renderNav();
    TW.app.render();
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  if (globalThis.addEventListener) {
    globalThis.addEventListener('hashchange', function () {
      var id = TW.app.readRoute();
      if (id === TW.app.current) return;
      TW.app.current = id;
      TW.app.rememberRoute(id);
      TW.app.renderNav();
      TW.app.render();
      window.scrollTo({ top: 0, behavior: 'smooth' });
    });
  }

  /** 重渲染当前页并刷新侧栏（导入/清空后调用） */
  TW.app.refresh = function () {
    TW.app.renderNav();
    TW.app.render();
  };

  /** 绑定清单勾选。环节页与总览「待确认」共用一套逻辑。 */
  TW.app.bindEvents = function () {
    TW.dom.all('ul.ck input[type=checkbox]').forEach(function (el) {
      el.onchange = function () {
        var id = el.dataset.id;
        var checked = el.checked;
        TW.store.setCk(id, checked);
        var li = el.closest('li');
        if (li) li.classList.toggle('done', checked);

        var sid = el.dataset.stage;
        if (!sid) return;
        var p = TW.progress.stage(sid);
        var lab = TW.dom.byId('cnt-' + sid);
        if (lab) lab.textContent = p.done + ' / ' + p.tot;

        // 分组小计：清单 ul 紧跟在 .ckhead 之后
        var ul = el.closest('ul.ck');
        var head = ul && ul.previousElementSibling;
        if (head && head.classList.contains('ckhead')) {
          var all = ul.querySelectorAll('input[type=checkbox]');
          var done = Array.prototype.filter.call(all, function (c) { return c.checked; }).length;
          var n = head.querySelector('.n');
          if (n) n.textContent = done + ' / ' + all.length;
        }

        TW.app.refreshProgress();
      };
    });
  };
})(globalThis.TW || (globalThis.TW = {}));
