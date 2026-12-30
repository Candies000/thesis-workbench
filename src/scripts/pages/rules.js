/* ==========================================================================
   规则库页
   ========================================================================== */

(function (TW) {
  'use strict';

  var esc = TW.dom.esc;

  TW.pages.rules = function () {
    var groups = TW.data.ruleGroups.map(function (g) {
      return '<div class="rk"><div class="ckhead"><h4>' + esc(g[0]) + '</h4></div>' +
        g[1].map(function (x) {
          return '<div class="src' + (x[2] ? ' ' + x[2] : '') + '">' + esc(x[0]) +
            '<span class="from">—— ' + esc(x[1]) + '</span></div>';
        }).join('') + '</div>';
    }).join('');

    return '' +
      '<div class="card">' +
        '<h2>规则库 <span class="tag pri">' + TW.data.ruleGroups.length + ' 组 · 均标注出处</span></h2>' +
        '<p class="sub">下列条款全部摘自教务处与经管学院官网公开文件。' +
          '遇到与学院口头要求冲突时，以学院最新通知为准。</p>' +
        '<div class="fld"><input id="ruleSearch" ' +
          'placeholder="搜索规则关键词，如：摘要、查重、页眉、参考文献…" ' +
          'oninput="TW.pages.filterRules(this.value)"></div>' +
        '<div id="ruleBox">' + groups + '</div>' +
      '</div>';
  };

  /** 按关键词隐藏不匹配的规则组 */
  TW.pages.filterRules = function (q) {
    q = (q || '').trim().toLowerCase();
    TW.dom.all('#ruleBox .rk').forEach(function (el) {
      el.style.display = (!q || el.innerText.toLowerCase().indexOf(q) !== -1) ? '' : 'none';
    });
  };
})(globalThis.TW || (globalThis.TW = {}));
