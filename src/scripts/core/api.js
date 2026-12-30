/* ==========================================================================
   AI 写作服务的 API 客户端
   --------------------------------------------------------------------------
   服务地址解析顺序：
   1. localStorage 里的 nciae_ai_base（用户在页面上改过）
   2. 页面本身是 http(s) 打开（说明是通过服务访问的）→ 用同源相对路径
   3. file:// 双击打开 → 默认 http://127.0.0.1:8765

   任何请求失败都转成可读的中文错误，绝不抛裸异常，
   页面据此显示「服务未启动」的操作指引。
   ========================================================================== */

(function (TW) {
  'use strict';

  var KEY = 'nciae_ai_base';
  var TOKEN_KEY = 'nciae_ai_access_token';
  var DEFAULT_BASE = 'http://127.0.0.1:8765';

  function storedBase() {
    try {
      return globalThis.localStorage.getItem(KEY) || '';
    } catch (e) {
      return '';
    }
  }

  function base() {
    var saved = storedBase();
    if (saved) return saved.replace(/\/+$/, '');
    var loc = globalThis.location;
    if (loc && /^https?:$/.test(loc.protocol)) return '';
    return DEFAULT_BASE;
  }

  function setBase(v) {
    try {
      if (v) globalThis.localStorage.setItem(KEY, v.replace(/\/+$/, ''));
      else globalThis.localStorage.removeItem(KEY);
    } catch (e) { /* 隐私模式下可能写不进去，忽略 */ }
  }

  function url(path) { return base() + path; }
  function token() { try { return globalThis.localStorage.getItem(TOKEN_KEY) || ''; } catch (e) { return ''; } }
  function setToken(v) { try { if (v) globalThis.localStorage.setItem(TOKEN_KEY, v); else globalThis.localStorage.removeItem(TOKEN_KEY); } catch (e) {} }

  /** 统一的错误类型：offline 表示服务没起来，其余是业务错误 */
  function ApiError(message, offline) {
    this.name = 'ApiError';
    this.message = message;
    this.offline = !!offline;
  }
  ApiError.prototype = Object.create(Error.prototype);

  function request(method, path, body) {
    if (typeof globalThis.fetch !== 'function') {
      return Promise.reject(new ApiError(
        '当前环境不支持 fetch，无法连接 AI 写作服务', true));
    }
    var opts = { method: method, headers: {} };
    if (token()) opts.headers.Authorization = 'Bearer ' + token();
    if (body !== undefined) {
      if (globalThis.FormData && body instanceof globalThis.FormData) {
        opts.body = body;
      } else {
        opts.headers['Content-Type'] = 'application/json';
        opts.body = JSON.stringify(body);
      }
    }
    return globalThis.fetch(url(path), opts).then(function (res) {
      var ct = res.headers.get('content-type') || '';
      var parse = ct.indexOf('application/json') >= 0 ? res.json() : res.text();
      return parse.then(function (data) {
        if (res.ok) return data;
        var detail = (data && data.detail) ? data.detail : String(data).slice(0, 300);
        throw new ApiError(detail || ('请求失败（HTTP ' + res.status + '）'), false);
      });
    }, function () {
      throw new ApiError(
        '连接不上 AI 写作服务。请先在项目目录运行：python server/run.py', true);
    });
  }

  TW.api = {
    ApiError: ApiError,
    base: base,
    setBase: setBase,
    token: token,
    setToken: setToken,
    url: url,

    health: function () { return request('GET', '/api/health'); },
    getModelConfig: function () { return request('GET', '/api/model-config'); },
    setModelConfig: function (body) { return request('PUT', '/api/model-config', body); },
    ping: function (role) { return request('POST', '/api/ping', { role: role }); },

    listProjects: function () { return request('GET', '/api/projects'); },
    createProject: function (body) { return request('POST', '/api/projects', body); },
    getProject: function (id) { return request('GET', '/api/projects/' + id); },
    updateProject: function (id, body) { return request('PUT', '/api/projects/' + id, body); },
    deleteProject: function (id) { return request('DELETE', '/api/projects/' + id); },

    saveOutline: function (id, outline) {
      return request('PUT', '/api/projects/' + id + '/outline', { outline: outline });
    },
    saveChapter: function (id, chapterId, content, kind) {
      return request('PUT', '/api/projects/' + id + '/chapters/' + chapterId, {
        content: content, kind: kind || 'draft'
      });
    },
    chapterHistory: function (id, chapterId) { return request('GET', '/api/projects/' + id + '/chapters/' + chapterId + '/history'); },
    saveResearch: function (id, body) { return request('PUT', '/api/projects/' + id + '/research', body); },
    listResearchVersions: function (id) { return request('GET', '/api/projects/' + id + '/research/versions'); },
    createResearchVersion: function (id, body) { return request('POST', '/api/projects/' + id + '/research/versions', body); },
    restoreResearchVersion: function (id, vid) { return request('POST', '/api/projects/' + id + '/research/versions/' + vid + '/restore'); },
    deleteResearchVersion: function (id, vid) { return request('DELETE', '/api/projects/' + id + '/research/versions/' + vid); },
    uploadDataAsset: function (id, form) { return request('POST', '/api/projects/' + id + '/data-assets', form); },
    listVersions: function (id) { return request('GET', '/api/projects/' + id + '/versions'); },
    createVersion: function (id, body) { return request('POST', '/api/projects/' + id + '/versions', body); },
    deleteVersion: function (id, vid) { return request('DELETE', '/api/projects/' + id + '/versions/' + vid); },
    restoreVersion: function (id, vid) { return request('POST', '/api/projects/' + id + '/versions/' + vid + '/restore'); },
    listFeedback: function (id) { return request('GET', '/api/projects/' + id + '/feedback'); },
    addFeedback: function (id, body) { return request('POST', '/api/projects/' + id + '/feedback', body); },
    updateFeedback: function (id, fid, body) { return request('PUT', '/api/projects/' + id + '/feedback/' + fid, body); },
    deleteFeedback: function (id, fid) { return request('DELETE', '/api/projects/' + id + '/feedback/' + fid); },
    progress: function (id, jobId) { return request('GET', '/api/projects/' + id + '/progress/' + jobId); },
    backupUrl: function () { return url('/api/backup'); },
    restoreBackup: function (form) { return request('POST', '/api/backup/restore', form); },
    plan: function (id, jobId) { return request('POST', '/api/projects/' + id + '/plan', { job_id: jobId || null }); },

    draft: function (id, opts) {
      return request('POST', '/api/projects/' + id + '/draft', opts || {});
    },
    refine: function (id, opts) {
      return request('POST', '/api/projects/' + id + '/refine', opts || {});
    },
    abstract: function (id, force, jobId) {
      return request('POST', '/api/projects/' + id + '/abstract', { force: !!force, job_id: jobId || null });
    },
    checklist: function (id) { return request('GET', '/api/projects/' + id + '/checklist'); },
    listReferences: function (id) { return request('GET', '/api/projects/' + id + '/references'); },
    addReference: function (id, body) { return request('POST', '/api/projects/' + id + '/references', body); },
    parseReferences: function (id, text) { return request('POST', '/api/projects/' + id + '/references/parse', { text: text }); },
    importReferences: function (id, body) { return request('POST', '/api/projects/' + id + '/references/import', body); },
    importReferenceFile: function (id, form) { return request('POST', '/api/projects/' + id + '/references/import-file', form); },
    updateReference: function (id, rid, body) {
      return request('PUT', '/api/projects/' + id + '/references/' + rid, body);
    },
    deleteReference: function (id, rid) {
      return request('DELETE', '/api/projects/' + id + '/references/' + rid);
    },
    syncCitations: function (id) {
      return request('POST', '/api/projects/' + id + '/citations/sync');
    },
    listTemplates: function () { return request('GET', '/api/templates'); },
    uploadTemplate: function (form) { return request('POST', '/api/templates', form); },
    activateTemplate: function (id) { return request('POST', '/api/templates/' + id + '/activate'); },
    deleteTemplate: function (id) { return request('DELETE', '/api/templates/' + id); },
    listRuleSets: function () { return request('GET', '/api/rule-sets'); },
    uploadRuleSet: function (form) { return request('POST', '/api/rule-sets', form); },
    activateRuleSet: function (id) { return request('POST', '/api/rule-sets/' + id + '/activate'); },
    deleteRuleSet: function (id) { return request('DELETE', '/api/rule-sets/' + id); },

    exportUrl: function (id, kind, templateId) {
      var q = templateId ? '?template_id=' + encodeURIComponent(templateId) : '';
      return url('/api/projects/' + id + '/export/' + (kind === 'tex' ? 'tex' : 'docx') + q);
    }
  };
})(globalThis.TW || (globalThis.TW = {}));
