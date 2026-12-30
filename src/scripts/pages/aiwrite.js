/* ==========================================================================
   AI 写作页
   --------------------------------------------------------------------------
   对接 server/ 提供的 AI 写作服务，覆盖完整链路：

     题目 + 大纲  →  思考模型规划章节  →  写作模型逐章写正文
     →  自动润色 + 中英文摘要  →  同时导出 Word 与 LaTeX

   三条与 AIWrite 一致的关键能力：
   - 断点续写：已有草稿的章自动跳过，中断后重跑只补没写的
   - 单章重跑：指定某一章强制重写
   - 跳过润色：final 直接取草稿

   服务没启动时页面不会白屏，而是给出可照做的启动指引。

   渲染约定：与全站一致，整页重渲染；表单输入先同步进 S.form，
   因此重渲染不会丢用户正在写的内容。
   ========================================================================== */

(function (TW) {
  'use strict';

  var esc = TW.dom.esc;
  var PID_KEY = 'nciae_ai_pid';
  var EDITOR_KEY = 'nciae_ai_editor_state';

  var S = {
    inited: false,
    status: 'unknown',        // unknown | online | offline
    health: null,
    modelConfig: { thinking: {}, writing: {} },
    error: '',
    busy: '',                 // 正在执行的操作说明，空串表示空闲
    projects: [],
    pid: '',
    project: null,
    log: [],                  // 操作日志（最近 30 条）
    form: { title: '', outline: '', keywords: '', targetWords: 12000 },
    outlineDirty: false,
    editorOpen: {},
    editorDrafts: {},
    compare: null,
    liveProgress: null,
    progressTimer: null
  };

  /* ---------------- 工具 ---------------- */

  function log(msg, kind) {
    S.log.unshift({ t: nowLabel(), msg: msg, kind: kind || 'info' });
    if (S.log.length > 30) S.log.length = 30;
  }

  function nowLabel() {
    var d = new Date();
    return String(d.getHours()).padStart(2, '0') + ':' +
      String(d.getMinutes()).padStart(2, '0') + ':' +
      String(d.getSeconds()).padStart(2, '0');
  }

  function rerender() {
    if (TW.app.current === 'aiwrite') TW.app.render();
  }

  function savePid() {
    try {
      if (S.pid) globalThis.localStorage.setItem(PID_KEY, S.pid);
      else globalThis.localStorage.removeItem(PID_KEY);
    } catch (e) { /* 忽略 */ }
  }

  function loadPid() {
    try { return globalThis.localStorage.getItem(PID_KEY) || ''; } catch (e) { return ''; }
  }

  function loadEditorState() {
    try {
      var raw = globalThis.localStorage.getItem(EDITOR_KEY);
      var all = raw ? JSON.parse(raw) : {};
      return all[S.pid] || { open: {}, drafts: {} };
    } catch (e) { return { open: {}, drafts: {} }; }
  }

  function saveEditorState() {
    if (!S.pid) return;
    try {
      var raw = globalThis.localStorage.getItem(EDITOR_KEY);
      var all = raw ? JSON.parse(raw) : {};
      all[S.pid] = { open: S.editorOpen, drafts: S.editorDrafts };
      globalThis.localStorage.setItem(EDITOR_KEY, JSON.stringify(all));
    } catch (e) { /* ignore storage failures */ }
  }

  function restoreEditorState() {
    var state = loadEditorState();
    S.editorOpen = state.open || {};
    S.editorDrafts = state.drafts || {};
  }

  /** 统一的异步动作包装：置 busy、捕获错误、写日志、重渲染 */
  function pollProgress(jobId) {
    if (!jobId || !S.pid) return;
    if (S.progressTimer) clearInterval(S.progressTimer);
    S.progressTimer = setInterval(function () {
      TW.api.progress(S.pid, jobId).then(function (p) { S.liveProgress = p; rerender(); }).catch(function () {});
    }, 700);
  }
  function stopProgress() { if (S.progressTimer) clearInterval(S.progressTimer); S.progressTimer = null; }
  function newJobId() { return 'job_' + Date.now() + '_' + Math.random().toString(16).slice(2); }
  function run(label, fn, jobId) {
    if (S.busy) { TW.dom.toast('正在执行：' + S.busy); return Promise.resolve(); }
    S.busy = label; S.error = ''; S.liveProgress = jobId ? { phase: '准备连接服务', current: 0, total: 1, status: 'running' } : null;
    if (jobId) pollProgress(jobId); rerender();
    return Promise.resolve().then(fn).then(function (res) { stopProgress(); S.busy = ''; S.liveProgress = null; rerender(); return res; }).catch(function (err) {
      stopProgress(); S.busy = ''; var msg = (err && err.message) ? err.message : String(err);
      if (err && err.offline) S.status = 'offline'; S.error = msg; log(label + '失败：' + msg, 'bad'); rerender();
    });
  }

  function applyProject(p) {
    S.project = p;
    S.pid = p ? p.id : '';
    savePid();
    if (p) {
      S.form.title = p.title;
      S.form.outline = p.outline_text || '';
      S.form.keywords = (p.keywords || []).join('　');
      S.form.targetWords = p.target_words || 12000;
      S.outlineDirty = false;
      restoreEditorState();
    } else {
      S.editorOpen = {};
      S.editorDrafts = {};
    }
  }

  /** 把当前 textarea 的值同步进 S.form（任何动作前都要先调） */
  function syncForm() {
    var t = TW.dom.byId('aiTitle');
    var o = TW.dom.byId('aiOutline');
    var k = TW.dom.byId('aiKeywords');
    var w = TW.dom.byId('aiWords');
    if (t) S.form.title = t.value;
    if (o) S.form.outline = o.value;
    if (k) S.form.keywords = k.value;
    if (w) S.form.targetWords = parseInt(w.value, 10) || 12000;
  }

  function parseKeywords(text) {
    return String(text).split(/[\s,，、；;　]+/)
      .map(function (s) { return s.trim(); })
      .filter(Boolean)
      .slice(0, 5);
  }

  function chapters(p) {
    if (!p || !p.sections) return [];
    return p.sections.filter(function (s) {
      return s.level === 1 && !isSpecial(s.title);
    });
  }

  var SPECIAL = ['摘要', 'abstract', '参考文献', 'references', '致谢',
    'acknowledg', '附录', 'appendix', '目录'];

  function isSpecial(title) {
    var t = String(title || '').toLowerCase();
    return SPECIAL.some(function (k) { return t.indexOf(k) >= 0; });
  }

  /* ---------------- 动作 ---------------- */

  /** 首次进入页面：探测服务 + 拉项目列表 + 恢复上次打开的项目 */
  TW.ai = TW.ai || {};

  TW.ai.init = function () {
    if (S.inited) return;
    S.inited = true;
    TW.ai.check(true);
  };

  TW.ai.check = function (withList) {
    return run('检测 AI 写作服务', function () {
      return TW.api.health().then(function (h) {
        S.status = 'online';
        S.health = h;
        S.modelConfig = { thinking: h.thinking || {}, writing: h.writing || {} };
        log('服务在线：思考模型 ' + h.thinking.model + ' / 写作模型 ' + h.writing.model);
        if (withList) return TW.ai._loadList();
      });
    });
  };

  TW.ai._loadList = function () {
    return TW.api.listProjects().then(function (r) {
      S.projects = r.items || [];
      var saved = loadPid();
      var hit = S.projects.filter(function (x) { return x.id === saved; })[0];
      if (hit) return TW.ai._open(hit.id);
      if (S.projects.length) return TW.ai._open(S.projects[0].id);
      applyProject(null);
    });
  };

  TW.ai._open = function (id) {
    return TW.api.getProject(id).then(function (p) {
      applyProject(p);
      log('已打开项目：' + p.title);
    });
  };

  TW.ai.open = function (id) {
    if (!id) {
      applyProject(null);
      S.form = { title: '', outline: '', keywords: '', targetWords: 12000 };
      S.outlineDirty = false;
      S.error = '';
      rerender();
      return Promise.resolve();
    }
    return run('打开项目', function () { return TW.ai._open(id); });
  };

  TW.ai.startNew = function () {
    applyProject(null);
    S.form = { title: '', outline: '', keywords: '', targetWords: 12000 };
    S.outlineDirty = false;
    S.error = '';
    rerender();
  };

  TW.ai.remove = function (id) {
    if (!globalThis.confirm('确定删除这个项目？已写好的正文会一并删除，无法恢复。')) return;
    return run('删除项目', function () {
      return TW.api.deleteProject(id).then(function () {
        log('已删除项目', 'warn');
        if (S.pid === id) applyProject(null);
        return TW.ai._loadList();
      });
    });
  };

  TW.ai.newProject = function () {
    syncForm();
    if (!S.form.title.trim()) { TW.dom.toast('请先填写论文题目'); return; }
    return run('新建项目', function () {
      return TW.api.createProject({
        title: S.form.title.trim(),
        outline: S.form.outline,
        keywords: parseKeywords(S.form.keywords),
        target_words: S.form.targetWords
      }).then(function (p) {
        applyProject(p);
        log('已创建项目：' + p.title);
        return TW.api.listProjects().then(function (r) { S.projects = r.items || []; });
      });
    });
  };

  TW.ai.saveMeta = function () {
    syncForm();
    if (!S.pid) { TW.dom.toast('请先新建或打开一个项目'); return; }
    return run('保存题目与关键词', function () {
      return TW.api.updateProject(S.pid, {
        title: S.form.title.trim(),
        keywords: parseKeywords(S.form.keywords),
        target_words: S.form.targetWords
      }).then(function (p) {
        applyProject(p);
        log('已保存题目与关键词');
      });
    });
  };

  TW.ai.saveChapter = function (chapterId) {
    if (!S.pid) { TW.dom.toast('请先新建或打开一个项目'); return; }
    var el = TW.dom.byId('chapterContent-' + chapterId);
    if (!el) { TW.dom.toast('找不到章节编辑框'); return; }
    S.editorDrafts[chapterId] = el.value;
    saveEditorState();
    return run('保存章节正文', function () {
      return TW.api.saveChapter(S.pid, chapterId, el.value, 'draft').then(function (p) {
        applyProject(p);
        delete S.editorDrafts[chapterId];
        saveEditorState();
        log('已保存章节正文：' + chapterId);
      });
    });
  };

  function lineDiff(left, right, side) {
    var a = String(left || '').split('\n'), b = String(right || '').split('\n');
    var out = [], i = 0, j = 0;
    while (i < a.length || j < b.length) {
      if (i < a.length && j < b.length && a[i] === b[j]) {
        out.push('<div class="diff-same">' + esc((side === 'right' ? b[j] : a[i]) || ' ') + '</div>'); i++; j++;
      } else if (i < a.length && (j >= b.length || a[i + 1] === b[j])) {
        if (side !== 'right') out.push('<div class="diff-del">− ' + esc(a[i] || ' ') + '</div>'); i++;
      } else if (j < b.length) {
        if (side !== 'left') out.push('<div class="diff-add">＋ ' + esc(b[j] || ' ') + '</div>'); j++;
      }
    }
    return out.join('');
  }

  TW.ai.showDiff = function (chapterId, mode) {
    if (!S.pid) return;
    return TW.api.chapterHistory(S.pid, chapterId).then(function (r) {
      var items = r.items || [], left, right;
      if (mode === 'polish') {
        for (var i = items.length - 1; i >= 1; i--) {
          if (items[i - 1].label === '润色前' && items[i].label === '润色后') { left = items[i - 1]; right = items[i]; break; }
        }
      } else if (items.length >= 2) {
        left = items[items.length - 2]; right = items[items.length - 1];
      }
      if (!left || !right) { TW.dom.toast(mode === 'polish' ? '暂时没有可比较的润色前后版本' : '至少需要保存两版正文'); return; }
      S.compare = { chapterId: chapterId, title: mode === 'polish' ? 'AI 润色前后变化' : '两版正文差异', left: left, right: right };
      rerender();
    }).catch(function (e) { S.error = e.message || String(e); rerender(); });
  };

  TW.ai.closeDiff = function () { S.compare = null; rerender(); };

  TW.ai.saveOutline = function () {
    syncForm();
    if (!S.pid) { TW.dom.toast('请先新建或打开一个项目'); return; }
    return run('保存大纲', function () {
      return TW.api.saveOutline(S.pid, S.form.outline).then(function (p) {
        applyProject(p);
        log('大纲已保存，共 ' + chapters(p).length + ' 章');
      });
    });
  };

  TW.ai.plan = function () {
    if (!S.pid) { TW.dom.toast('请先新建或打开一个项目'); return; }
    syncForm();
    var jobId = newJobId();
    var go = function () {
      return run('思考模型规划章节（可能需要十几秒）', function () {
        return TW.api.plan(S.pid, jobId).then(function (p) {
          applyProject(p);
          var ws = p.warnings || [];
          if (ws.length) ws.forEach(function (w) { log(w, 'warn'); });
          log('章节规划完成，共 ' + chapters(p).length + ' 章');
        });
      }, jobId);
    };
    // 大纲被改过但没保存时，先保存再规划，避免模型按旧大纲规划
    if (S.outlineDirty) {
      return run('保存大纲', function () {
        return TW.api.saveOutline(S.pid, S.form.outline).then(function (p) {
          applyProject(p);
        });
      }).then(go);
    }
    return go();
  };

  /** 写一章。chapterId 为空表示写全部未完成的章（断点续写） */
  TW.ai.draft = function (chapterId, force) {
    if (!S.pid) { TW.dom.toast('请先新建或打开一个项目'); return; }
    var label = chapterId
      ? (force ? '重跑该章正文' : '撰写该章正文')
      : '逐章撰写正文（已有草稿的章会自动跳过）';
    var jobId = newJobId();
    return run(label, function () {
      return TW.api.draft(S.pid, { chapter_id: chapterId || null, force: !!force, job_id: jobId })
        .then(function (p) {
          applyProject(p);
          reportResults(p, '正文');
        });
    }, jobId);
  };

  TW.ai.refine = function (chapterId, opts) {
    if (!S.pid) { TW.dom.toast('请先新建或打开一个项目'); return; }
    opts = opts || {};
    var label = opts.skip ? '跳过润色并定稿' : '润色正文';
    var jobId = newJobId();
    if (chapterId) label = (opts.skip ? '跳过润色：' : '润色：') + chapterId;
    return run(label, function () {
      return TW.api.refine(S.pid, {
        chapter_id: chapterId || null,
        force: !!opts.force,
        skip: !!opts.skip, job_id: jobId
      }).then(function (p) {
        applyProject(p);
        reportResults(p, opts.skip ? '定稿' : '润色');
      });
    }, jobId);
  };

  TW.ai.abstract = function (force) {
    if (!S.pid) { TW.dom.toast('请先新建或打开一个项目'); return; }
    var jobId = newJobId();
    return run('生成中英文摘要', function () {
      return TW.api.abstract(S.pid, force, jobId).then(function (p) {
        applyProject(p);
        var r = p.result || {};
        log('摘要完成：中文 ' + (r.words_cn || 0) + ' 字，英文 ' +
          (r.words_en || 0) + ' 词');
      });
    }, jobId);
  };

  TW.ai.export = function (kind) {
    if (!S.pid) { TW.dom.toast('请先新建或打开一个项目'); return; }
    var href = TW.api.exportUrl(S.pid, kind);
    var a = document.createElement('a');
    a.href = href;
    a.download = '';
    document.body.appendChild(a);
    a.click();
    a.remove();
    log('已触发导出：' + (kind === 'tex' ? 'LaTeX' : 'Word'));
  };

  TW.ai.setBase = function () {
    var el = TW.dom.byId('aiBase');
    var v = el ? el.value.trim() : '';
    TW.api.setBase(v);
    S.inited = false;
    TW.dom.toast(v ? '服务地址已改为 ' + v : '已恢复默认服务地址');
    TW.ai.init();
  };
  TW.ai.setAccessToken = function () {
    var el = TW.dom.byId('aiAccessToken');
    TW.api.setToken(el ? el.value.trim() : '');
    TW.dom.toast('访问令牌已保存到本机浏览器');
  };

  TW.ai.saveModelConfig = function () {
    var tm = TW.dom.byId('thinkingModel'), wm = TW.dom.byId('writingModel');
    var tb = TW.dom.byId('thinkingBase'), wb = TW.dom.byId('writingBase');
    var tk = TW.dom.byId('thinkingKey'), wk = TW.dom.byId('writingKey');
    var body = { thinking: { model: tm ? tm.value.trim() : '', base_url: tb ? tb.value.trim() : '', api_key: tk ? tk.value.trim() : '' }, writing: { model: wm ? wm.value.trim() : '', base_url: wb ? wb.value.trim() : '', api_key: wk ? wk.value.trim() : '' } };
    return run('保存模型配置', function () { return TW.api.setModelConfig(body).then(function (r) { S.modelConfig = r; S.health = null; S.status = 'unknown'; S.inited = false; log('模型配置已更新'); TW.dom.toast('模型配置已保存，后续请求将使用新模型'); }); });
  };

  TW.ai.onTitle = function (v) { S.form.title = v; };
  TW.ai.onKeywords = function (v) { S.form.keywords = v; };
  TW.ai.onWords = function (v) { S.form.targetWords = parseInt(v, 10) || 12000; };
  TW.ai.onOutline = function (v) { S.form.outline = v; S.outlineDirty = true; };

  function reportResults(p, what) {
    (p.results || []).forEach(function (r) {
      if (r.error) { log(r.title + ' ' + what + '失败：' + r.error, 'bad'); return; }
      if (r.skipped) {
        log(r.title + ' 已跳过（' + (r.reason || '已有内容') + '）', 'warn');
        return;
      }
      log(r.title + ' ' + what + '完成，' + (r.words || 0) + ' 字');
    });
  }

  /* ---------------- 渲染片段 ---------------- */

  function statusBar() {
    if (S.status === 'online' && S.health) {
      var h = S.health;
      return '<div class="note"><b>AI 写作服务在线。</b>' +
        '思考模型 <code>' + esc(h.thinking.model) + '</code> · ' +
        '写作模型 <code>' + esc(h.writing.model) + '</code> · ' +
        '配置来源 <code>' + esc(h.env_source || '进程环境变量') + '</code>' +
        (h.ready ? '' : ' <span class="tag bad">模型未配置完整</span>') +
        '</div>';
    }
    if (S.status !== 'online') {
      return '<div class="src bad"><b>AI 写作服务未启动。</b>' +
        (S.status === 'unknown' ? '<span class="tag gray" style="margin-left:6px">检测中</span>' : '') +
        '<p style="margin:6px 0 0">在项目目录打开终端，运行下面这行，然后点「重新检测」：</p>' +
        '<pre style="margin:6px 0 0;background:#fff;border:1px solid var(--line);' +
        'border-radius:6px;padding:8px 10px;font-size:12.5px">python server/run.py</pre>' +
        '<p class="hint" style="margin-top:6px">服务默认监听 ' +
        '<code>http://127.0.0.1:8765</code>。模型密钥会自动复用 ' +
        '<code>D:\\AIWrite\\.env</code>；也可以复制 <code>server/.env.example</code> ' +
        '为 <code>server/.env</code> 后自行填写。</p></div>';
    }
    return '<div class="note">正在检测 AI 写作服务……</div>';
  }

  function modelConfigCard() {
    var t = S.modelConfig.thinking || {}, w = S.modelConfig.writing || {};
    function input(id, label, value, placeholder, secret) { return '<div class="fld"><label>' + label + '</label><input id="' + id + '" type="' + (secret ? 'password' : 'text') + '" value="' + esc(value || '') + '" placeholder="' + esc(placeholder || '') + '"></div>'; }
    return '<div class="card"><h3>模型配置</h3><p class="sub">可分别替换思考模型和写作模型。API 密钥只保存在当前服务进程内，不会回传到页面。</p><div class="grid g2"><div><b>思考模型</b>' + input('thinkingModel', '模型名称', t.model, 'deepseek-chat') + input('thinkingBase', '接口地址', t.base_url, 'https://api.deepseek.com/v1') + input('thinkingKey', 'API 密钥（留空则沿用当前密钥）', '', 'sk-...', true) + '</div><div><b>写作模型</b>' + input('writingModel', '模型名称', w.model, 'deepseek-chat') + input('writingBase', '接口地址', w.base_url, 'https://api.deepseek.com/v1') + input('writingKey', 'API 密钥（留空则沿用当前密钥）', '', 'sk-...', true) + '</div></div><button class="btn pri" onclick="TW.ai.saveModelConfig()">保存模型配置</button><span class="hint" style="margin-left:8px">保存后请点“重新检测”验证连接。</span></div>';
  }

  function busyBar() {
    if (!S.busy) return '';
    return '<div class="note" style="border-color:var(--pri-line);background:var(--pri-bg)">' +
      '<span class="tag pri">进行中</span> ' + esc(S.busy) +
      (S.liveProgress ? ' · ' + esc(S.liveProgress.phase || '') + '（' + esc(S.liveProgress.current || 0) + '/' + esc(S.liveProgress.total || 1) + '）' : '') +
      ' <span class="hint" style="display:inline">模型生成需要时间，请不要关闭页面。</span></div>';
  }

  function errorBar() {
    if (!S.error) return '';
    return '<div class="src bad"><b>操作失败：</b>' + esc(S.error) + '</div>';
  }

  function projectPicker() {
    var opts = '<option value="">— 选择已有项目 —</option>' +
      S.projects.map(function (p) {
        return '<option value="' + esc(p.id) + '"' +
          (p.id === S.pid ? ' selected' : '') + '>' +
          esc(p.title) + '（' + p.drafted + '/' + p.chapters + ' 章）</option>';
      }).join('');

    return '<div class="fld"><label>已有项目</label>' +
      '<div style="display:flex;gap:8px;flex-wrap:wrap">' +
      '<select id="aiPick" style="flex:1;min-width:220px" ' +
        'onchange="TW.ai.open(this.value)">' + opts + '</select>' +
      (S.pid ? '<button class="btn" onclick="TW.ai.remove(\'' + esc(S.pid) +
        '\')">删除当前项目</button>' : '') +
      '<button class="btn" onclick="TW.ai.check(true)">重新检测</button>' +
      '</div></div>';
  }

  function metaForm() {
    var p = S.project;
    var problems = (p && p.title_problems) || [];
    return '<div class="grid g2">' +
      '<div class="fld"><label>论文题目（≤25 字、无副标题、无标点）</label>' +
      '<input id="aiTitle" value="' + esc(S.form.title) + '" maxlength="40" ' +
        'placeholder="例如：直播电商对消费者购买意愿的影响研究" ' +
        'oninput="TW.ai.onTitle(this.value)">' +
      (problems.length
        ? '<div class="hint bad">' + esc(problems.join('；')) + '</div>'
        : '<div class="hint">学校要求：题目不超过 25 字，不得设副标题，不得用标点。</div>') +
      '</div>' +
      '<div class="fld"><label>关键词（3～5 个，用空格或逗号分隔）</label>' +
      '<input id="aiKeywords" value="' + esc(S.form.keywords) + '" ' +
        'placeholder="直播电商　购买意愿　消费者行为" ' +
        'oninput="TW.ai.onKeywords(this.value)">' +
      '<div class="hint">按外延层次从大到小排列；摘要生成时会自动翻译成英文关键词。</div>' +
      '</div>' +
      '</div>' +
      '<div class="fld" style="max-width:220px"><label>全文目标字数</label>' +
      '<input id="aiWords" type="number" min="3000" max="40000" step="500" value="' +
        esc(S.form.targetWords) + '" oninput="TW.ai.onWords(this.value)">' +
      '<div class="hint">学校口径：全文约 1.2 万字。</div></div>';
  }

  function outlineForm() {
    return '<div class="fld"><label>大纲（每行一个标题，支持「第1章 绪论 / 1.1 研究背景 / 1.1.1 现实背景」' +
      '或 Markdown 的 # ## ###）</label>' +
      '<textarea id="aiOutline" rows="12" spellcheck="false" ' +
      'placeholder="第1章 绪论&#10;1.1 研究背景与意义&#10;1.2 国内外研究现状&#10;第2章 相关概念与理论基础&#10;第3章 研究设计&#10;第4章 实证分析&#10;第5章 结论与建议&#10;参考文献" ' +
      'oninput="TW.ai.onOutline(this.value)">' + esc(S.form.outline) + '</textarea>' +
      '<div class="hint">可以先只写章标题，点「AI 规划小节」让思考模型补齐小节、字数与写作要点，' +
      '再人工修改。行尾可写 <code>[800字]</code> 或 <code>（备注：要点）</code>。</div></div>' +
      '<div style="display:flex;gap:8px;flex-wrap:wrap">' +
      '<button class="btn" onclick="TW.ai.saveOutline()">保存大纲</button>' +
      '<button class="btn pri" onclick="TW.ai.plan()">AI 规划小节</button>' +
      (S.outlineDirty ? '<span class="tag warn">大纲已修改，未保存</span>' : '') +
      '</div>';
  }

  function chapterTable() {
    var p = S.project;
    var chs = chapters(p);
    if (!chs.length) {
      return '<div class="note">还没有章节。先在上面写大纲并点「保存大纲」，' +
        '或点「AI 规划小节」让模型补齐结构。</div>';
    }

    var rows = chs.map(function (ch) {
      var words = countWords(ch);
      var state = ch.error ? '<span class="tag bad">失败</span>'
        : ch.final && ch.refined ? '<span class="tag ok">已润色</span>'
        : ch.final ? '<span class="tag pri">已定稿</span>'
        : ch.draft ? '<span class="tag warn">草稿</span>'
        : '<span class="tag gray">未写</span>';

      var target = ch.target_words ? ch.target_words + ' 字' : '—';
      var sub = (ch.children || []).length + ' 节';
      var ck = (ch.checklist || []).length;

      var btn = '<button class="btn sm" onclick="TW.ai.draft(\'' + esc(ch.id) + '\')">' +
        (ch.draft ? '续写/补写' : '写本章') + '</button>' +
        (ch.draft ? '<button class="btn sm" onclick="TW.ai.draft(\'' + esc(ch.id) +
          '\',true)">重跑</button>' : '') +
        (ch.draft ? '<button class="btn sm" onclick="TW.ai.refine(\'' + esc(ch.id) +
          '\')">润色</button>' : '') +
        (ch.draft ? '<button class="btn sm" onclick="TW.ai.refine(\'' + esc(ch.id) +
          '\',{skip:true})">跳过润色</button>' : '');

      return '<tr>' +
        '<td><b>' + esc(ch.title) + '</b>' +
        '<div class="hint">' + esc(sub) + ' · 目标 ' + esc(target) + '</div></td>' +
        '<td class="c">' + state + '</td>' +
        '<td class="c">' + (words ? words : '—') + '</td>' +
        '<td class="c">' + (ck ? '<span class="tag warn">' + ck + ' 条待补</span>' : '—') + '</td>' +
        '<td class="c" style="white-space:nowrap">' + btn + '</td>' +
        '</tr>';
    }).join('');

    var editors = chs.map(function (ch) {
      var content = Object.prototype.hasOwnProperty.call(S.editorDrafts, ch.id)
        ? S.editorDrafts[ch.id] : (ch.final || ch.draft || '');
      var open = S.editorOpen[ch.id] ? ' open' : '';
      var compare = (S.compare && S.compare.chapterId === ch.id)
        ? '<div class="diff-card"><div class="diff-head"><b>' + esc(S.compare.title) + '</b><button class="btn sm" onclick="TW.ai.closeDiff()">关闭</button></div><div class="diff-columns"><div><div class="diff-label">' + esc(S.compare.left.label) + '</div><div class="diff-view">' + lineDiff(S.compare.left.content, S.compare.right.content, 'left') + '</div></div><div><div class="diff-label">' + esc(S.compare.right.label) + '</div><div class="diff-view">' + lineDiff(S.compare.left.content, S.compare.right.content, 'right') + '</div></div></div></div>' : '';
      return '<details class="chapter-editor" data-chapter-id="' + esc(ch.id) + '"' + open + '><summary><b>编辑 ' + esc(ch.title) +
        '</b><span class="hint" style="margin-left:8px">可在正文中粘贴文献库的 [@文献ID] 标记</span></summary>' +
        '<div class="fld chapter-editor-body" style="margin-top:8px"><textarea id="chapterContent-' + esc(ch.id) +
        '" rows="14" spellcheck="false" oninput="TW.ai.onChapterInput(\'' + esc(ch.id) + '\', this.value)">' + esc(content) + '</textarea>' +
        citationPreview(content) +
        '<div class="chapter-compare-actions"><button class="btn sm" onclick="TW.ai.showDiff(\'' + esc(ch.id) + '\',\'general\')">查看两版差异</button><button class="btn sm" onclick="TW.ai.showDiff(\'' + esc(ch.id) + '\',\'polish\')">比较 AI 润色前后变化</button></div>' + compare +
        '<button class="btn sm" onclick="TW.ai.saveChapter(\'' + esc(ch.id) + '\')">保存本章正文</button></div></details>';
    }).join('');

    return '<div class="tw"><table class="tb">' +
      '<thead><tr><th>章节</th><th>状态</th><th>正文字数</th><th>待补材料</th>' +
      '<th>操作</th></tr></thead><tbody>' + rows + '</tbody></table></div>' + editors +
      '<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px">' +
      '<button class="btn pri" onclick="TW.ai.draft()">逐章写正文（断点续写）</button>' +
      '<button class="btn" onclick="TW.ai.refine()">全部润色</button>' +
      '<button class="btn" onclick="TW.ai.refine(null,{skip:true})">跳过润色直接定稿</button>' +
      '<button class="btn" onclick="TW.ai.abstract(false)">生成中英文摘要</button>' +
      '<button class="btn" onclick="TW.ai.abstract(true)">重新生成摘要</button>' +
      '</div>' +
      '<div class="hint" style="margin-top:8px">断点续写：已有草稿的章会被跳过，' +
      '所以中断后重跑只会补没写的章；「重跑」只针对单章强制重写。</div>';
  }

  function citationPreview(text) {
    var source = String(text || '');
    var matches = source.match(/\[@[^\]]+\]|\[\d+(?:\s*[,，、]\s*\d+)*\]/g) || [];
    if (!matches.length) return '<div class="citation-hint">文中尚未检测到引用标记。可插入 <code>[@文献ID]</code> 或 <code>[1]</code>。</div>';
    var safe = esc(source).replace(/(\[@[^\]]+\]|\[\d+(?:\s*[,，、]\s*\d+)*\])/g, '<mark>$1</mark>');
    return '<div class="citation-preview"><span>引用位置高亮</span><pre>' + safe + '</pre></div>';
  }

  TW.ai.onChapterInput = function (chapterId, value) {
    S.editorDrafts[chapterId] = value;
    saveEditorState();
    var details = document.querySelector('.chapter-editor[data-chapter-id="' + chapterId + '"]');
    if (details) {
      var box = details.querySelector('.citation-preview, .citation-hint');
      var html = citationPreview(value);
      var holder = document.createElement('div');
      holder.innerHTML = html;
      if (box) box.replaceWith(holder.firstElementChild);
    }
  };

  function bindEditorState() {
    TW.dom.all('details.chapter-editor').forEach(function (el) {
      el.addEventListener('toggle', function () {
        var id = el.getAttribute('data-chapter-id');
        S.editorOpen[id] = el.open;
        saveEditorState();
      });
    });
  }

  TW.ai.bindEditorState = bindEditorState;

  function countWords(ch) {
    var n = 0;
    (function walk(s) {
      if (s.final || s.draft) {
        var t = String(s.final || s.draft)
          .replace(/\{\{(FIGURE|TABLE):[^}]*\}\}/g, '')
          .replace(/^#{1,6}\s.*$/gm, '');
        n += (t.match(/[\u4e00-\u9fff]/g) || []).length +
          (t.match(/[A-Za-z0-9]+/g) || []).length;
      }
      (s.children || []).forEach(walk);
    })(ch);
    return n;
  }

  /** 未打开项目时的占位说明：六个环节始终可见，用户能提前看到完整流程 */
  function needProject() {
    return '<div class="note">填好上面的题目与大纲后点「新建项目」，即可开始规划与写作。</div>';
  }

  function progressCard() {
    var p = S.project;
    if (!p) return '';
    var g = p.progress || {};
    var pct = g.chapters ? Math.round((g.drafted / g.chapters) * 100) : 0;
    return '<div class="grid g4">' +
      '<div class="metric"><div class="k">章节进度</div>' +
        '<div class="v"><b style="font-size:20px">' + g.drafted + ' / ' + g.chapters +
        '</b><span class="u">章已写</span></div>' +
        '<div class="st">' + (g.refined || 0) + ' 章已润色 · ' + pct + '%</div></div>' +
      '<div class="metric"><div class="k">正文字数</div>' +
        '<div class="v"><b style="font-size:20px">' + (g.words || 0) +
        '</b><span class="u">/ ' + (g.target_words || 12000) + '</span></div>' +
        '<div class="st">' + (g.words >= (g.target_words || 12000) * 0.9
          ? '<span style="color:var(--ok)">接近目标</span>'
          : '<span style="color:var(--tx3)">距目标 ' +
            Math.max((g.target_words || 12000) - (g.words || 0), 0) + ' 字</span>') +
        '</div></div>' +
      '<div class="metric"><div class="k">中文摘要</div>' +
        '<div class="v"><b style="font-size:20px">' +
        (p.abstract_cn ? TW.dom.countCjk(p.abstract_cn) : 0) +
        '</b><span class="u">/ 800 字</span></div>' +
        '<div class="st">' + (p.abstract_cn
          ? (TW.dom.countCjk(p.abstract_cn) <= 800
            ? '<span style="color:var(--ok)">✓ 未超上限</span>'
            : '<span style="color:var(--bad)">✗ 超过 800 字</span>')
          : '<span style="color:var(--tx3)">尚未生成</span>') + '</div></div>' +
      '<div class="metric"><div class="k">英文摘要</div>' +
        '<div class="v"><b style="font-size:20px">' +
        (p.abstract_en ? TW.dom.countWords(p.abstract_en) : 0) +
        '</b><span class="u">词</span></div>' +
        '<div class="st">' + (p.abstract_en
          ? '<span style="color:var(--ok)">已生成</span>'
          : '<span style="color:var(--tx3)">尚未生成</span>') + '</div></div>' +
      '</div>';
  }

  function abstractCard() {
    var p = S.project;
    if (!p) return '';
    return '<div class="grid g2">' +
      '<div class="fld"><label>中文摘要（800 字以内，不得含公式、图表、引用编号）</label>' +
      '<textarea rows="8" readonly>' + esc(p.abstract_cn || '（尚未生成）') + '</textarea></div>' +
      '<div class="fld"><label>英文摘要（与中文摘要内容一致）</label>' +
      '<textarea rows="8" readonly>' + esc(p.abstract_en || '（尚未生成）') + '</textarea></div>' +
      '</div>' +
      (p.keywords_en && p.keywords_en.length
        ? '<div class="note"><b>英文关键词：</b>' + esc(p.keywords_en.join('  ')) + '</div>'
        : '');
  }

  function checklistCard() {
    var p = S.project;
    if (!p) return '';
    var items = [];
    chapters(p).forEach(function (ch) {
      (ch.checklist || []).forEach(function (it) {
        items.push({ ch: ch.title, it: it });
      });
    });
    if (!items.length) {
      return '<div class="note">暂无待补清单。写作模型会在每章末尾列出需要你补充的真实材料' +
        '（文献、数据、图表），这些内容<b>不会</b>由 AI 编造。</div>';
    }
    return '<div class="tw"><table class="tb"><thead><tr><th>所在章</th>' +
      '<th>需要你补充的材料</th></tr></thead><tbody>' +
      items.map(function (x) {
        return '<tr><td style="white-space:nowrap">' + esc(x.ch) + '</td><td>' +
          esc(x.it) + '</td></tr>';
      }).join('') + '</tbody></table></div>' +
      '<div class="note"><b>这些材料必须由你自己补齐。</b>' +
      '系统不会代填任何参考文献条目，也不会编造数据——正文里的 <code>[1]</code> 只是位置占位。</div>';
  }

  function exportCard() {
    var p = S.project;
    if (!p) return '';
    return '<div style="display:flex;gap:8px;flex-wrap:wrap">' +
      '<button class="btn pri" onclick="TW.ai.export(\'docx\')">导出 Word（.docx）</button>' +
      '<button class="btn pri" onclick="TW.ai.export(\'tex\')">导出 LaTeX（.tex）</button>' +
      '</div>' +
      '<div class="hint" style="margin-top:8px">Word 版按 2022 撰写规范排版：A4、' +
      '上/下/左 2.5cm、右 2.2cm、正文小四宋体、固定行距 20 磅、页眉「北华航天工业学院毕业论文」、' +
      '摘要罗马页码、正文阿拉伯页码、三线表，含封面/声明/目录/成绩单。' +
      'LaTeX 版用 XeLaTeX + ctex 编译。</div>';
  }

  function logCard() {
    if (!S.log.length) return '';
    return '<div class="tw"><table class="tb"><tbody>' +
      S.log.map(function (l) {
        var cls = l.kind === 'bad' ? 'color:var(--bad)'
          : l.kind === 'warn' ? 'color:var(--warn)' : '';
        return '<tr><td class="c" style="width:74px;color:var(--tx3)">' + esc(l.t) +
          '</td><td style="' + cls + '">' + esc(l.msg) + '</td></tr>';
      }).join('') + '</tbody></table></div>';
  }

  /* ---------------- 页面 ---------------- */

  TW.pages.aiwrite = function () {
    // 首次进入时探测服务（延后到渲染之后，避免在渲染里发起请求）
    if (!S.inited && typeof globalThis.setTimeout === 'function') {
      globalThis.setTimeout(function () { TW.ai.init(); }, 0);
    }

    return '' +
      '<div class="card">' +
        '<h2>AI 写作 <span class="tag acc">题目 + 大纲 → 规划 → 逐章写作 → 润色 → 摘要 → 导出</span></h2>' +
        '<p class="sub">写作模型逐章产出正文，支持断点续写、单章重跑、跳过润色；' +
          '导出同时给出合规 Word 与 LaTeX。</p>' +
        '<div class="src warn"><b>AI 不会编造文献与数据。</b>' +
          '正文里的 <code>[1]</code> 只是引用位置占位，参考文献条目、真实数据与案例' +
          '必须由你自己补齐；每章末尾会列出该章需要补充的材料清单。</div>' +
        statusBar() + busyBar() + errorBar() +
        '<div class="fld" style="max-width:420px;margin-top:10px">' +
          '<label>服务地址（一般不用改）</label>' +
          '<div style="display:flex;gap:8px">' +
          '<input id="aiBase" value="' + esc(TW.api.base()) + '" ' +
            'placeholder="http://127.0.0.1:8765">' +
          '<button class="btn" onclick="TW.ai.setBase()">应用</button>' +
          '</div><div style="display:flex;gap:8px;margin-top:8px"><input id="aiAccessToken" type="password" value="' + esc(TW.api.token()) + '" placeholder="访问令牌（启用权限保护时填写）"><button class="btn" onclick="TW.ai.setAccessToken()">保存令牌</button></div></div>' +
      '</div>' + modelConfigCard() +

      '<div class="card">' +
        '<h3>① 题目与大纲</h3>' +
        projectPicker() +
        metaForm() +
        outlineForm() +
        '<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:4px">' +
        (S.pid
          ? '<button class="btn" onclick="TW.ai.saveMeta()">保存题目与关键词</button>' +
            '<button class="btn pri" onclick="TW.ai.startNew()">新建项目</button>'
          : '<button class="btn pri" onclick="TW.ai.newProject()">新建项目</button>') +
        '</div>' +
      '</div>' +

      '<div class="card"><h3>② 进度</h3>' + (S.project ? progressCard() : needProject()) + '</div>' +
      '<div class="card"><h3>③ 逐章写作</h3>' + (S.project ? chapterTable() : needProject()) + '</div>' +
      '<div class="card"><h3>④ 中英文摘要</h3>' + (S.project ? abstractCard() : needProject()) + '</div>' +
      '<div class="card"><h3>⑤ 待补材料清单</h3>' + (S.project ? checklistCard() : needProject()) + '</div>' +
      '<div class="card"><h3>⑥ 导出</h3>' + (S.project ? exportCard() : needProject()) + '</div>' +

      (S.log.length ? '<div class="card"><h3>操作记录</h3>' + logCard() + '</div>' : '');
  };
})(globalThis.TW || (globalThis.TW = {}));
