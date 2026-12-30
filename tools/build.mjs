#!/usr/bin/env node
/**
 * 构建脚本：把 src/ 下的模块化源码内联成 dist/index.html 单文件。
 *
 * 为什么需要：分发时一个文件最省事，双击即可打开，不依赖目录结构。
 * 源码仍然保持模块化，可读可测。
 *
 * 零依赖：只用 Node 内置模块。
 * 加载顺序从 src/index.html 的 <link>/<script> 标签读取，不另建清单。
 *
 * 用法：
 *   node tools/build.mjs          构建
 *   node tools/build.mjs --check  只校验 dist 是否与源码一致（CI 用）
 */

import { readFile, writeFile, mkdir, access } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const SRC = join(ROOT, 'src');
const DIST = join(ROOT, 'dist');
const ENTRY = join(SRC, 'index.html');
const OUT = join(DIST, 'index.html');

const CHECK_ONLY = process.argv.includes('--check');

const exists = (p) => access(p).then(() => true, () => false);

/** 读取 src/index.html 声明的资源顺序 */
async function readManifest() {
  const html = await readFile(ENTRY, 'utf8');

  const styles = [...html.matchAll(/<link\s+rel="stylesheet"\s+href="([^"]+)"\s*>/g)]
    .map((m) => m[1]);
  const scripts = [...html.matchAll(/<script\s+src="([^"]+)"\s*><\/script>/g)]
    .map((m) => m[1]);

  if (!styles.length) throw new Error('src/index.html 中未找到样式表声明');
  if (!scripts.length) throw new Error('src/index.html 中未找到脚本声明');

  return { html, styles, scripts };
}

/** 校验清单里的文件都存在，且顺序无重复 */
async function verifyManifest({ styles, scripts }) {
  const problems = [];
  const seen = new Set();

  for (const list of [styles, scripts]) {
    for (const rel of list) {
      if (seen.has(rel)) problems.push(`重复声明：${rel}`);
      seen.add(rel);
      if (!(await exists(join(SRC, rel)))) problems.push(`文件不存在：${rel}`);
    }
  }
  return problems;
}

function banner(kind, rel) {
  return `\n/* ---- ${kind}: ${rel} ---- */\n`;
}

async function build() {
  const { html, styles, scripts } = await readManifest();

  const problems = await verifyManifest({ styles, scripts });
  if (problems.length) {
    throw new Error('清单校验失败：\n  - ' + problems.join('\n  - '));
  }

  let out = html;

  // 样式：把每个 <link> 换成 <style> 内联
  for (const rel of styles) {
    const css = await readFile(join(SRC, rel), 'utf8');
    const tag = `<link rel="stylesheet" href="${rel}">`;
    if (!out.includes(tag)) throw new Error(`未找到样式标签：${tag}`);
    out = out.replace(tag, () => `<style>${banner('css', rel)}${css}</style>`);
  }

  // 脚本：把每个 <script src> 换成 <script> 内联
  for (const rel of scripts) {
    const js = await readFile(join(SRC, rel), 'utf8');
    const tag = `<script src="${rel}"></script>`;
    if (!out.includes(tag)) throw new Error(`未找到脚本标签：${tag}`);
    out = out.replace(tag, () => `<script>${banner('js', rel)}${js}</script>`);
  }

  // 交付文件里去掉开发期注释里的构建说明，保留运行所需内容
  out = out.replace(/<!--[\s\S]*?-->\n?/g, '');

  if (out.includes('src="scripts/') || out.includes('href="styles/')) {
    throw new Error('内联不完整：产物中仍存在外部资源引用');
  }

  return { out, styles, scripts };
}

async function main() {
  const { out, styles, scripts } = await build();
  const digest = createHash('sha256').update(out).digest('hex').slice(0, 12);

  if (CHECK_ONLY) {
    if (!(await exists(OUT))) {
      console.error('✗ dist/index.html 不存在，请先执行 npm run build');
      process.exit(1);
    }
    const cur = await readFile(OUT, 'utf8');
    const curDigest = createHash('sha256').update(cur).digest('hex').slice(0, 12);
    if (curDigest !== digest) {
      console.error(`✗ dist/index.html 与源码不一致（dist ${curDigest} ≠ src ${digest}）`);
      console.error('  请执行 npm run build 重新构建');
      process.exit(1);
    }
    console.log(`✓ dist/index.html 与源码一致（${curDigest}）`);
    return;
  }

  await mkdir(DIST, { recursive: true });
  await writeFile(OUT, out, 'utf8');

  console.log(`✓ 构建完成 dist/index.html`);
  console.log(`  样式 ${styles.length} 个 · 脚本 ${scripts.length} 个`);
  console.log(`  体积 ${(Buffer.byteLength(out, 'utf8') / 1024).toFixed(1)} KB · sha256 ${digest}`);
}

main().catch((err) => {
  console.error('✗ 构建失败：' + err.message);
  process.exit(1);
});
