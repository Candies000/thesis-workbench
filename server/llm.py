# -*- coding: utf-8 -*-
"""OpenAI 兼容模型客户端（同步实现，供 FastAPI 线程池调用）。

只依赖 httpx，不引入 AIWrite 的 rich/typer/jinja2。
支持 DeepSeek / Kimi / 豆包 / 通义等任何 `/chat/completions` 端点。
"""
from __future__ import annotations

import json
import time

import httpx

import config


class LLMError(RuntimeError):
    """模型调用失败，message 直接展示给用户。"""


def _post(cfg: config.ModelConfig, messages: list[dict],
          max_tokens: int | None = None,
          temperature: float | None = None) -> dict:
    if not cfg.ready:
        raise LLMError(
            f'{cfg.role} 模型未配置：请在 server/.env 中设置 '
            f'{cfg.role.upper()}_BASE_URL / {cfg.role.upper()}_API_KEY / '
            f'{cfg.role.upper()}_MODEL')
    payload = {
        'model': cfg.model,
        'messages': messages,
        'max_tokens': max_tokens or config.max_tokens(),
        'temperature': config.temperature() if temperature is None else temperature,
        'top_p': 0.95,
    }
    headers = {
        'Authorization': f'Bearer {cfg.api_key}',
        'Content-Type': 'application/json',
    }
    url = f'{cfg.base_url}/chat/completions'
    try:
        with httpx.Client(timeout=config.timeout_seconds()) as client:
            resp = client.post(url, headers=headers, json=payload)
    except httpx.TimeoutException:
        raise LLMError(f'{cfg.role} 模型响应超时（>{config.timeout_seconds():.0f} 秒），'
                       '可稍后重试或调大 AIWRITE_LLM_TIMEOUT') from None
    except httpx.HTTPError as exc:
        raise LLMError(f'{cfg.role} 模型网络错误：{exc}') from None

    if resp.status_code >= 400:
        detail = resp.text[:400]
        raise LLMError(f'{cfg.role} 模型返回 HTTP {resp.status_code}：{detail}')
    try:
        return resp.json()
    except json.JSONDecodeError:
        raise LLMError(f'{cfg.role} 模型返回的不是 JSON：{resp.text[:200]}') from None


def chat(role: str, prompt: str, *, system: str | None = None,
         max_tokens: int | None = None,
         temperature: float | None = None) -> str:
    """发一轮对话，返回助手文本。role: 'thinking' | 'writing'。"""
    cfg = config.thinking_config() if role == 'thinking' else config.writing_config()
    messages: list[dict] = []
    if system:
        messages.append({'role': 'system', 'content': system})
    messages.append({'role': 'user', 'content': prompt})
    data = _post(cfg, messages, max_tokens, temperature)
    try:
        content = data['choices'][0]['message']['content']
    except (KeyError, IndexError, TypeError):
        raise LLMError(f'{role} 模型返回结构异常：{json.dumps(data, ensure_ascii=False)[:300]}') from None
    if not content or not content.strip():
        raise LLMError(f'{role} 模型返回空内容（可能被 max_tokens 截断，'
                       '可调大 AIWRITE_LLM_MAX_TOKENS）')
    return content.strip()


def ping(role: str) -> dict:
    """连通性探测：发一句极短的话，返回耗时与模型名。"""
    cfg = config.thinking_config() if role == 'thinking' else config.writing_config()
    t0 = time.time()
    text = chat(role, '请只回复"ok"两个字符。', max_tokens=16)
    return {
        'role': role,
        'model': cfg.model,
        'base_url': cfg.base_url,
        'seconds': round(time.time() - t0, 2),
        'reply': text[:40],
    }
