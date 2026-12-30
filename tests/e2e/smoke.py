# -*- coding: utf-8 -*-
"""
端到端冒烟测试（真实浏览器）。

用法：
    python tests/e2e/smoke.py            # 只测 dist
    python tests/e2e/smoke.py --compare  # 同时与 _legacy 单文件版本做结构等价性比对

依赖：playwright（pip install playwright && python -m playwright install chromium）
本脚本不在 npm test 里默认执行，因为它需要浏览器环境；
CI 里如需执行，用 npm run test:e2e。
"""

import sys
import os
import re
from urllib.parse import unquote

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DIST = os.path.join(ROOT, 'dist', 'index.html')
SRC = os.path.join(ROOT, 'src', 'index.html')
LEGACY = os.path.join(ROOT, '_legacy', 'index.html')

PAGES = ['overview', 'timeline', 'proposal', 'review', 'translate',
         'midterm', 'polish', 'final', 'aiwrite', 'promptlib', 'checker', 'rules', 'files']

# aiwrite 是 2.1.0 新增页，旧版没有，等价性比对时跳过
COMPARE_PAGES = [p for p in PAGES if p not in ('aiwrite', 'promptlib')]

fails = []

# AI 写作页在服务未启动时会去探测本地端口，浏览器必然记一条连接失败。
# 这属于「服务离线」的预期表现，不算页面缺陷，统计报错时排除掉。
EXPECTED_NOISE = ('ERR_CONNECTION_REFUSED', 'Failed to fetch')


def is_noise(msg):
    return any(k in msg for k in EXPECTED_NOISE)


def real_errors(errors):
    return [e for e in errors if not is_noise(e)]


def check(name, cond, detail=''):
    if cond:
        print(f'  ok   {name}')
    else:
        print(f'  FAIL {name}' + (f' :: {detail}' if detail else ''))
        fails.append(name)


def file_url(path):
    return 'file:///' + os.path.abspath(path).replace('\\', '/')


def collect(page):
    """收集一个页面的结构指纹，用于等价性比对。"""
    return page.evaluate("""() => {
      const main = document.getElementById('main');
      return {
        ckIds: [...main.querySelectorAll('ul.ck input[type=checkbox]')]
                 .map(e => e.dataset.id).sort(),
        srcCount: main.querySelectorAll('.src').length,
        promptCount: main.querySelectorAll('.prompt').length,
        metricCount: main.querySelectorAll('.metric').length,
        tplCount: main.querySelectorAll('a.tpl').length,
        headings: [...main.querySelectorAll('h2, h3')].map(e => e.innerText.trim()),
        textLen: main.innerText.length
      };
    }""")


def run_smoke(pw, label, path):
    print(f'\n=== {label} ===')
    errors = []
    browser = pw.chromium.launch()
    page = browser.new_page(viewport={'width': 1400, 'height': 1000})
    page.on('console', lambda m: errors.append(f'{m.type}: {m.text}') if m.type == 'error' else None)
    page.on('pageerror', lambda e: errors.append(f'pageerror: {e}'))

    page.goto(file_url(path))
    page.wait_for_timeout(700)

    check('页面启动无 JS 报错', not real_errors(errors), '; '.join(real_errors(errors)[:3]))
    check('外壳渲染完成', page.locator('#main').inner_text().strip() != '')
    check('侧栏导航渲染', page.locator('#nav .nav').count() == 13,
          f"实际 {page.locator('#nav .nav').count()} 个")

    # 逐页巡检
    for pid in PAGES:
        page.evaluate(f"TW.app.go('{pid}')")
        page.wait_for_timeout(160)
        txt = page.locator('#main').inner_text()
        check(f'页面 {pid} 渲染', len(txt) > 100, f'内容仅 {len(txt)} 字')

    # 清单项数与数据一致
    page.evaluate("TW.app.go('proposal')")
    page.wait_for_timeout(200)
    n_dom = page.locator('ul.ck input[type=checkbox]').count()
    n_data = page.evaluate("TW.progress.stage('proposal').tot")
    check('开题清单项数与数据一致', n_dom == n_data, f'DOM {n_dom} vs 数据 {n_data}')

    # 勾选 → 计数 → 刷新后保留
    page.evaluate("localStorage.clear()")
    page.reload()
    page.wait_for_timeout(600)
    page.evaluate("TW.app.go('proposal')")
    page.wait_for_timeout(200)
    boxes = page.locator('ul.ck input[type=checkbox]')
    for i in range(5):
        boxes.nth(i).click()
    page.wait_for_timeout(250)
    cnt = page.locator('#cnt-proposal').inner_text()
    check('勾选后环节计数更新', cnt.startswith('5 /'), f'实际「{cnt}」')
    tot = page.locator('#totPct').inner_text()
    check('总进度更新', tot != '0%', f'实际「{tot}」')

    page.reload()
    page.wait_for_timeout(600)
    page.evaluate("TW.app.go('proposal')")
    page.wait_for_timeout(250)
    cnt2 = page.locator('#cnt-proposal').inner_text()
    check('刷新后勾选保留', cnt2.startswith('5 /'), f'实际「{cnt2}」')

    # 指标判定
    page.locator('.metric input').first.fill('18')
    page.wait_for_timeout(200)
    st = page.locator('.metric .st').first.inner_text()
    check('指标达标判定', '达标' in st, f'实际「{st}」')
    page.locator('.metric input').first.fill('40')
    page.wait_for_timeout(200)
    st2 = page.locator('.metric .st').first.inner_text()
    check('指标超限判定', '未达标' in st2, f'实际「{st2}」')

    # AI 写作页：服务未启动时必须给出启动指引而不是白屏
    page.evaluate("TW.app.go('aiwrite')")
    page.wait_for_timeout(900)
    txt_ai = page.locator('#main').inner_text()
    check('AI 写作页渲染', len(txt_ai) > 200, f'内容仅 {len(txt_ai)} 字')
    # 服务可能正在运行（页面显示在线），也可能没启动（页面给出启动指引），两种都算正常
    online = 'AI 写作服务在线' in txt_ai
    check('AI 写作页给出在线状态或启动指引',
          online or 'python server/run.py' in txt_ai,
          '既没显示在线也没给出启动命令')
    check('AI 写作页声明不编造文献', '不会编造' in txt_ai)
    check('AI 写作页显示六步流程',
          all(k in txt_ai for k in ['题目与大纲', '逐章写作', '中英文摘要', '导出']))

    # 提示词库：17 条、护栏齐全、筛选可用
    page.evaluate("TW.app.go('promptlib')")
    page.wait_for_timeout(500)
    txt_pl = page.locator('#main').inner_text()
    check('提示词库渲染 17 条', page.locator('#main .pl-item').count() == 17,
          f"实际 {page.locator('#main .pl-item').count()} 条")
    check('提示词库标注来源', 'awesome-ai-research-writing' in txt_pl)
    check('提示词库说明护栏', '已内置工作台护栏' in txt_pl)
    check('提示词库分 7 组', page.locator('#main .pl-group').count() == 7,
          f"实际 {page.locator('#main .pl-group').count()} 组")

    # 护栏必须出现在每条的正文里
    guard_ok = page.evaluate("""() => {
      const items = [...document.querySelectorAll('#main .pl-item pre')];
      return items.length === 17 && items.every(p => p.innerText.includes('工作台护栏'));
    }""")
    check('每条提示词都含工作台护栏', guard_ok)

    # 关键词筛选
    page.fill('#plSearch', '去 AI 味')
    page.wait_for_timeout(300)
    vis_kw = page.locator('#main .pl-item:visible').count()
    check('关键词筛选生效', 0 < vis_kw < 17, f"可见 {vis_kw} 条")

    page.fill('#plSearch', '绝不存在的关键词xyz')
    page.wait_for_timeout(300)
    check('无命中时全部隐藏', page.locator('#main .pl-item:visible').count() == 0)

    page.fill('#plSearch', '')
    page.wait_for_timeout(300)
    check('清空后恢复全部', page.locator('#main .pl-item:visible').count() == 17)

    # 分组筛选
    page.locator('.pl-tab[data-g="figure"]').click()
    page.wait_for_timeout(300)
    check('分组筛选只剩一组',
          page.locator('#main .pl-group:visible').count() == 1)
    check('分组筛选条目数为 4',
          page.locator('#main .pl-item:visible').count() == 4,
          f"实际 {page.locator('#main .pl-item:visible').count()} 条")

    page.locator('.pl-tab[data-g=""]').click()
    page.wait_for_timeout(300)
    check('切回全部恢复 17 条', page.locator('#main .pl-item:visible').count() == 17)

    # 自查工具
    page.evaluate("TW.app.go('checker')")
    page.wait_for_timeout(250)
    page.get_by_text('填入示例').click()
    page.wait_for_timeout(500)
    bad = page.locator('#ckRes .r.bad').count()
    warn = page.locator('#ckRes .r.warn').count()
    check('自查工具检出严重问题', bad >= 1, f'bad={bad}')
    check('自查工具检出提示问题', warn >= 1, f'warn={warn}')
    stat = page.locator('#ckRes .stat').inner_text()
    check('自查工具显示统计', '中文字符' in stat)

    # 规则库搜索
    page.evaluate("TW.app.go('rules')")
    page.wait_for_timeout(250)
    page.locator('#ruleSearch').fill('查重')
    page.wait_for_timeout(250)
    visible = page.locator('#ruleBox .rk:visible').count()
    total = page.locator('#ruleBox .rk').count()
    check('规则库过滤生效', 0 < visible < total, f'{visible}/{total}')

    # 模板链接
    page.evaluate("TW.app.go('files')")
    page.wait_for_timeout(250)
    hrefs = page.eval_on_selector_all('a.tpl', 'els => els.map(e => e.getAttribute("href"))')
    missing = []
    for h in hrefs:
        rel = unquote(h.split('#')[0])
        if not os.path.exists(os.path.join(os.path.dirname(os.path.abspath(path)), rel)):
            missing.append(rel)
    check('模板与资料链接全部可解析', not missing, '; '.join(missing[:3]))

    # 导出
    page.evaluate("TW.io.exportData()")
    page.wait_for_timeout(300)
    check('导出功能不报错', not real_errors(errors), '; '.join(real_errors(errors)[:2]))

    browser.close()
    return real_errors(errors)


def run_compare(pw):
    """比对重构前后页面的结构指纹。"""
    print('\n=== 与 _legacy 单文件版本的结构等价性比对 ===')
    if not os.path.exists(LEGACY):
        print('  跳过：未找到 _legacy/index.html')
        return

    browser = pw.chromium.launch()

    def fingerprints(path, legacy):
        page = browser.new_page(viewport={'width': 1400, 'height': 1000})
        page.goto(file_url(path))
        page.wait_for_timeout(700)
        out = {}
        for pid in COMPARE_PAGES:
            if legacy:
                # 旧版用 click 导航
                page.evaluate("""(id) => {
                  const el = [...document.querySelectorAll('.nav')]
                    .find(e => e.getAttribute('onclick') && e.getAttribute('onclick').includes("'" + id + "'"));
                  if (el) el.click();
                }""", pid)
            else:
                page.evaluate(f"TW.app.go('{pid}')")
            page.wait_for_timeout(180)
            out[pid] = collect(page)
        page.close()
        return out

    new = fingerprints(DIST, False)
    old = fingerprints(LEGACY, True)

    for pid in COMPARE_PAGES:
        a, b = new[pid], old[pid]
        check(f'{pid} 清单项一致', a['ckIds'] == b['ckIds'],
              f"新 {len(a['ckIds'])} vs 旧 {len(b['ckIds'])}")
        check(f'{pid} 依据块数量一致', a['srcCount'] == b['srcCount'],
              f"新 {a['srcCount']} vs 旧 {b['srcCount']}")
        check(f'{pid} 提示词数量一致', a['promptCount'] == b['promptCount'],
              f"新 {a['promptCount']} vs 旧 {b['promptCount']}")
        check(f'{pid} 模板卡数量一致', a['tplCount'] == b['tplCount'],
              f"新 {a['tplCount']} vs 旧 {b['tplCount']}")

    browser.close()


def main():
    if not os.path.exists(DIST):
        print('✗ 未找到 dist/index.html，请先执行 npm run build')
        sys.exit(1)

    with sync_playwright() as pw:
        run_smoke(pw, 'dist 单文件产物', DIST)
        if '--src' in sys.argv:
            run_smoke(pw, 'src 源码入口', SRC)
        if '--compare' in sys.argv:
            run_compare(pw)

    print('\n' + ('✗ %d 项失败' % len(fails) if fails else '✓ 全部通过'))
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
