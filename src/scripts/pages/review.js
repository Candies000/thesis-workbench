/* 版本快照与导师反馈页 */
(function (TW) {
  'use strict';
  var esc = TW.dom.esc;
  var S = { inited:false, projects:[], pid:'', versions:[], feedback:[], error:'', notice:'', busy:false };
  function rerender(){ if(TW.app.current==='feedback') TW.app.render(); }
  function run(fn){ if(S.busy)return; S.busy=true; S.error=''; rerender(); Promise.resolve().then(fn).catch(function(e){S.error=e.message||String(e);}).then(function(){S.busy=false;rerender();}); }
  function humanTime(value){
    var d=new Date(value); if(isNaN(d.getTime())) return value||'';
    var diff=Math.max(0,Date.now()-d.getTime()), min=Math.floor(diff/60000), hour=Math.floor(min/60), day=Math.floor(hour/24);
    if(min<1)return '刚刚'; if(min<60)return min+'分钟前'; if(hour<24)return hour+'小时前'; if(day<7)return day+'天前';
    return d.getFullYear()+'年'+(d.getMonth()+1)+'月'+d.getDate()+'日 '+String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0');
  }
  function load(){ return TW.api.listProjects().then(function(r){ S.projects=r.items||[]; if(!S.pid&&S.projects.length)S.pid=S.projects[0].id; if(!S.pid)return; return Promise.all([TW.api.listVersions(S.pid),TW.api.listFeedback(S.pid)]).then(function(x){S.versions=x[0].items||[];S.feedback=x[1].items||[];}); }); }
  TW.review=TW.review||{};
  TW.review.init=function(){if(S.inited)return;S.inited=true;run(load);};
  TW.review.select=function(id){S.pid=id;run(load);};
  TW.review.snapshot=function(){if(!S.pid)return;var title=(TW.dom.byId('versionTitle')||{}).value||'';var note=(TW.dom.byId('versionNote')||{}).value||'';run(function(){return TW.api.createVersion(S.pid,{title:title,note:note}).then(function(){S.notice='已保存版本快照';return load();});});};
  TW.review.restore=function(id){if(!confirm('恢复后会覆盖当前论文内容，确定继续吗？'))return;run(function(){return TW.api.restoreVersion(S.pid,id).then(function(){S.notice='已恢复该版本';return load();});});};
  TW.review.deleteVersion=function(id){if(!confirm('确定删除这个版本快照吗？'))return;run(function(){return TW.api.deleteVersion(S.pid,id).then(function(){S.notice='版本快照已删除';return load();});});};
  TW.review.feedback=function(){if(!S.pid)return;var location=(TW.dom.byId('feedbackLocation')||{}).value||'';var c=(TW.dom.byId('feedbackContent')||{}).value||'';if(!c.trim()){S.error='反馈内容不能为空';rerender();return;}run(function(){return TW.api.addFeedback(S.pid,{location:location,content:c,status:'open'}).then(function(){S.notice='已记录导师反馈';return load();});});};
  TW.review.deleteFeedback=function(id){if(!confirm('确定删除这条反馈吗？'))return;run(function(){return TW.api.deleteFeedback(S.pid,id).then(function(){S.notice='反馈已删除';return load();});});};
  function select(){return '<div class="fld"><label>当前论文项目</label><select onchange="TW.review.select(this.value)">'+(S.projects.length?S.projects.map(function(p){return '<option value="'+esc(p.id)+'"'+(p.id===S.pid?' selected':'')+'>'+esc(p.title)+'</option>';}).join(''):'<option>请先创建项目</option>')+'</select></div>';}
  TW.pages.review=function(){
    if(!S.inited)setTimeout(TW.review.init,0);
    var versions=S.versions.length?'<div class="tw" style="margin-top:12px"><table class="tb"><thead><tr><th>版本</th><th>说明</th><th>时间</th><th>操作</th></tr></thead><tbody>'+S.versions.map(function(v){return '<tr><td>'+esc(v.title)+'</td><td>'+esc(v.note||'')+'</td><td title="'+esc(v.created_at)+'">'+esc(humanTime(v.created_at))+'</td><td><button class="btn sm" onclick="TW.review.restore(\''+esc(v.id)+'\')">恢复</button> <button class="btn sm" onclick="TW.review.deleteVersion(\''+esc(v.id)+'\')">删除</button></td></tr>';}).join('')+'</tbody></table></div>':'';
    var feedback=S.feedback.length?'<div class="tw" style="margin-top:12px"><table class="tb"><thead><tr><th>位置</th><th>反馈</th><th>状态</th><th>时间</th><th>操作</th></tr></thead><tbody>'+S.feedback.map(function(v){return '<tr><td>'+esc(v.location||'全文')+'</td><td>'+esc(v.content)+'</td><td>'+esc(v.status)+'</td><td title="'+esc(v.created_at)+'">'+esc(humanTime(v.created_at))+'</td><td><button class="btn sm" onclick="TW.review.deleteFeedback(\''+esc(v.id)+'\')">删除</button></td></tr>';}).join('')+'</tbody></table></div>':'';
    return '<div class="card"><h2>版本与导师反馈</h2><p class="sub">在重要修改前保存快照，记录导师意见并支持回滚。</p>'+(S.error?'<div class="src bad">'+esc(S.error)+'</div>':'')+(S.notice?'<div class="note">'+esc(S.notice)+'</div>':'')+select()+'</div><div class="card"><h3>保存版本快照</h3><div class="grid g2"><div class="fld"><label>版本名称</label><input id="versionTitle" placeholder="例如：导师一审后"></div><div class="fld"><label>说明</label><input id="versionNote" placeholder="本次修改了哪些内容"></div></div><button class="btn pri" onclick="TW.review.snapshot()">保存当前版本</button>'+versions+'</div><div class="card"><h3>导师反馈</h3><div class="grid g2"><div class="fld"><label>位置</label><input id="feedbackLocation" placeholder="第3章 3.2节 / 摘要"></div><div class="fld"><label>反馈内容</label><textarea id="feedbackContent" rows="3" placeholder="需要修改的具体意见"></textarea></div></div><button class="btn pri" onclick="TW.review.feedback()">记录反馈</button>'+feedback+'</div>';
  };
})(globalThis.TW || (globalThis.TW = {}));
