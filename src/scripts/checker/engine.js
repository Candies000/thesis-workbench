/* ==========================================================================
   自查引擎
   --------------------------------------------------------------------------
   职责：把原始输入规整成规则函数需要的上下文 v，按检查类型筛选规则，
   逐条执行并汇总结果。引擎本身不含任何规则逻辑，也不碰 DOM。
   ========================================================================== */

(function (TW) {
  'use strict';

  var CHECK_TYPES = {
    body: { label: '正文', target: TW.config.goal.fullWords },
    abstract: { label: '摘要', target: TW.config.goal.abstractWords },
    refs: { label: '参考文献', target: TW.config.goal.fullWords }
  };

  /**
   * 构造规则上下文。
   * @param {{title?:string, text?:string, type?:string, target?:number}} input
   */
  function buildContext(input) {
    input = input || {};
    var text = input.text || '';
    return {
      text: text,
      title: input.title || '',
      lines: text.split('\n'),
      paragraphs: TW.dom.splitParagraphs(text),
      cjk: TW.dom.countCjk(text),
      words: TW.dom.countWords(text),
      target: input.target || CHECK_TYPES[input.type || 'body'].target,
      isAbstract: input.type === 'abstract',
      isRefs: input.type === 'refs'
    };
  }

  /** 按检查类型决定哪些规则分类生效 */
  function activeCategories(type) {
    if (type === 'refs') return ['cite', 'punct'];
    if (type === 'abstract') return ['title', 'punct', 'cite', 'style', 'fig', 'abs', 'kw'];
    return ['title', 'punct', 'cite', 'style', 'fig', 'kw', 'len'];
  }

  /**
   * 执行检查。
   * @returns {{hits:Array<{lv:string,t:string,msg:string}>, stats:object}}
   */
  function run(input) {
    var v = buildContext(input);
    var cats = activeCategories(input && input.type);
    var hits = [];

    TW.checker.rules.forEach(function (r) {
      if (cats.indexOf(r.k) === -1) return;
      var msg = r.f(v);
      if (msg) hits.push({ lv: r.lv, t: r.t, msg: msg });
    });

    return {
      hits: hits,
      stats: {
        cjk: v.cjk,
        words: v.words,
        paragraphs: v.paragraphs.length,
        lines: v.lines.length,
        bad: hits.filter(function (h) { return h.lv === 'bad'; }).length,
        warn: hits.filter(function (h) { return h.lv === 'warn'; }).length
      }
    };
  }

  TW.checker = TW.checker || {};
  TW.checker.types = CHECK_TYPES;
  TW.checker.buildContext = buildContext;
  TW.checker.activeCategories = activeCategories;
  TW.checker.run = run;
})(globalThis.TW || (globalThis.TW = {}));
