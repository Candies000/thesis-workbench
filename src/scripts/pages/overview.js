/* ==========================================================================
   总览看板页
   ========================================================================== */

(function (TW) {
  'use strict';

  var esc = TW.dom.esc;
  function stageCards() {
    return TW.data.stages.map(function (s) {
      var p = TW.progress.stage(s.id);
      return '<div class="metric" style="cursor:pointer" onclick="TW.app.go(\'' + s.id + '\')">' +
        '<div class="k">' + s.ico + ' ' + esc(s.name) + '</div>' +
        '<div style="font-size:20px;font-weight:700;margin:2px 0 7px;' +
          'font-variant-numeric:tabular-nums">' + p.pct + '%</div>' +
        '<div class="bar' + (p.pct === 100 ? ' ok' : '') + '"><i style="width:' + p.pct + '%"></i></div>' +
        '<div class="st" style="color:var(--tx3)">' + p.done + ' / ' + p.tot + ' 项</div></div>';
    }).join('');
  }

  function infoForm() {
    return '<div class="grid g2">' +
      '<div class="fld"><label>论文题目（≤25字，无副标题、无标点）</label>' +
        '<input value="' + esc(TW.store.info('title')) +
          '" oninput="TW.pages.infoInput(\'title\',this.value)" ' +
          'placeholder="例如：生成式AI对电商直播转化率的影响研究">' +
        '<div class="hint" id="titleHint"></div></div>' +
      '<div class="fld"><label>论文框架</label>' +
        '<textarea rows="4" oninput="TW.store.setInfo(\'outline\',this.value)" ' +
          'placeholder="第1章 绪论&#10;第2章 理论基础&#10;第3章 研究设计&#10;第4章 实证分析&#10;第5章 结论与建议">' +
          esc(TW.store.info('outline')) + '</textarea></div>' +
      '</div>' +
      '<div class="hint">项目资料和个人信息可在「项目管理」中统一维护。</div>';
  }

  function asksHtml() {
    return '<ul class="ck">' + TW.data.asks.map(function (x, i) {
      var id = 'ask-' + i;
      return '<li class="' + (TW.store.isCk(id) ? 'done' : '') + '">' +
        '<input type="checkbox" data-id="' + id + '" data-ask="1"' +
          (TW.store.isCk(id) ? ' checked' : '') + '>' +
        '<span class="t">' + esc(x[0]) + '<small>' + esc(x[1]) + '</small></span></li>';
    }).join('') + '</ul>';
  }

  function quickRefHtml() {
    return '<div class="tw"><table class="tb"><tr><th>项目</th><th>要求</th><th>出处</th></tr>' +
      TW.data.quickRef.map(function (r) {
        return '<tr><td>' + esc(r[0]) + '</td><td>' + esc(r[1]) + '</td><td>' + esc(r[2]) + '</td></tr>';
      }).join('') + '</table></div>';
  }

  function nextActionHtml() {
    var t = TW.store.info('title');
    var outline = TW.store.info('outline');
    var first = TW.data.stages.filter(function (s) {
      return TW.progress.stage(s.id).done < TW.progress.stage(s.id).tot;
    })[0];
    var action = !t ? ['先填写论文题目、指导教师和基本信息', 'overview'] :
      !outline ? ['建立论文框架，再开始后续写作', 'overview'] :
      first ? ['继续完成「' + first.name + '」中的待办事项', first.id] :
      ['进入论文合规总检查，准备定稿', 'compliance'];
    return '<div class="card next-action"><h3>下一步建议</h3><div class="next-action-body"><div>' +
      esc(action[0]) + '</div><button class="btn pri" onclick="TW.app.go(\'' + action[1] + '\')">立即进入</button></div></div>';
  }

  TW.pages.overview = function () {
    var t = TW.progress.total();
    return '' +
      '<div class="card">' +
        '<h2>总览看板 <span class="tag pri">总进度 ' + t.pct + '%</span></h2>' +
        '<p class="sub">从项目管理进入完整工作台，从这里快速查看六个论文环节的推进情况。</p>' +
        '<div class="grid g3">' + stageCards() + '</div>' +
      '</div>' + nextActionHtml() +

      '<div class="card"><h3>论文写作入口</h3>' +
        '<p class="sub">只保留写作所需的题目和框架，个人信息请在项目管理中维护。</p>' +
        infoForm() +
      '</div>' +

      '<div class="card">' +
        '<h3>必须向导师/学院确认的 ' + TW.data.asks.length + ' 件事</h3>' +
        '<p class="sub">这几项学校公开文件没有给答案，直接影响你的工作量。</p>' +
        asksHtml() +
      '</div>' +

      '<div class="card"><h3>硬指标速查</h3>' + quickRefHtml() + '</div>';
  };

  /** 题目输入回调：写入并即时判定合规性 */
  TW.pages.infoInput = function (k, v) {
    TW.store.setInfo(k, v);
    if (k === 'title') TW.pages.judgeTitle();
  };

  TW.pages.judgeTitle = function () {
    var el = TW.dom.byId('titleHint');
    if (!el) return;
    var t = (TW.store.info('title') || '').trim();
    if (!t) { el.textContent = '未填写'; el.className = 'hint'; return; }

    var n = Array.from(t).length;
    var max = TW.config.goal.titleMaxLen;
    var bad = /[，。、；：？！“”‘’（）《》—\-·,.;:?!()\[\]\/\\~～]/.test(t);
    var msg = n + ' 字';
    var cls = 'ok';

    if (n > max) { msg += ' · 超出 ' + (n - max) + ' 字'; cls = 'bad'; }
    else if (bad) { msg += ' · 含副标题或标点，不合规'; cls = 'bad'; }
    else { msg += ' · 合规'; }

    el.textContent = msg;
    el.className = 'hint ' + cls;
  };
})(globalThis.TW || (globalThis.TW = {}));
