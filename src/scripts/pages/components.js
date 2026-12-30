/* ==========================================================================
   页面可复用片段
   --------------------------------------------------------------------------
   全部函数返回 HTML 字符串，不直接操作 DOM。
   涉及用户输入的插值一律经过 TW.dom.esc 转义。
   ========================================================================== */

(function (TW) {
  'use strict';

  var esc = TW.dom.esc;

  /** 依据引用块。list 元素为 [原文, 出处, 级别?] */
  function srcHtml(list) {
    return list.map(function (s) {
      return '<div class="src' + (s[2] ? ' ' + s[2] : '') + '">' + esc(s[0]) +
        '<span class="from">—— ' + esc(s[1]) + '</span></div>';
    }).join('');
  }

  /** 数值越小越好的指标（上限型） */
  var LOWER_IS_BETTER = ['pl_sim', 'pl_sim_nocite', 'pl_aigc', 'title_len', 'fn_abstract'];

  function metricText(id, m) {
    var v = TW.store.metric(id);
    if (v === '' || v === null || v === undefined) {
      return '<span style="color:var(--tx3)">' + esc(m[4]) + '</span>';
    }
    var n = parseFloat(v);
    var ok = LOWER_IS_BETTER.indexOf(m[0]) !== -1 ? n <= m[2] : n >= m[2];
    return '<span style="color:' + (ok ? 'var(--ok)' : 'var(--bad)') + ';font-weight:600">' +
      (ok ? '✓ 达标' : '✗ 未达标') + ' · ' + esc(m[4]) + '</span>';
  }

  /** 指标卡。metrics 元素为 [key, 名称, 目标值, 单位, 说明] */
  function metricHtml(sid, metrics) {
    return '<div class="grid g4">' + metrics.map(function (m) {
      var id = sid + '_' + m[0];
      return '<div class="metric"><div class="k">' + esc(m[1]) + '</div>' +
        '<div class="v"><input type="number" step="any" value="' + esc(TW.store.metric(id) || '') +
        '" oninput="TW.pages.metricInput(\'' + id + '\',this.value)" placeholder="' + m[2] +
        '"><span class="u">' + esc(m[3]) + '</span></div>' +
        '<div class="st" id="mj-' + id + '">' + metricText(id, m) + '</div></div>';
    }).join('') + '</div>';
  }

  /** 提示词块。prompts 元素为 [标题, 正文] */
  function promptHtml(sid, prompts) {
    return prompts.map(function (p, i) {
      var id = 'pr-' + sid + '-' + i;
      return '<div class="prompt"><div class="ph"><span class="tag pri">提示词</span><b>' +
        esc(p[0]) + '</b><button class="btn sm" onclick="TW.dom.copyEl(\'' + id +
        '\')">复制</button></div><pre id="' + id + '">' + esc(p[1]) + '</pre></div>';
    }).join('');
  }

  /** 分组任务清单 */
  function ckHtml(sid, groups) {
    return groups.map(function (g, gi) {
      var done = g.items.filter(function (_, ii) {
        return TW.store.isCk(TW.progress.itemId(sid, gi, ii));
      }).length;
      return '<div class="ckhead"><h4>' + esc(g.t) + '</h4>' +
        '<span class="n">' + done + ' / ' + g.items.length + '</span></div><ul class="ck">' +
        g.items.map(function (it, ii) {
          var id = TW.progress.itemId(sid, gi, ii);
          return '<li class="' + (TW.store.isCk(id) ? 'done' : '') + '">' +
            '<input type="checkbox" data-id="' + id + '" data-stage="' + sid + '"' +
            (TW.store.isCk(id) ? ' checked' : '') + '>' +
            '<span class="t">' + esc(it[0]) +
            (it[1] ? '<small>' + esc(it[1]) + '</small>' : '') + '</span></li>';
        }).join('') + '</ul>';
    }).join('');
  }

  /** 模板/资料下载卡。kind 决定角标文字与配色 */
  function tplCard(base, item, kind) {
    var isDoc = kind === 'pdf';
    // base 是 file:// 下的相对路径；经服务访问时改走服务端路由
    var prefix = TW.config.baseFor(kind, base);
    return '<a class="tpl" href="' + esc(prefix + encodeURIComponent(item[0])) + '"' +
      (isDoc ? ' target="_blank"' : ' download') + '>' +
      '<div class="ic"' + (isDoc ? ' style="background:#c0392b"' : '') + '>' +
      (isDoc ? 'PDF' : 'DOCX') + '</div><div><b>' + esc(item[1]) + '</b><span>' +
      esc(item[2]) + '</span></div></a>';
  }

  TW.pages.srcHtml = srcHtml;
  TW.pages.metricHtml = metricHtml;
  TW.pages.metricText = metricText;
  TW.pages.promptHtml = promptHtml;
  TW.pages.ckHtml = ckHtml;
  TW.pages.tplCard = tplCard;

  /** 指标输入回调：写入 store 并就地刷新判定文字 */
  TW.pages.metricInput = function (id, val) {
    TW.store.setMetric(id, val);
    var box = TW.dom.byId('mj-' + id);
    var m = TW.pages.findMetric(id);
    if (box && m) box.innerHTML = metricText(id, m);
  };

  /** 按 <stageId>_<metricKey> 反查指标定义 */
  TW.pages.findMetric = function (id) {
    var us = id.indexOf('_');
    var sid = id.slice(0, us);
    var key = id.slice(us + 1);
    var st = TW.progress.findStage(sid);
    if (!st) return null;
    return st.metrics.filter(function (m) { return m[0] === key; })[0] || null;
  };
})(globalThis.TW || (globalThis.TW = {}));
