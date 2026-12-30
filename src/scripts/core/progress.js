/* ==========================================================================
   进度计算
   --------------------------------------------------------------------------
   条目 id 规则：<stageId>-<组序号>-<组内序号>，例如 proposal-0-2。
   这个规则被 store / pages / tests 三处依赖，改动需同步。
   ========================================================================== */

(function (TW) {
  'use strict';

  function itemId(stageId, gi, ii) { return stageId + '-' + gi + '-' + ii; }

  function findStage(id) {
    return TW.data.stages.filter(function (s) { return s.id === id; })[0] || null;
  }

  function stage(id) {
    var st = findStage(id);
    if (!st) return { tot: 0, done: 0, pct: 0 };
    var tot = 0, done = 0;
    st.groups.forEach(function (g, gi) {
      g.items.forEach(function (_, ii) {
        tot++;
        if (TW.store.isCk(itemId(id, gi, ii))) done++;
      });
    });
    return { tot: tot, done: done, pct: tot ? Math.round(done / tot * 100) : 0 };
  }

  function total() {
    var tot = 0, done = 0;
    TW.data.stages.forEach(function (s) {
      var p = stage(s.id);
      tot += p.tot;
      done += p.done;
    });
    return { tot: tot, done: done, pct: tot ? Math.round(done / tot * 100) : 0 };
  }

  /** 枚举全部条目 id，用于校验唯一性与测试 */
  function allItemIds() {
    var out = [];
    TW.data.stages.forEach(function (s) {
      s.groups.forEach(function (g, gi) {
        g.items.forEach(function (_, ii) { out.push(itemId(s.id, gi, ii)); });
      });
    });
    return out;
  }

  TW.progress = {
    itemId: itemId,
    findStage: findStage,
    stage: stage,
    total: total,
    allItemIds: allItemIds
  };
})(globalThis.TW || (globalThis.TW = {}));
