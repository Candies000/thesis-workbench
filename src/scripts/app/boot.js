/* ==========================================================================
   启动
   --------------------------------------------------------------------------
   唯一在 DOM 就绪后自动执行的入口。任何初始化异常都会被捕获，
   并在页面上显示可读的错误信息，而不是留一个空白页。
   ========================================================================== */

(function (TW) {
  'use strict';

  var WEEKDAYS = ['日', '一', '二', '三', '四', '五', '六'];

  function pad2(n) { return String(n).padStart(2, '0'); }

  function todayLabel() {
    var d = new Date();
    return d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate()) +
      ' 周' + WEEKDAYS[d.getDay()];
  }

  function showFatal(err) {
    var main = TW.dom.byId('main');
    if (!main) return;
    main.innerHTML = '<div class="card"><h2>启动失败</h2>' +
      '<div class="src bad">' + TW.dom.esc(String(err && err.message || err)) + '</div>' +
      '<p class="sub">这通常是数据文件配置有误。' +
      '可在浏览器控制台执行 <code>TW.data.validate()</code> 查看具体问题。</p></div>';
  }

  function boot() {
    try {
      var problems = TW.data.validate();
      if (problems.length) {
        throw new Error('数据校验未通过：' + problems.join('；'));
      }

      var pill = TW.dom.byId('todayPill');
      if (pill) pill.textContent = todayLabel();

      TW.app.current = TW.app.readRoute();
      TW.app.renderNav();
      TW.app.render();
      TW.pages.judgeTitle();

      probeService();
    } catch (err) {
      showFatal(err);
      if (globalThis.console) console.error('[TW] boot failed:', err);
    }
  }

  /**
   * 探测是否经由本项目的服务打开。
   *
   * 只有 http(s) 打开时才需要探测：此时相对路径 `../../华航毕业论文资料/`
   * 会被浏览器收敛到站点根目录而失效，必须改走 /materials 路由。
   * 探测失败（挂在别的静态服务器上）就保持相对路径，不影响 file:// 用法。
   */
  function probeService() {
    var loc = globalThis.location;
    if (!loc || !/^https?:$/.test(loc.protocol)) return;
    if (!TW.api || typeof TW.api.health !== 'function') return;
    // 用户手工指定了别处的服务地址时，本页并非由该服务托管，保持相对路径
    if (TW.api.base() !== '') return;

    TW.api.health().then(function () {
      TW.config.servedByApi = true;
      // 资源前缀变了，重渲染当前页让链接生效
      TW.app.render();
    }, function () {
      TW.config.servedByApi = false;
    });
  }

  TW.app.boot = boot;

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
})(globalThis.TW || (globalThis.TW = {}));
