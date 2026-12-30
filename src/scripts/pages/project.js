/* 论文项目管理中心 */
(function (TW) {
  'use strict';
  var esc = TW.dom.esc;
  var milestones = [
    ['topic', '选题与任务书', '确认题目、导师和任务书'],
    ['proposal', '开题材料', '完成开题报告、文献综述和外文翻译'],
    ['design', '研究设计与数据', '确定变量、样本、方法并整理真实数据'],
    ['draft', '论文初稿与中期', '完成章节初稿并按导师反馈修改'],
    ['final', '查重与定稿', '完成合规检查、格式校对和最终导出'],
    ['defense', '答辩与归档', '准备答辩材料并完成归档']
  ];

  function set(k, v) { TW.store.setProject(k, v); }
  function val(k) { var e = TW.dom.byId('pm-' + k); return e ? e.value : ''; }
  function humanTime(v) {
    var d = new Date(v); if (isNaN(d.getTime())) return v || '';
    var diff = Math.max(0, Date.now() - d.getTime()), min = Math.floor(diff / 60000);
    if (min < 1) return '刚刚'; if (min < 60) return min + '分钟前';
    var hour = Math.floor(min / 60); if (hour < 24) return hour + '小时前';
    return (d.getMonth() + 1) + '月' + d.getDate() + '日';
  }
  function saveProject() {
    ['name', 'student', 'teacher', 'deadline', 'target'].forEach(function (k) { set(k, val(k)); });
    TW.store.addActivity('project', '更新了论文项目基本信息');
    TW.dom.toast('项目资料已保存');
    TW.app.render();
  }
  function changeMilestone(id, value) {
    TW.store.setMilestone(id, value);
    TW.store.addActivity('milestone', '更新了里程碑“' + (milestones.filter(function (x) { return x[0] === id; })[0] || ['', id])[1] + '”状态');
    TW.app.render();
  }
  function milestoneHtml() {
    return '<div class="pm-milestones">' + milestones.map(function (m) {
      var status = TW.store.milestone(m[0]);
      return '<div class="pm-milestone ' + status + '"><div class="pm-ms-head"><div><b>' + esc(m[1]) + '</b><small>' + esc(m[2]) + '</small></div>' +
        '<select onchange="TW.project.changeMilestone(\'' + m[0] + '\',this.value)"><option value="todo"' + (status === 'todo' ? ' selected' : '') + '>未开始</option><option value="doing"' + (status === 'doing' ? ' selected' : '') + '>进行中</option><option value="done"' + (status === 'done' ? ' selected' : '') + '>已完成</option></select></div></div>';
    }).join('') + '</div>';
  }
  function taskHtml() {
    var first = TW.data.stages.map(function (s) {
      var p = TW.progress.stage(s.id);
      return { stage: s, p: p };
    }).filter(function (x) { return x.p.done < x.p.tot; }).slice(0, 4);
    if (!first.length) return '<div class="note">流程清单已全部完成，可以进入最终合规检查。</div>';
    return '<div class="pm-task-list">' + first.map(function (x) {
      return '<div class="pm-task"><div><b>' + esc(x.stage.name) + '</b><small>已完成 ' + x.p.done + ' / ' + x.p.tot + ' 项</small></div><button class="btn sm" onclick="TW.app.go(\'' + x.stage.id + '\')">继续处理</button></div>';
    }).join('') + '</div>';
  }
  function healthHtml() {
    var title = TW.store.info('title');
    var outline = TW.store.info('outline');
    var missing = [];
    if (!title) missing.push('论文题目');
    if (!outline) missing.push('论文框架');
    if (!TW.store.info('teacher')) missing.push('指导教师');
    var total = TW.progress.total();
    return '<div class="pm-health"><div><b>论文基础健康度</b><small>' + (missing.length ? '还缺少：' + esc(missing.join('、')) : '基本资料已完善') + '</small></div><strong>' + total.pct + '%</strong></div>';
  }
  function activityHtml() {
    var rows = TW.store.activity().slice(0, 6);
    if (!rows.length) return '<div class="note">还没有项目操作记录。</div>';
    return '<div class="pm-activity">' + rows.map(function (x) { return '<div><span>' + esc(humanTime(x.at)) + '</span>' + esc(x.text) + '</div>'; }).join('') + '</div>';
  }
  TW.project = TW.project || {};
  TW.project.changeMilestone = changeMilestone;
  TW.pages.project = function () {
    return '<div class="card"><h2>论文项目管理 <span class="tag pri">本地工作区</span></h2><p class="sub">统一管理论文资料、里程碑、任务、风险和操作记录。细节工作仍可从左侧进入对应工作区。</p>' + healthHtml() + '</div>' +
      '<div class="grid g2"><div class="card"><h3>项目基本资料</h3><div class="fld"><label>项目名称</label><input id="pm-name" value="' + esc(TW.store.project('name') || TW.store.info('title')) + '" placeholder="例如：AI 客服拟人化程度与售后满意度研究"></div><div class="grid g2"><div class="fld"><label>学生</label><input id="pm-student" value="' + esc(TW.store.project('student') || TW.store.info('me')) + '"></div><div class="fld"><label>指导教师</label><input id="pm-teacher" value="' + esc(TW.store.project('teacher') || TW.store.info('teacher')) + '"></div><div class="fld"><label>计划答辩日期</label><input id="pm-deadline" type="date" value="' + esc(TW.store.project('deadline')) + '"></div><div class="fld"><label>目标字数</label><input id="pm-target" type="number" value="' + esc(TW.store.project('target') || '12000') + '"></div></div><button class="btn pri" onclick="TW.project.saveProject()">保存项目资料</button></div>' +
      '<div class="card"><h3>当前任务队列</h3><p class="sub">系统按流程进度列出最需要优先处理的环节。</p>' + taskHtml() + '<div style="margin-top:10px"><button class="btn" onclick="TW.app.go(\'aiwrite\')">进入 AI 写作</button> <button class="btn" onclick="TW.app.go(\'research\')">进入研究设计</button></div></div></div>' +
      '<div class="card"><h3>论文里程碑</h3><p class="sub">里程碑状态保存在本机，可按实际进展手动更新。</p>' + milestoneHtml() + '</div>' +
      '<div class="grid g2"><div class="card"><h3>关键风险</h3><p class="sub">来自学校规范和当前项目状态的提醒。</p><div class="pm-risks">' + TW.data.timelineRisks.slice(0, 4).map(function (r) { return '<div class="' + esc(r[2]) + '">' + esc(r[0]) + '</div>'; }).join('') + '</div><button class="btn sm" onclick="TW.app.go(\'compliance\')">打开合规检查</button></div><div class="card"><h3>最近操作</h3><p class="sub">记录项目资料和里程碑变更。</p>' + activityHtml() + '</div></div>';
  };
  TW.project.saveProject = saveProject;
})(globalThis.TW || (globalThis.TW = {}));
