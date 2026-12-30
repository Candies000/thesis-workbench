/* ==========================================================================
   总览看板页
   ========================================================================== */

(function (TW) {
  'use strict';

  var esc = TW.dom.esc;
  var P = TW.pages;

  function optionsHtml(list, cur) {
    return list.map(function (o) {
      return '<option' + (cur === o ? ' selected' : '') + '>' + esc(o || '请选择') + '</option>';
    }).join('');
  }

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
    var o = TW.data.options;
    return '<div class="grid g2">' +
      '<div class="fld"><label>论文题目（≤25字，无副标题、无标点）</label>' +
        '<input value="' + esc(TW.store.info('title')) +
          '" oninput="TW.pages.infoInput(\'title\',this.value)" ' +
          'placeholder="例如：生成式AI对电商直播转化率的影响研究">' +
        '<div class="hint" id="titleHint"></div></div>' +
      '<div class="fld"><label>指导教师</label>' +
        '<input value="' + esc(TW.store.info('teacher')) +
          '" oninput="TW.store.setInfo(\'teacher\',this.value)"></div>' +
      '<div class="fld"><label>姓名 / 学号</label>' +
        '<input value="' + esc(TW.store.info('me')) +
          '" oninput="TW.store.setInfo(\'me\',this.value)" placeholder="张南 / 学号"></div>' +
      '<div class="fld"><label>班级 / 专业</label>' +
        '<input value="' + esc(TW.store.info('cls') || '电子商务') +
          '" oninput="TW.store.setInfo(\'cls\',this.value)"></div>' +
      '<div class="fld"><label>选题类型</label>' +
        '<select onchange="TW.store.setInfo(\'type\',this.value)">' +
          optionsHtml(o.type, TW.store.info('type')) + '</select></div>' +
      '<div class="fld"><label>选题来源</label>' +
        '<select onchange="TW.store.setInfo(\'src\',this.value)">' +
          optionsHtml(o.src, TW.store.info('src')) + '</select></div>' +
      '</div>' +
      '<div class="fld"><label>论文框架（章节标题，用于自查与提示词）</label>' +
        '<textarea oninput="TW.store.setInfo(\'outline\',this.value)" ' +
          'placeholder="第1章 绪论&#10;第2章 相关概念与理论基础&#10;第3章 研究设计&#10;' +
          '第4章 实证分析&#10;第5章 结论与建议">' +
          esc(TW.store.info('outline')) + '</textarea></div>';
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

  function titleHealth() {
    var title = (TW.store.info('title') || '').trim();
    if (!title) return { ok: false, label: '尚未填写论文题目', action: 'overview' };
    var bad = /[，。、；：？！“”‘’（）《》—\-·,.;:?!()\[\]\/\\~～]/.test(title);
    var tooLong = Array.from(title).length > TW.config.goal.titleMaxLen;
    if (bad || tooLong) return { ok: false, label: '论文题目需要调整格式', action: 'overview' };
    return { ok: true, label: '论文题目符合基础格式', action: 'overview' };
  }

  function healthChecks() {
    var outline = (TW.store.info('outline') || '').trim();
    var checks = [titleHealth()];
    checks.push(outline ? { ok: true, label: '论文框架已建立', action: 'overview' } :
      { ok: false, label: '还没有建立论文框架', action: 'overview' });
    checks.push(TW.store.info('teacher') ? { ok: true, label: '指导教师信息已填写', action: 'overview' } :
      { ok: false, label: '还没有填写指导教师', action: 'overview' });
    var researchDone = TW.progress.stage('review').done > 0 || TW.progress.stage('proposal').done > 0;
    checks.push(researchDone ? { ok: true, label: '开题相关任务已开始', action: 'proposal' } :
      { ok: false, label: '建议先完成选题与开题任务', action: 'proposal' });
    var refsDone = TW.progress.stage('review').done > 1;
    checks.push(refsDone ? { ok: true, label: '文献综述任务已开始', action: 'references' } :
      { ok: false, label: '建议先建立文献库并开始综述', action: 'references' });
    return checks;
  }

  function healthHtml() {
    var checks = healthChecks();
    var good = checks.filter(function (x) { return x.ok; }).length;
    return '<div class="card status-center"><h3>论文健康度 <span class="tag ' +
      (good === checks.length ? 'ok' : 'warn') + '">' + good + ' / ' + checks.length + ' 项基础检查通过</span></h3>' +
      '<p class="sub">这是论文项目的快速体检结果，具体内容仍需在研究设计、文献库和合规检查中继续核对。</p>' +
      '<div class="health-list">' + checks.map(function (x) {
        return '<div class="health-item ' + (x.ok ? 'ok' : 'warn') + '"><span>' + (x.ok ? '✓' : '！') +
          '</span><span>' + esc(x.label) + '</span>' + (x.ok ? '' :
            '<button class="btn sm" onclick="TW.app.go(\'' + x.action + '\')">去处理</button>') + '</div>';
      }).join('') + '</div></div>';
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
        '<p class="sub">六个环节的规则全部来自教务处与经管学院官网公开文件，每条都标注了出处。</p>' +
        '<div class="note"><b>怎么用：</b>① 先在下方填好论文题目与框架 → ' +
          '② 按 ①～⑥ 顺序推进，每个环节先下载模板、再对照任务清单勾选 → ' +
          '③ 关键指标填数字会自动判定达标与否 → ' +
          '④ 写完段落用「文本自查工具」查格式硬伤 → ' +
          '⑤ 定稿前用「最终修订」逐项核对。' +
          '勾选状态存在本机浏览器，换电脑前记得右上角「导出进度」。</div>' +
        '<div class="grid g3">' + stageCards() + '</div>' +
      '</div>' + nextActionHtml() + healthHtml() +

      '<div class="card"><h3>论文基本信息</h3>' +
        '<p class="sub">填一次，后续在提示词里自动引用。</p>' +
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
