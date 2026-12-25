"""OpenAI 兼容接口的最小客户端（仅用标准库，避免额外依赖）。"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

from .config import (LLM_API_KEY, LLM_BASE_URL, LLM_MODEL, LLM_TEMPERATURE, LLM_TIMEOUT,
                     llm_ready)


class LLMError(RuntimeError):
    pass


def _endpoint() -> str:
    base = LLM_BASE_URL
    if base.endswith("/chat/completions"):
        return base
    if base.endswith("/v1") or base.endswith("/v4") or base.endswith("/api/paas/v4"):
        return base + "/chat/completions"
    return base + "/v1/chat/completions"


def chat(messages: list[dict], temperature: float | None = None,
         max_tokens: int = 900) -> dict:
    """调用对话补全，返回 {text, prompt_tokens, completion_tokens, latency_ms}。"""
    if not llm_ready():
        raise LLMError("未配置模型：请在 .env 中设置 LLM_BASE_URL / LLM_API_KEY / LLM_MODEL")
    payload = {
        "model": LLM_MODEL,
        "messages": messages,
        "temperature": LLM_TEMPERATURE if temperature is None else temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }
    req = urllib.request.Request(
        _endpoint(),
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {LLM_API_KEY}"},
        method="POST",
    )
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=LLM_TIMEOUT) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "ignore")[:300]
        raise LLMError(f"模型接口返回 {exc.code}: {detail}") from exc
    except Exception as exc:  # noqa: BLE001
        raise LLMError(f"模型接口调用失败: {type(exc).__name__} {exc}") from exc
    latency = (time.perf_counter() - t0) * 1000

    try:
        text = body["choices"][0]["message"]["content"]
    except (KeyError, IndexError) as exc:
        raise LLMError(f"接口返回结构异常: {str(body)[:200]}") from exc
    usage = body.get("usage") or {}
    return {
        "text": text.strip(),
        "prompt_tokens": int(usage.get("prompt_tokens", 0)),
        "completion_tokens": int(usage.get("completion_tokens", 0)),
        "latency_ms": round(latency, 1),
        "model": body.get("model", LLM_MODEL),
    }
