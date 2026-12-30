/* ==========================================================================
   提示词库页
   --------------------------------------------------------------------------
   与「规则库」平行：规则库管「学校要求什么」，这里管「怎么让 AI 帮你做」。
   每条提示词可一键复制，复制后把末尾 [在此处粘贴…] 换成自己的内容。

   全部函数返回 HTML 字符串；库内文案来自数据层，无需转义但仍统一走 esc。
   ========================================================================== */

(function (TW) {
  'use strict';

  var esc = TW.dom.esc;

  /** 环节 id → 短名，用于在提示词卡上标注「什么时候用」 */
  function stageShort(id) {
    var st = TW.progress.findStage(id);
    return st ? st.short || st.name : id;
  }

  /** 一条提示词卡 */
  function itemHtml(it) {
    var pid = 'pl-' + it.id;
    var tags = it.stages.map(function (s) {
      return '<span class="tag acc" title="适用环节">' + esc(stageShort(s)) + '</span>';
    }).join('');

    return '<div class="prompt pl-item" data-group="' + esc(it.group) + '">' +
      '<div class="ph">' +
        '<span class="tag pri">提示词</span>' +
        '<b>' + esc(it.title) + '</b>' +
        tags +
        '<button class="btn sm" onclick="TW.dom.copyEl(\'' + pid + '\')">复制</button>' +
      '</div>' +
      '<div class="pl-io">' + esc(it.io) + '</div>' +
      '<div class="pl-note">' + esc(it.note) + '</div>' +
      '<pre id="' + pid + '">' + esc(it.body) + '</pre>' +
    '</div>';
  }

  /** 一个分组 */
  function groupHtml(g) {
    return '<div class="rk pl-group" data-group="' + esc(g.id) + '">' +
      '<div class="ckhead"><h4>' + esc(g.name) + '</h4>' +
        '<span class="n">' + g.items.length + ' 条</span></div>' +
      '<div class="pl-desc">' + esc(g.desc) + '</div>' +
      g.items.map(itemHtml).join('') +
    '</div>';
  }

  TW.pages.promptlib = function () {
    var total = TW.data.promptItems.length;
    var groups = TW.data.promptGroups;

    // 分组筛选按钮
    var tabs = '<span class="tag pri pl-tab" data-g="" onclick="TW.pages.filterPromptGroup(\'\')">全部 ' +
      total + '</span>' + groups.map(function (g) {
        return '<span class="tag gray pl-tab" data-g="' + esc(g.id) +
          '" onclick="TW.pages.filterPromptGroup(\'' + esc(g.id) + '\')">' +
          esc(g.name) + ' ' + g.items.length + '</span>';
      }).join('');

    return '' +
      '<div class="card">' +
        '<h2>提示词库 <span class="tag pri">' + total + ' 条 · ' + groups.length + ' 组</span></h2>' +
        '<p class="sub">来自开源项目 <b>awesome-ai-research-writing</b>，已按「电子商务 · AI+电商」' +
          '做过领域定制。复制后把末尾 <code>[在此处粘贴…]</code> 换成你自己的内容，' +
          '再发给任意 AI 对话窗口即可。</p>' +

        '<div class="src warn"><b>已内置工作台护栏。</b>每条提示词的 <code># Input</code> 之前' +
          '都插入了学校规范要点与防编造约束，优先级高于原文 Constraints——' +
          'AI 不会替你编造参考文献、数据或案例。</div>' +

        '<div class="src"><b>它与「AI 写作」页互补。</b>这里处理<b>你已经写好</b>的文字' +
          '（翻译、润色、缩写、审稿）；AI 写作页负责从大纲<b>生成初稿</b>。' +
          '两者产出的内容都需你自己核对后定稿。</div>' +

        '<div class="fld"><input id="plSearch" ' +
          'placeholder="搜索提示词，如：翻译、润色、去 AI 味、图题、回归、审稿…" ' +
          'oninput="TW.pages.filterPrompts(this.value)"></div>' +
        '<div class="pl-tabs">' + tabs + '</div>' +
        '<div id="plBox">' + groups.map(groupHtml).join('') + '</div>' +
      '</div>' +

      '<div class="card">' +
        '<h3>怎么配合各环节用</h3>' +
        '<div class="tw"><table class="tb"><thead><tr>' +
          '<th>环节</th><th>推荐提示词</th></tr></thead><tbody>' +
        TW.data.stages.map(function (st) {
          var mine = TW.data.promptItems.filter(function (it) {
            return it.stages.indexOf(st.id) !== -1;
          });
          return '<tr><td><b>' + esc(st.ico + ' ' + st.name) + '</b></td><td>' +
            (mine.length
              ? mine.map(function (it) {
                  return '<a href="#" onclick="TW.pages.jumpPrompt(\'' + esc(it.id) +
                    '\');return false">' + esc(it.title) + '</a>';
                }).join('、')
              : '<span style="color:var(--tx3)">本环节无专属提示词，用通用润色类即可</span>') +
            '</td></tr>';
        }).join('') +
        '</tbody></table></div>' +
      '</div>';
  };

  var curGroup = '';

  /** 按关键词过滤；与分组筛选叠加生效 */
  TW.pages.filterPrompts = function (q) {
    q = (q || '').trim().toLowerCase();
    TW.dom.all('#plBox .pl-group').forEach(function (g) {
      var gid = g.getAttribute('data-group');
      var groupOk = !curGroup || gid === curGroup;
      var any = false;

      TW.dom.all('.pl-item', g).forEach(function (el) {
        var hit = !q || el.innerText.toLowerCase().indexOf(q) !== -1;
        el.style.display = hit ? '' : 'none';
        if (hit) any = true;
      });

      g.style.display = (groupOk && any) ? '' : 'none';
    });
  };

  /** 按分组过滤 */
  TW.pages.filterPromptGroup = function (gid) {
    curGroup = gid || '';
    TW.dom.all('.pl-tab').forEach(function (t) {
      var on = t.getAttribute('data-g') === curGroup;
      t.className = 'tag pl-tab ' + (on ? 'pri' : 'gray');
    });
    var box = TW.dom.byId('plSearch');
    TW.pages.filterPrompts(box ? box.value : '');
  };

  /** 从环节对照表跳到某条提示词：清空筛选并滚动定位 */
  TW.pages.jumpPrompt = function (id) {
    var box = TW.dom.byId('plSearch');
    if (box) box.value = '';
    TW.pages.filterPromptGroup('');
    var el = TW.dom.byId('pl-' + id);
    if (el && el.scrollIntoView) el.scrollIntoView({ block: 'center' });
  };
})(globalThis.TW || (globalThis.TW = {}));
