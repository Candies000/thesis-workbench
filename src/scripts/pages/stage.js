/* ==========================================================================
   环节详情页（六个环节共用）
   ========================================================================== */

(function (TW) {
  'use strict';

  var esc = TW.dom.esc;
  var P = TW.pages;

  TW.pages.stage = function (st) {
    var p = TW.progress.stage(st.id);

    return '' +
      '<div class="card">' +
        '<h2><span style="color:var(--pri)">' + st.ico + '</span> ' + esc(st.name) +
          ' <span class="tag ' + (p.pct === 100 ? 'ok' : 'pri') + '">' +
          (p.pct === 100 ? '已完成' : '进行中') + ' ' + p.done + '/' + p.tot + '</span></h2>' +
        '<p class="sub">' + esc(st.lead) + '</p>' +
        '<div class="bar' + (p.pct === 100 ? ' ok' : '') + '"><i style="width:' + p.pct + '%"></i></div>' +
        '<div style="margin-top:14px">' + P.srcHtml(st.srcs) + '</div>' +
      '</div>' +

      '<div class="card">' +
        '<h3>本环节模板</h3>' +
        P.tplCard(TW.config.assetBase, [st.tpl, st.tplName, st.tplDesc], 'docx') +
        '<div class="note"><b>用法：</b>下载后用 Word 打开，红色【】开头的段落是填写提示，' +
          '交付前整段删除。模板页面、字体、行距、页眉、页码已按 2022 撰写规范预设，' +
          '不要手动改这些参数。</div>' +
      '</div>' +

      '<div class="card">' +
        '<h3>关键指标</h3>' +
        P.metricHtml(st.id, st.metrics) +
      '</div>' +

      '<div class="card">' +
        '<h3>任务清单 <span class="tag gray" id="cnt-' + st.id + '">' + p.done + ' / ' + p.tot + '</span></h3>' +
        '<p class="sub">勾选状态自动保存在本机浏览器，可随时关闭。</p>' +
        P.ckHtml(st.id, st.groups) +
      '</div>' +

      '<div class="card">' +
        '<h3>写作提示词</h3>' +
        '<p class="sub">把 <code>{…}</code> 换成你的内容再发给 AI。' +
          '提示词刻意要求“只给思路、不代写正文、不编造文献”。</p>' +
        P.promptHtml(st.id, st.prompts) +
      '</div>' +

      '<div class="card">' +
        '<h3>本环节备忘</h3>' +
        '<div class="fld"><textarea placeholder="记录导师意见、待确认事项、自己的思路…" ' +
          'oninput="TW.store.setNote(\'' + st.id + '\',this.value)">' +
          esc(TW.store.note(st.id)) + '</textarea></div>' +
      '</div>';
  };
})(globalThis.TW || (globalThis.TW = {}));
