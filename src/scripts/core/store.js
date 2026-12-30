/* ==========================================================================
   状态与持久化
   --------------------------------------------------------------------------
   全部状态存放在 localStorage 的单个 key 下：
     { info:{}, ck:{}, metrics:{}, notes:{}, meta:{} }

   存储层做了隔离：storage 不可用（隐私模式、被禁用）时降级为内存态，
   页面功能不受影响，只是不落盘。
   ========================================================================== */

(function (TW) {
  'use strict';

  var KEY = 'nciae_thesis_v2';
  var LEGACY_KEY = 'nciae_thesis_v1';   // 单文件时代的存储键，载入时自动迁移

  function emptyState() {
    return { info: {}, ck: {}, metrics: {}, notes: {}, project: {}, milestones: {}, activity: [], meta: { created: new Date().toISOString() } };
  }

  /* ---------- 存储适配 ---------- */
  var mem = null;

  var storage = {
    get: function (k) {
      try { return globalThis.localStorage.getItem(k); } catch (e) { return mem; }
    },
    set: function (k, v) {
      try { globalThis.localStorage.setItem(k, v); }
      catch (e) { mem = v; }
    },
    del: function (k) {
      try { globalThis.localStorage.removeItem(k); } catch (e) { mem = null; }
    }
  };

  /* ---------- 载入 ---------- */
  function parse(raw) {
    if (!raw) return null;
    try {
      var d = JSON.parse(raw);
      if (!d || typeof d !== 'object') return null;
      var s = emptyState();
      s.info = d.info || {};
      s.ck = d.ck || {};
      s.metrics = d.metrics || {};
      s.notes = d.notes || {};
      s.project = d.project || {};
      s.milestones = d.milestones || {};
      s.activity = Array.isArray(d.activity) ? d.activity : [];
      s.meta = d.meta || s.meta;
      return s;
    } catch (e) {
      return null;
    }
  }

  function load() {
    var s = parse(storage.get(KEY));
    if (s) return s;

    // 首次从单文件版本升级：迁移旧数据，成功后删除旧键
    var legacy = parse(storage.get(LEGACY_KEY));
    if (legacy) {
      legacy.meta.migratedFrom = LEGACY_KEY;
      legacy.meta.migratedAt = new Date().toISOString();
      storage.set(KEY, JSON.stringify(legacy));
      storage.del(LEGACY_KEY);
      return legacy;
    }
    return emptyState();
  }

  var state = load();

  function save() {
    storage.set(KEY, JSON.stringify(state));
  }

  /* ---------- 勾选 ---------- */
  function isCk(id) { return !!state.ck[id]; }

  function setCk(id, v) { state.ck[id] = !!v; save(); }

  /* ---------- 指标 ---------- */
  function metric(id) { return state.metrics[id]; }

  function setMetric(id, v) { state.metrics[id] = v; save(); }

  /* ---------- 备忘 ---------- */
  function note(id) { return state.notes[id] || ''; }

  function setNote(id, v) { state.notes[id] = v; save(); }

  /* ---------- 基本信息 ---------- */
  function info(k) { return state.info[k] || ''; }

  function setInfo(k, v) { state.info[k] = v; save(); }

  function project(k) { return state.project[k] || ''; }
  function setProject(k, v) { state.project[k] = v; save(); }
  function milestone(id) { return state.milestones[id] || 'todo'; }
  function setMilestone(id, v) { state.milestones[id] = v; save(); }
  function activity() { return state.activity || []; }
  function addActivity(type, text) {
    state.activity.unshift({ id: 'act-' + Date.now() + '-' + Math.random().toString(16).slice(2, 6), type: type, text: text, at: new Date().toISOString() });
    state.activity = state.activity.slice(0, 30);
    save();
  }

  /* ---------- 整体操作 ---------- */
  function replace(next) {
    var s = emptyState();
    s.info = next.info || {};
    s.ck = next.ck || {};
    s.metrics = next.metrics || {};
    s.notes = next.notes || {};
    s.project = next.project || {};
    s.milestones = next.milestones || {};
    s.activity = Array.isArray(next.activity) ? next.activity : [];
    s.meta = next.meta || s.meta;
    state = s;
    save();
  }

  function reset() {
    state = emptyState();
    storage.del(KEY);
  }

  /** 导出为可序列化的纯对象 */
  function snapshot() { return JSON.parse(JSON.stringify(state)); }

  TW.store = {
    KEY: KEY,
    emptyState: emptyState,
    load: load,
    save: save,
    state: function () { return state; },
    isCk: isCk,
    setCk: setCk,
    metric: metric,
    setMetric: setMetric,
    note: note,
    setNote: setNote,
    info: info,
    setInfo: setInfo,
    project: project,
    setProject: setProject,
    milestone: milestone,
    setMilestone: setMilestone,
    activity: activity,
    addActivity: addActivity,
    replace: replace,
    reset: reset,
    snapshot: snapshot
  };
})(globalThis.TW || (globalThis.TW = {}));
