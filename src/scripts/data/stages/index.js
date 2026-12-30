/* ==========================================================================
   环节数据汇总与自检
   --------------------------------------------------------------------------
   六个环节文件按 01～06 的文件名顺序 push 到 TW.data.stages。
   本文件在全部环节载入之后执行，做结构性校验，把配置错误在启动阶段暴露出来，
   而不是等到用户点进某个环节才白屏。

   校验失败时抛出 Error，boot.js 会捕获并在页面上显示可读的错误信息。
   ========================================================================== */

(function (TW) {
  'use strict';

  var REQUIRED_IDS = ['proposal', 'review', 'translate', 'midterm', 'polish', 'final'];

  function validate() {
    var problems = [];
    var ids = TW.data.stages.map(function (s) { return s.id; });

    REQUIRED_IDS.forEach(function (id) {
      if (ids.indexOf(id) === -1) problems.push('缺少环节：' + id);
    });

    var seen = {};
    TW.data.stages.forEach(function (s) {
      ['id', 'name', 'tpl', 'tplName', 'tplDesc', 'lead', 'groups', 'srcs', 'metrics', 'prompts']
        .forEach(function (k) {
          if (!s[k] || (Array.isArray(s[k]) && !s[k].length)) {
            problems.push('环节 ' + s.id + ' 缺少字段 ' + k);
          }
        });

      if (seen[s.id]) problems.push('环节 id 重复：' + s.id);
      seen[s.id] = true;

      // 依据引用必须有出处
      (s.srcs || []).forEach(function (x, i) {
        if (!x[1]) problems.push('环节 ' + s.id + ' 第 ' + (i + 1) + ' 条依据缺少出处');
      });

      // 指标结构：[key, 名称, 目标值, 单位, 说明]
      (s.metrics || []).forEach(function (m, i) {
        if (typeof m[0] !== 'string' || typeof m[2] !== 'number' || !m[3]) {
          problems.push('环节 ' + s.id + ' 第 ' + (i + 1) + ' 个指标结构错误');
        }
      });

      // 提示词必须是 [标题, 正文] 二元组
      (s.prompts || []).forEach(function (p, i) {
        if (!p[0] || !p[1]) problems.push('环节 ' + s.id + ' 第 ' + (i + 1) + ' 条提示词结构错误');
      });
    });

    var dup = {};
    TW.progress.allItemIds().forEach(function (id) {
      if (dup[id]) problems.push('清单条目 id 重复：' + id);
      dup[id] = true;
    });

    // 提示词库是独立于六环节的横向工具，单独自检
    if (TW.data.validatePromptLib) {
      TW.data.validatePromptLib().forEach(function (x) { problems.push(x); });
    } else {
      problems.push('缺少提示词库数据（scripts/data/promptlib.js 未加载）');
    }

    return problems;
  }

  TW.data.validate = validate;
})(globalThis.TW || (globalThis.TW = {}));
