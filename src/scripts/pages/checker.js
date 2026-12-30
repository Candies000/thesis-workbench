/* ==========================================================================
   文本自查工具页
   --------------------------------------------------------------------------
   渲染表单与结果；判定逻辑全部在 checker/ 目录，页面只做取数与展示。
   ========================================================================== */

(function (TW) {
  'use strict';

  var esc = TW.dom.esc;
  var S = TW.data.sources;

  var DEMO_TITLE = '生成式AI在电商直播中的应用研究——以某平台为例';
  var DEMO_TEXT = [
    '随着人工智能技术的不断发展，生成式AI在电商领域的应用具有重要意义[1]。首先、我们要认识到，AI 客服的响应速度比人工快 3-5 倍；其次、它的成本更低。众所周知，这是一个显而易见的优势。',
    '',
    '如图1所示，直播间的转化率从 12% 提升到 18%，提升了 6%。见表 1，样本量为 3 000 000 条。相关研究指出[2,3]，这一结论与文献[4]的发现一致。综上所述，生成式AI不仅改变了电商的交互方式而且重塑了供应链结构，值得注意的是，这种影响是深远的。总而言之，本文的研究具有重要意义，为后续研究提供了新的思路。在数字化转型背景下，企业应当重视这一趋势。',
    '',
    '关键词：生成式AI 电商 直播'
  ].join('\n');

  function typeRadios() {
    return Object.keys(TW.checker.types).map(function (k, i) {
      return '<label><input type="radio" name="cktype" value="' + k + '"' +
        (i === 0 ? ' checked' : '') + ' onchange="TW.pages.runCheck()"> ' +
        esc(TW.checker.types[k].label) + '</label>';
    }).join('');
  }

  function bottomLines() {
    return '' +
      '<div class="src bad">本工具<b>无法</b>测算文字复制比。全文总相似比只能在维普毕业论文（设计）' +
        '管理系统（' + esc(TW.config.officialSites.vgms) + '）检测，判定标准是 &lt;30% 通过、' +
        '&lt;15% 可申报优秀。<span class="from">—— ' + esc(S.q25) + '</span></div>' +
      '<div class="src bad">降重的正确做法是重构表达与论证逻辑、增加原创内容，' +
        '不是同义词替换或打乱语序。同义词替换式“伪降重”在语义层面依然会被识别。' +
        '<span class="from">—— ' + esc(S.advice) + '</span></div>' +
      '<div class="src bad">不得抄袭、伪造、篡改、代写、买卖毕业设计（论文）。' +
        '存在学术不端行为者，可不予授予或撤销学位。' +
        '<span class="from">—— ' + esc(S.q25) + ' / ' + esc(S.degree) + '</span></div>';
  }

  TW.pages.checker = function () {
    return '' +
      '<div class="card">' +
        '<h2>文本自查工具 <span class="tag pri">本地运行，不上传</span></h2>' +
        '<p class="sub">粘贴论文段落或全文，自动检查 2022 撰写规范里的标点、引用、图表编号、' +
          '摘要、字数等硬规则。<b>本工具不能替代学校查重</b>——相似比只能在维普系统里测。</p>' +
        '<div class="chk">' +
          '<div class="row"><span class="tag gray">检查类型</span>' + typeRadios() +
            '<span class="tag gray" style="margin-left:12px">目标字数</span>' +
            '<input type="number" id="ckTarget" value="' + TW.config.goal.fullWords + '" ' +
              'oninput="TW.pages.runCheck()">' +
          '</div>' +
          '<div class="fld"><label>论文题目（可选，检查是否合规）</label>' +
            '<input id="ckTitle" oninput="TW.pages.runCheck()" ' +
              'placeholder="≤25字，无副标题、无标点"></div>' +
          '<div class="fld"><label>待检查文本</label>' +
            '<textarea id="ckText" oninput="TW.pages.runCheck()" ' +
              'placeholder="把段落或全文粘贴到这里。段落之间空一行，检查效果更好。"></textarea></div>' +
          '<div class="row">' +
            '<button class="btn pri" onclick="TW.pages.runCheck()">开始检查</button>' +
            '<button class="btn" onclick="TW.pages.clearCheck()">清空</button>' +
            '<button class="btn" onclick="TW.pages.fillDemo()">填入示例</button>' +
            '<button class="btn" onclick="TW.pages.loadOutline()">载入我的论文框架</button>' +
          '</div>' +
          '<div class="res" id="ckRes"></div>' +
        '</div>' +
      '</div>' +
      '<div class="card"><h3>关于降重的三条底线</h3>' + bottomLines() + '</div>';
  };

  /** 从表单取值、跑引擎、渲染结果 */
  TW.pages.runCheck = function () {
    var res = TW.dom.byId('ckRes');
    if (!res) return;

    var text = TW.dom.byId('ckText').value;
    var title = TW.dom.byId('ckTitle').value;
    var radio = document.querySelector('input[name=cktype]:checked');
    var type = radio ? radio.value : 'body';
    var target = parseFloat(TW.dom.byId('ckTarget').value) || TW.config.goal.fullWords;

    if (!text.trim() && !title.trim()) { res.innerHTML = ''; return; }

    var out = TW.checker.run({ title: title, text: text, type: type, target: target });
    var s = out.stats;

    var html = '<div class="stat">' +
      '<span>中文字符 <b>' + s.cjk + '</b></span>' +
      '<span>英文单词 <b>' + s.words + '</b></span>' +
      '<span>段落 <b>' + s.paragraphs + '</b></span>' +
      '<span>行 <b>' + s.lines + '</b></span>' +
      '<span>严重问题 <b style="color:' + (s.bad ? 'var(--bad)' : 'var(--ok)') + '">' +
        s.bad + '</b></span>' +
      '<span>提示 <b style="color:' + (s.warn ? 'var(--warn)' : 'var(--ok)') + '">' +
        s.warn + '</b></span>' +
      '</div>';

    if (!out.hits.length) {
      html += '<div class="res"><div class="r ok"><div class="bd"><b>✓ 未发现规则问题</b>' +
        '<div class="ex" style="font-family:inherit">本工具只覆盖格式与语言层面的可判定规则。' +
        '学术质量、论证严密性、相似比仍需导师审阅与系统检测。</div></div></div></div>';
    } else {
      html += '<div class="res">' + out.hits.map(function (h) {
        return '<div class="r ' + h.lv + '"><span class="tag ' + h.lv + '">' +
          (h.lv === 'bad' ? '严重' : '提示') + '</span><div class="bd"><b>' + esc(h.t) + '</b>' +
          '<div class="ex" style="font-family:inherit">' + esc(h.msg) + '</div></div></div>';
      }).join('') + '</div>';
    }

    res.innerHTML = html;
  };

  TW.pages.clearCheck = function () {
    TW.dom.byId('ckText').value = '';
    TW.dom.byId('ckTitle').value = '';
    TW.pages.runCheck();
  };

  TW.pages.fillDemo = function () {
    TW.dom.byId('ckTitle').value = DEMO_TITLE;
    TW.dom.byId('ckText').value = DEMO_TEXT;
    TW.pages.runCheck();
  };

  TW.pages.loadOutline = function () {
    var o = TW.store.info('outline');
    if (!o) { TW.dom.toast('请先在“总览看板”填写论文框架'); return; }
    TW.dom.byId('ckText').value = o;
    TW.pages.runCheck();
  };
})(globalThis.TW || (globalThis.TW = {}));
