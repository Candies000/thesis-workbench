/* ==========================================================================
   DOM 与通用工具
   ========================================================================== */

(function (TW) {
  'use strict';

  var ESC_MAP = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' };

  /** HTML 转义，用于把用户输入安全地拼进模板字符串 */
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return ESC_MAP[c]; });
  }

  function byId(id) { return document.getElementById(id); }

  function all(sel, root) {
    return Array.prototype.slice.call((root || document).querySelectorAll(sel));
  }

  var toastTimer = null;

  function toast(msg) {
    var el = byId('toast');
    if (!el) return;
    el.textContent = msg;
    el.classList.add('on');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { el.classList.remove('on'); }, 1700);
  }

  /** 复制文本，优先用异步剪贴板 API，失败回退到 execCommand */
  function copy(text, okMsg) {
    var done = function () { toast(okMsg || '已复制到剪贴板'); };
    var fallback = function () {
      var ta = document.createElement('textarea');
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand('copy'); done(); } catch (e) { toast('复制失败，请手动选中复制'); }
      ta.remove();
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, fallback);
    } else {
      fallback();
    }
  }

  /** 复制某个元素的可见文本 */
  function copyEl(id) { copy(byId(id).innerText); }

  /** 统计中文字符数（CJK 统一表意文字） */
  function countCjk(text) {
    return (String(text).match(/[一-龥]/g) || []).length;
  }

  /** 统计英文单词数 */
  function countWords(text) {
    return (String(text).match(/[A-Za-z]+/g) || []).length;
  }

  /** 按空行切分段落 */
  function splitParagraphs(text) {
    return String(text).split(/\n\s*\n/).filter(function (p) { return p.trim(); });
  }

  TW.dom = {
    esc: esc,
    byId: byId,
    all: all,
    toast: toast,
    copy: copy,
    copyEl: copyEl,
    countCjk: countCjk,
    countWords: countWords,
    splitParagraphs: splitParagraphs
  };
})(globalThis.TW || (globalThis.TW = {}));
