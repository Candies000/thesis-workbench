/* ==========================================================================
   时间轴页
   ========================================================================== */

(function (TW) {
  'use strict';

  var esc = TW.dom.esc;
  var S = TW.data.sources;

  TW.pages.timeline = function () {
    var items = TW.data.timeline.map(function (x) {
      return '<div class="it ' + x[0] + '"><div class="d">' + esc(x[1]) + '</div><b>' +
        esc(x[2]) + '</b><p>' + esc(x[3]) + '</p></div>';
    }).join('');

    var risks = TW.data.timelineRisks.map(function (r) {
      return '<div class="src' + (r[2] ? ' ' + r[2] : '') + '">' + esc(r[0]) +
        '<span class="from">—— ' + esc(S[r[1]] || r[1]) + '</span></div>';
    }).join('');

    return '' +
      '<div class="card">' +
        '<h2>时间轴 <span class="tag warn">部分节点为 2026 届参考</span></h2>' +
        '<p class="sub">周次以第四学年第二学期计。具体日期请以经管学院 2027 届工作方案与校历为准。</p>' +
        '<div class="tl">' + items + '</div>' +
      '</div>' +
      '<div class="card"><h3>关键风险提示</h3>' + risks + '</div>';
  };
})(globalThis.TW || (globalThis.TW = {}));
