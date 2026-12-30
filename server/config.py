# -*- coding: utf-8 -*-
"""AI 写作服务的运行配置。

模型密钥优先取进程环境变量，其次取下列 .env（先到先得，不覆盖已有环境变量）：

1. server/.env            本项目自己的配置（推荐，复制 server/.env.example）
2. <项目根>/.env
3. D:\\AIWrite\\.env      复用 AIWrite 已有配置

因此只要 D:\\AIWrite\\.env 还在，本服务开箱即用，不必重复填密钥。
"""
from __future__ import annotations

import os
import json
import secrets
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

ENV_CANDIDATES = [
    HERE / '.env',
    ROOT / '.env',
    Path(r'D:\AIWrite\.env'),
]


def _load_env_files() -> str | None:
    """把 .env 里尚未设置的变量补进 os.environ，返回实际生效的文件路径。"""
    for path in ENV_CANDIDATES:
        if not path.exists():
            continue
        try:
            text = path.read_text(encoding='utf-8', errors='ignore')
        except OSError:
            continue
        for raw in text.splitlines():
            line = raw.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            key, val = line.split('=', 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val
        return str(path)
    return None


ENV_SOURCE = _load_env_files()
MODEL_CONFIG_PATH = HERE / 'model-config.json'
try:
    RUNTIME_MODELS: dict[str, dict[str, str]] = json.loads(MODEL_CONFIG_PATH.read_text(encoding='utf-8'))
except (OSError, ValueError, TypeError):
    RUNTIME_MODELS = {}


@dataclass(frozen=True)
class ModelConfig:
    """一个 OpenAI 兼容模型端点。"""
    role: str            # thinking / writing
    base_url: str
    api_key: str
    model: str

    @property
    def ready(self) -> bool:
        return bool(self.base_url and self.api_key and self.model)

    def public(self) -> dict:
        """给前端看的脱敏信息，绝不包含 api_key。"""
        return {
            'role': self.role,
            'base_url': self.base_url,
            'model': self.model,
            'ready': self.ready,
            'key_len': len(self.api_key),
        }


def _cfg(role: str, prefix: str) -> ModelConfig:
    override = RUNTIME_MODELS.get(role, {})
    return ModelConfig(
        role=role,
        base_url=override.get('base_url', os.environ.get(f'{prefix}_BASE_URL', '')).rstrip('/'),
        api_key=override.get('api_key', os.environ.get(f'{prefix}_API_KEY', '')),
        model=override.get('model', os.environ.get(f'{prefix}_MODEL', '')),
    )


def set_model(role: str, base_url: str, api_key: str, model: str) -> None:
    RUNTIME_MODELS[role] = {'base_url': base_url.rstrip('/'), 'api_key': api_key, 'model': model}
    try:
        MODEL_CONFIG_PATH.write_text(json.dumps(RUNTIME_MODELS, ensure_ascii=False, indent=2), encoding='utf-8')
    except OSError:
        pass


def thinking_config() -> ModelConfig:
    """思考模型：负责规划章节、生成摘要。"""
    return _cfg('thinking', 'THINKING')


def writing_config() -> ModelConfig:
    """写作模型：负责逐章写正文、润色、翻译英文摘要。"""
    return _cfg('writing', 'WRITING')


def max_tokens() -> int:
    try:
        return int(os.environ.get('AIWRITE_LLM_MAX_TOKENS', '8000'))
    except ValueError:
        return 8000


def temperature() -> float:
    try:
        return float(os.environ.get('AIWRITE_LLM_TEMPERATURE', '0.3'))
    except ValueError:
        return 0.3


def timeout_seconds() -> float:
    try:
        return float(os.environ.get('AIWRITE_LLM_TIMEOUT', '600'))
    except ValueError:
        return 600.0


def projects_dir() -> Path:
    """项目 JSON 的存放目录，可用 AIWRITE_PROJECTS_DIR 覆盖。"""
    d = Path(os.environ.get('AIWRITE_PROJECTS_DIR', str(HERE / 'projects')))
    d.mkdir(parents=True, exist_ok=True)
    return d


def exports_dir() -> Path:
    d = Path(os.environ.get('AIWRITE_EXPORTS_DIR', str(HERE / 'exports')))
    d.mkdir(parents=True, exist_ok=True)
    return d


def status() -> dict:
    t, w = thinking_config(), writing_config()
    return {
        'env_source': ENV_SOURCE,
        'thinking': t.public(),
        'writing': w.public(),
        'ready': t.ready and w.ready,
        'max_tokens': max_tokens(),
        'temperature': temperature(),
    }


def user_templates_dir() -> Path:
    d = Path(os.environ.get('AIWRITE_TEMPLATES_DIR', str(HERE / 'user_templates')))
    d.mkdir(parents=True, exist_ok=True)
    return d


def rule_sources_dir() -> Path:
    d = Path(os.environ.get('AIWRITE_RULE_SOURCES_DIR', str(HERE / 'rule_sources')))
    d.mkdir(parents=True, exist_ok=True)
    return d


def versions_dir() -> Path:
    d = Path(os.environ.get('AIWRITE_VERSIONS_DIR', str(HERE / 'versions')))
    d.mkdir(parents=True, exist_ok=True)
    return d


def auth_enabled() -> bool:
    return os.environ.get('AIWRITE_AUTH_ENABLED', '').lower() in {'1', 'true', 'yes', 'on'}


def access_token() -> str:
    value = os.environ.get('AIWRITE_ACCESS_TOKEN', '')
    path = HERE / 'access-token.txt'
    if value:
        return value
    if auth_enabled() and path.exists():
        return path.read_text(encoding='utf-8').strip()
    if auth_enabled():
        value = secrets.token_urlsafe(32)
        path.write_text(value, encoding='utf-8')
        return value
    return ''
