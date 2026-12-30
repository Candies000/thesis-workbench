/* ==========================================================================
   自查规则集
   --------------------------------------------------------------------------
   规则对象结构：
     {
       k:  分类 key，用于按检查类型筛选（punct / cite / style / fig / abs / len / title）
       lv: 'bad' 严重 | 'warn' 提示
       t:  规则标题
       f:  判定函数，入参 v（见 engine.js），返回 null 表示通过，返回字符串为问题描述
     }

   判定函数必须是纯函数：只读 v，不得访问 DOM，不得修改外部状态。
   这样规则可以在 Node 里直接做单元测试。

   注意：本规则集只覆盖「可机械判定」的格式与语言硬伤，
   文字复制比无法在本地测算，只能在维普系统检测。
   ========================================================================== */

(function (TW) {
  'use strict';

  /* 判定数字区间时，需要排除按章编号的图表公式号：图3-1、表3-1、式(2-3)、附录2-3 */
  var CHAPTER_NUM_PREFIX = /[图表公式附录章节（(]\s*$/;

  /* 模板化 / AI 腔表述：命中越多、密度越高越可疑 */
  var CLICHE = [
    '随着.{0,12}的不断发展', '综上所述', '值得注意的是', '具有重要意义',
    '提供了新的思路', '在.{0,8}背景下', '不仅.{0,10}而且', '总而言之'
  ];

  /* 口语化表述 */
  var COLLOQUIAL = [
    '其实', '说实话', '众所周知', '很大程度上来说', '我们知道', '不难发现', '显而易见地'
  ];

  var RULES = [
    /* ---------------- 题目 ---------------- */
    {
      k: 'title', lv: 'bad', t: '题目不合规',
      f: function (v) {
        var s = (v.title || '').trim();
        if (!s) return null;
        var n = Array.from(s).length;
        var hasPunct = /[，。、；：？！“”‘’（）《》—\-·,.;:?!()\[\]\/\\~～]/.test(s);
        if (n > TW.config.goal.titleMaxLen) {
          return '题目 ' + n + ' 字，超出 ' + (n - TW.config.goal.titleMaxLen) + ' 字（上限 ' +
            TW.config.goal.titleMaxLen + ' 字）';
        }
        if (hasPunct) return '题目含标点符号或副标题结构，不合规';
        return null;
      }
    },

    /* ---------------- 标点 ---------------- */
    {
      k: 'punct', lv: 'warn', t: '顺序词后误用顿号',
      f: function (v) {
        var m = v.text.match(/[首先其次第一第二第三最后][、]/g);
        return m ? '发现 ' + m.length + ' 处，规范要求其后用逗号“，”不用顿号“、”：' +
          Array.from(new Set(m)).join('、') : null;
      }
    },
    {
      k: 'punct', lv: 'warn', t: '英文字母后误用顿号',
      f: function (v) {
        var m = v.text.match(/[A-Za-z]、/g);
        return m ? '发现 ' + m.length + ' 处，如“' + m[0] + '”，应改用逗号或圆点' : null;
      }
    },
    {
      k: 'punct', lv: 'warn', t: '破折号误用连续减号',
      f: function (v) {
        var m = v.text.match(/-{3,}/g);
        return m ? '发现 ' + m.length + ' 处，应使用中文破折号“——”（中文状态减号键上档键）' : null;
      }
    },
    {
      k: 'punct', lv: 'warn', t: '数字区间误用连字符或一字线',
      f: function (v) {
        if (v.isRefs) return null;   // 参考文献页码区间按 GB/T 7714 用半字线，不判
        var hit = [];
        var re = /[0-9][-—][0-9]/g;
        var m;
        while ((m = re.exec(v.text)) !== null) {
          var pre = v.text.slice(Math.max(0, m.index - 2), m.index);
          if (CHAPTER_NUM_PREFIX.test(pre)) continue;
          hit.push(m[0]);
        }
        return hit.length ? '发现 ' + hit.length + ' 处，如“' + hit.slice(0, 3).join('”“') +
          '”，应使用波浪线“～”' : null;
      }
    },
    {
      k: 'punct', lv: 'warn', t: '乘号误用星号或字母 x',
      f: function (v) {
        var m = v.text.match(/[0-9]\s*[*xX]\s*[0-9]/g);
        return m ? '发现 ' + m.length + ' 处，如“' + m[0] + '”，应使用数学符号“×”' : null;
      }
    },
    {
      k: 'punct', lv: 'warn', t: '全角数字',
      f: function (v) {
        var m = v.text.match(/[０-９]/g);
        return m ? '发现 ' + m.length + ' 处，规范要求所有数码一律半角' : null;
      }
    },
    {
      k: 'punct', lv: 'warn', t: '英文段落中出现汉语专用符号',
      f: function (v) {
        var m = v.text.match(/[A-Za-z]{3,}[^。\n]{0,40}[《》、。]/g);
        return m ? '发现 ' + m.length + ' 处，英文摘要中不得使用《》、、。' : null;
      }
    },

    /* ---------------- 引用 ---------------- */
    {
      k: 'cite', lv: 'bad', t: '引用标注位于标题行',
      f: function (v) {
        var bad = [];
        v.lines.forEach(function (ln, i) {
          if (/^\s*(第\s*\d+\s*章|\d+\.\d+(\.\d+)?\s)/.test(ln) && /\[\d+\]/.test(ln)) {
            bad.push('第' + (i + 1) + '行：' + ln.trim().slice(0, 40));
          }
        });
        return bad.length ? '发现 ' + bad.length + ' 处，规范明确“不得将引用文献标示置于各级标题处”：' +
          bad.slice(0, 3).join('；') : null;
      }
    },
    {
      k: 'cite', lv: 'warn', t: '引用标注格式可疑',
      f: function (v) {
        var m = v.text.match(/［\s*\d+\s*］|【\s*\d+\s*】|\[\s+\d+\s+\]|\[\d+\s*，\s*\d+\]|\[\d+\s*、\s*\d+\]/g);
        return m ? '发现 ' + m.length + ' 处：' + Array.from(new Set(m)).slice(0, 4).join('、') +
          '。规范要求半角中括号+阿拉伯数字，如“[1]”“[7,9]”“[11-13]”' : null;
      }
    },
    {
      k: 'cite', lv: 'warn', t: '参考文献条目格式可疑',
      f: function (v) {
        var m = v.text.match(/^\s*\d+[.、]\s*\S/gm);
        return m ? '发现 ' + m.length + ' 处以“1.”“1、”开头，参考文献序号应为半角中括号“[1]”' : null;
      }
    },

    /* ---------------- 语言风格 ---------------- */
    {
      k: 'style', lv: 'warn', t: '模板化/AI 腔表述偏多',
      f: function (v) {
        var c = 0;
        var hit = [];
        CLICHE.forEach(function (p) {
          var m = v.text.match(new RegExp(p, 'g'));
          if (m) { c += m.length; hit.push(p.replace(/\.\{[^}]*\}/g, '…')); }
        });
        var perK = v.cjk ? c / (v.cjk / 1000) : 0;
        return (c >= 4 && perK >= 2.2)
          ? '命中 ' + c + ' 次（每千字 ' + perK.toFixed(1) + ' 次）：' + hit.join('、') +
            '。建议减少套话，增加具体分析'
          : null;
      }
    },
    {
      k: 'style', lv: 'warn', t: '口语化表述',
      f: function (v) {
        var hit = COLLOQUIAL.filter(function (p) { return v.text.indexOf(p) !== -1; });
        return hit.length ? '发现：' + hit.join('、') + '。学术论文应避免此类表述' : null;
      }
    },
    {
      k: 'style', lv: 'warn', t: '疑似欧化长句',
      f: function (v) {
        var sents = v.text.split(/[。！？；]/).filter(function (s) { return s.trim(); });
        var long = sents.filter(function (s) { return Array.from(s).length > 90; });
        return long.length ? '发现 ' + long.length + ' 句超过 90 字，建议拆分。示例：' +
          long[0].trim().slice(0, 48) + '…' : null;
      }
    },
    {
      k: 'style', lv: 'warn', t: '段落过长',
      f: function (v) {
        var long = v.paragraphs.filter(function (p) { return Array.from(p).length > 500; });
        return long.length ? '发现 ' + long.length + ' 段超过 500 字，建议分段' : null;
      }
    },
    {
      k: 'style', lv: 'warn', t: '重复用词',
      f: function (v) {
        var m = v.text.match(/([一-龥]{2,4})\1{2,}/g);
        return m ? '发现疑似重复：' + Array.from(new Set(m)).slice(0, 5).join('、') : null;
      }
    },

    /* ---------------- 图表 ---------------- */
    {
      k: 'fig', lv: 'warn', t: '图表引用表述缺失',
      f: function (v) {
        var hasFig = /图\s*\d+[-–]\d+/.test(v.text);
        var hasFigRef = /如图\s*\d+[-–]\d+\s*所示/.test(v.text);
        if (hasFig && !hasFigRef) return '文中出现“图X-X”编号但没有“如图X-X所示”的对应表述';
        var hasTab = /表\s*\d+[-–]\d+/.test(v.text);
        var hasTabRef = /如表\s*\d+[-–]\d+\s*所示/.test(v.text);
        if (hasTab && !hasTabRef) return '文中出现“表X-X”编号但没有“如表X-X所示”的对应表述';
        return null;
      }
    },
    {
      k: 'fig', lv: 'warn', t: '图表编号未按章编号',
      f: function (v) {
        var m = v.text.match(/(图|表)\s*\d+\s+(?![-–])/g);
        return m ? '发现 ' + m.length + ' 处，规范要求按章编号如“图2-3”：' +
          Array.from(new Set(m)).slice(0, 4).join('、') : null;
      }
    },

    /* ---------------- 摘要 ---------------- */
    {
      k: 'abs', lv: 'bad', t: '摘要中出现公式、图表或引用编号',
      f: function (v) {
        if (!v.isAbstract) return null;
        var m = v.text.match(/\[\d+\]|图\s*\d+[-–]\d+|表\s*\d+[-–]\d+|（\d+[-–]\d+）|式\s*\(?\d+[-–]\d+/g);
        return m ? '摘要中发现：' + Array.from(new Set(m)).join('、') +
          '。规范要求摘要中不使用公式、图表，不标注引用文献编号' : null;
      }
    },
    {
      k: 'abs', lv: 'bad', t: '中文摘要超过 800 字',
      f: function (v) {
        if (!v.isAbstract) return null;
        var max = TW.config.goal.abstractWords;
        return v.cjk > max ? '当前 ' + v.cjk + ' 字，超出 ' + (v.cjk - max) + ' 字' : null;
      }
    },
    {
      /* 关键词行可能出现在摘要页也可能被粘进正文区，故单列 kw 分类，
         不随 abs 分类一起被「仅摘要」过滤掉 */
      k: 'kw', lv: 'warn', t: '关键词数量不在 3～5 个',
      f: function (v) {
        var m = v.text.match(/关键词[:：]\s*([^\n]+)/);
        if (!m) return null;
        var ks = m[1].split(/[\s　、，,]+/).filter(function (x) { return x.trim(); });
        return (ks.length < 3 || ks.length > 5) ? '当前 ' + ks.length + ' 个，规范要求 3～5 个' : null;
      }
    },

    /* ---------------- 篇幅 ---------------- */
    {
      k: 'len', lv: 'warn', t: '字数偏离目标',
      f: function (v) {
        if (v.cjk < 200) return null;
        var tgt = v.target || TW.config.goal.fullWords;
        if (v.cjk < tgt * 0.85) return '当前 ' + v.cjk + ' 字，低于目标 ' + tgt + ' 字的 85%';
        if (v.cjk > tgt * 1.2) return '当前 ' + v.cjk + ' 字，高于目标 ' + tgt + ' 字的 120%';
        return null;
      }
    }
  ];

  TW.checker = TW.checker || {};
  TW.checker.rules = RULES;
})(globalThis.TW || (globalThis.TW = {}));
