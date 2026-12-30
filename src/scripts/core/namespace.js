/* ==========================================================================
   命名空间根
   --------------------------------------------------------------------------
   全站采用「经典脚本 + 全局命名空间」模式，而非 ES Modules。
   原因：本平台需要能被双击以 file:// 协议直接打开，浏览器对 file:// 下的
   ES Module 有 CORS 限制，模块化脚本会加载失败。经典脚本无此限制。

   约定：
   - 每个源文件是一个 IIFE，接收 globalThis.TW 作为参数；
   - 文件内部一律 'use strict'；
   - 加载顺序由 src/index.html 的 <script> 标签顺序唯一决定，
     tools/build.mjs 与 tests/harness.js 都从那里读取顺序，不要另建清单。
   ========================================================================== */

(function (root) {
  'use strict';

  var TW = root.TW || (root.TW = {});

  TW.version = '2.2.0';

  /* 数据容器：各 data 模块向内注册，顺序即加载顺序 */
  TW.data = TW.data || {};
  TW.data.stages = TW.data.stages || [];

  /* 页面渲染器注册表：key 为页面 id，value 为返回 HTML 字符串的函数 */
  TW.pages = TW.pages || {};

  /* 应用层：导航、路由、启动 */
  TW.app = TW.app || {};

  TW.config = TW.config || {};
})(globalThis);
