/**
 * 构建产物测试：确认 dist 与源码一致、单文件自包含、资源路径可解析。
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { readFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';
import { loadApp, ROOT_DIR } from './harness.js';

const DIST = join(ROOT_DIR, 'dist', 'index.html');

test('dist/index.html 存在', () => {
  assert.ok(existsSync(DIST), '未构建，请执行 npm run build');
});

test('dist 与源码一致（未忘记重新构建）', () => {
  // --check 会在不一致时以非零退出码结束
  const out = execFileSync(process.execPath, [join(ROOT_DIR, 'tools', 'build.mjs'), '--check'],
    { encoding: 'utf8' });
  assert.match(out, /与源码一致/);
});

test('dist 是自包含单文件', () => {
  const html = readFileSync(DIST, 'utf8');
  assert.ok(!/<script[^>]+src=/.test(html), '仍存在外部脚本引用');
  assert.ok(!/<link[^>]+rel="stylesheet"/.test(html), '仍存在外部样式引用');
  assert.ok(html.includes('<style>'), '缺少内联样式');
  assert.ok(html.includes('TW.data.stages.push'), '缺少环节数据');
});

test('dist 内联了全部源文件', () => {
  const src = readFileSync(join(ROOT_DIR, 'src', 'index.html'), 'utf8');
  const order = [...src.matchAll(/<script\s+src="([^"]+)"\s*><\/script>/g)].map((m) => m[1]);
  const dist = readFileSync(DIST, 'utf8');
  for (const rel of order) {
    assert.ok(dist.includes(`js: ${rel}`), `dist 缺少 ${rel} 的内联标记`);
  }
});

test('dist 中的资源相对路径可从 dist 目录解析', () => {
  const { TW } = loadApp();
  for (const t of TW.data.templates) {
    const p = join(ROOT_DIR, 'dist', TW.config.assetBase, t[0]);
    assert.ok(existsSync(p), `dist 下无法解析模板：${t[0]}`);
  }
  for (const d of TW.data.documents) {
    const p = join(ROOT_DIR, 'dist', TW.config.docsBase, d[0]);
    assert.ok(existsSync(p), `dist 下无法解析资料：${d[0]}`);
  }
});

test('src 中的资源相对路径同样可解析', () => {
  const { TW } = loadApp();
  for (const t of TW.data.templates) {
    const p = join(ROOT_DIR, 'src', TW.config.assetBase, t[0]);
    assert.ok(existsSync(p), `src 下无法解析模板：${t[0]}`);
  }
});

test('dist 体积合理（未把资料原件打进单文件）', () => {
  const size = readFileSync(DIST).length;
  assert.ok(size > 60 * 1024, `dist 过小：${size}`);
  assert.ok(size < 400 * 1024, `dist 过大：${size}`);
});
