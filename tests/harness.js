/**
 * 测试基座：在 Node 中加载 src/ 的浏览器脚本。
 *
 * 做法：读取 src/index.html 的 <script src> 顺序（即依赖顺序），
 * 在一个带最小 DOM 桩的 vm 上下文里依次执行。不引入 jsdom 等外部依赖。
 *
 * DOM 桩的取舍：
 * - 只预注册外壳元素（main / nav / toast 等），其余 id 一律返回 null，
 *   与真实浏览器行为一致，这样代码里 `if (!el) return` 的保护才会被真正验证到；
 * - innerHTML 只做字符串记录，不解析子节点，因此测试断言的是
 *   「渲染出的 HTML 字符串」，而不是 DOM 树。
 */

import { readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
export const SRC = join(ROOT, 'src');
export const ROOT_DIR = ROOT;

/** 外壳上真实存在的元素 id */
const SHELL_IDS = ['main', 'nav', 'toast', 'todayPill', 'totPct', 'totBar', 'totHint', 'imp', 'imp2'];

function makeEl(id) {
  const classes = new Set();
  const el = {
    id,
    innerHTML: '',
    textContent: '',
    value: '',
    checked: false,
    style: {},
    dataset: {},
    className: '',
    children: [],
    classList: {
      add: (c) => classes.add(c),
      remove: (c) => classes.delete(c),
      toggle: (c, on) => { if (on === undefined) { classes.has(c) ? classes.delete(c) : classes.add(c); } else if (on) classes.add(c); else classes.delete(c); },
      contains: (c) => classes.has(c)
    },
    addEventListener() {},
    appendChild(child) { this.children.push(child); return child; },
    remove() {},
    select() {},
    click() {},
    querySelector: () => null,
    querySelectorAll: () => [],
    closest: () => null,
    previousElementSibling: null,
    firstElementChild: { style: {} },
    get innerText() { return this.textContent || this.innerHTML; }
  };
  return el;
}

/**
 * 创建一个已加载全部脚本的沙箱。
 * @param {{seed?:Object<string,string>}} [opts] seed 为加载前预置的 localStorage 内容，
 *        用于测试数据迁移、损坏数据等场景。
 * @returns {{TW:object, sandbox:object, el:(id:string,register?:boolean)=>object, storage:Map}}
 */
export function loadApp(opts = {}) {
  const registry = new Map();
  SHELL_IDS.forEach((id) => registry.set(id, makeEl(id)));

  const storage = new Map(Object.entries(opts.seed || {}));

  const sandbox = {
    console,
    setTimeout, clearTimeout, setInterval, clearInterval,
    Date, JSON, Math, RegExp, Array, Object, String, Number, Boolean, Error,
    Promise, Symbol, Map, Set,
    parseFloat, parseInt, isNaN, isFinite,
    encodeURIComponent, decodeURIComponent,
    Blob: class Blob { constructor(parts) { this.parts = parts; } },
    URL: { createObjectURL: () => 'blob:stub', revokeObjectURL() {} },
    FileReader: class FileReader { readAsText() {} },
    confirm: () => false,
    alert: () => {}
  };

  sandbox.globalThis = sandbox;
  sandbox.window = sandbox;
  sandbox.navigator = { clipboard: { writeText: () => Promise.resolve() } };
  sandbox.scrollTo = () => {};
  sandbox.localStorage = {
    getItem: (k) => (storage.has(k) ? storage.get(k) : null),
    setItem: (k, v) => storage.set(k, String(v)),
    removeItem: (k) => storage.delete(k)
  };

  sandbox.document = {
    readyState: 'complete',
    body: makeEl('body'),
    getElementById: (id) => registry.get(id) || null,
    querySelector: () => null,
    querySelectorAll: () => [],
    createElement: (tag) => makeEl(tag),
    addEventListener() {}
  };

  vm.createContext(sandbox);

  const html = readFileSync(join(SRC, 'index.html'), 'utf8');
  const order = [...html.matchAll(/<script\s+src="([^"]+)"\s*><\/script>/g)].map((m) => m[1]);
  if (!order.length) throw new Error('src/index.html 中未找到脚本声明');

  for (const rel of order) {
    const code = readFileSync(join(SRC, rel), 'utf8');
    vm.runInContext(code, sandbox, { filename: rel });
  }

  return {
    TW: sandbox.TW,
    sandbox,
    storage,
    order,
    /** 取已注册元素；register=true 时按需创建（用于表单类测试） */
    el(id, register = false) {
      if (!registry.has(id) && register) registry.set(id, makeEl(id));
      return registry.get(id) || null;
    }
  };
}

/** 判断启动是否成功：boot 失败时会把错误写进 #main */
export function bootOk(app) {
  const main = app.el('main');
  return !(main && main.innerHTML.includes('启动失败'));
}

/**
 * 把沙箱里的值转成主 realm 的普通对象。
 * vm 上下文里的数组/对象原型与测试文件不同源，assert.deepEqual（严格模式）
 * 会因原型不同而失败，即使内容完全一致。断言前统一过一遍 JSON 即可。
 */
export function plain(v) {
  return JSON.parse(JSON.stringify(v));
}

/** 归一化 HTML 便于比对：去掉多余空白 */
export function squash(html) {
  return String(html).replace(/\s+/g, ' ').trim();
}
