# -*- coding: utf-8 -*-
"""启动 AI 写作服务。

    python server/run.py                 # http://127.0.0.1:8765
    python server/run.py --port 9000
    python server/run.py --host 0.0.0.0  # 局域网共享（谨慎）
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description='毕业论文 AI 写作服务')
    ap.add_argument('--host', default='127.0.0.1')
    ap.add_argument('--port', type=int, default=8765)
    ap.add_argument('--reload', action='store_true', help='开发期热重载')
    args = ap.parse_args()

    st = config.status()
    print('=' * 60)
    print('  毕业论文 AI 写作服务')
    print('=' * 60)
    print(f'  配置来源 : {st["env_source"] or "（未找到 .env，仅用进程环境变量）"}')
    for role in ('thinking', 'writing'):
        c = st[role]
        flag = '✓' if c['ready'] else '✗'
        print(f'  {role:8s} : {flag} {c["model"] or "(未设置)"} @ {c["base_url"] or "(未设置)"}')
    if not st['ready']:
        print()
        print('  ⚠ 模型未配置完整。复制 server/.env.example 为 server/.env 并填入：')
        print('    THINKING_BASE_URL / THINKING_API_KEY / THINKING_MODEL')
        print('    WRITING_BASE_URL  / WRITING_API_KEY  / WRITING_MODEL')
        print('  （若 D:\\AIWrite\\.env 存在，会自动复用其中的配置）')
    print()
    print(f'  工作台   : http://{args.host}:{args.port}/')
    print(f'  接口文档 : http://{args.host}:{args.port}/docs')
    print('=' * 60)

    import uvicorn
    uvicorn.run('app:app', host=args.host, port=args.port, reload=args.reload,
                app_dir=str(Path(__file__).resolve().parent))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
