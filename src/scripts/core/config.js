/* ==========================================================================
   运行配置
   --------------------------------------------------------------------------
   src/index.html 与 dist/index.html 位于同一层级（各自在项目根下一级），
   因此这里的相对路径对两个入口都成立，构建时无需注入或改写。

   若将来改变目录层级，只需改这一个文件。
   ========================================================================== */

(function (TW) {
  'use strict';

  TW.config = TW.config || {};

  TW.config.assetBase = '../assets/templates/';   // Word 模板
  TW.config.docsBase  = '../../华航毕业论文资料/';  // 官网资料原件

  /* ------------------------------------------------------------------------
     两种打开方式下的资源地址
     ------------------------------------------------------------------------
     file:// 双击打开：相对路径直接命中磁盘上的目录（上面的两个 base）。
     http(s) 打开（经 server/run.py 提供的服务）：浏览器会把 `../../` 收敛到
     站点根目录，相对路径失效，必须改走服务端路由，否则点击后只会看到
     {"detail":"Not Found"}。

     servedByApi 由启动时探测 /api/health 决定：探测成功才切到服务端路由，
     这样把 dist 挂到别的静态服务器上时仍退回相对路径。
     ------------------------------------------------------------------------ */
  TW.config.serverBase = {
    docx: '/assets/templates/',
    pdf: '/materials/'
  };
  TW.config.servedByApi = false;

  /** 按打开方式解析资源前缀 */
  TW.config.baseFor = function (kind, fallback) {
    if (TW.config.servedByApi && TW.config.serverBase[kind]) {
      return TW.config.serverBase[kind];
    }
    return fallback;
  };

  TW.config.goal = {
    fullWords: 12000,       // 人文社科类全文约 1.2 万字
    abstractWords: 800,     // 中文摘要上限
    conclusionWords: 800,   // 结论一般 800 字左右
    titleMaxLen: 25,        // 题目上限 25 字
    similarityPass: 30,     // 全文总相似比 <30% 通过
    similarityExcellent: 15 // 去除引用后 ≤15% 可申报优秀
  };

  TW.config.activeRuleSet = null;
  TW.config.applyRuleSet = function (ruleSet) {
    if (!ruleSet || !ruleSet.metrics) return;
    Object.keys(ruleSet.metrics).forEach(function (key) {
      var value = Number(ruleSet.metrics[key]);
      if (Number.isFinite(value)) TW.config.goal[key] = value;
    });
    TW.config.activeRuleSet = ruleSet;
  };

  TW.config.officialSites = {
    jwc: 'https://jwc.nciae.edu.cn/',
    jgxy: 'https://jgxy.nciae.edu.cn/',
    vgms: 'https://vgms.fanyu.com/'
  };
})(globalThis.TW || (globalThis.TW = {}));
