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
      '</div>' +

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
