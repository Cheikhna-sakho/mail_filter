"""Chat completion on an OpenAI-compatible API (Mistral by default), cached."""

import json
import re
import time

from .cache import Cache
from .client import APIError, post_json


def llm_call(cfg, cache, messages, max_tokens=150):
    """Returns (text, input tokens, output tokens, milliseconds)."""
    body = {"model": cfg.llm_model, "messages": messages, "temperature": 0, "max_tokens": max_tokens}
    if cfg.llm_json_mode:
        body["response_format"] = {"type": "json_object"}
    k = Cache.key("llm", {kk: v for kk, v in body.items() if kk != "response_format"})
    resp = cache.get(k)
    if resp is None:
        t0 = time.time()
        try:
            raw = post_json(f"{cfg.llm_url}/chat/completions", cfg.llm_key, body)
        except APIError as e:
            if cfg.llm_json_mode and "HTTP 400" in str(e):
                cfg.llm_json_mode = False  # the API does not know response_format
                body.pop("response_format", None)
                raw = post_json(f"{cfg.llm_url}/chat/completions", cfg.llm_key, body)
            else:
                raise
        resp = {"raw": raw, "ms": int((time.time() - t0) * 1000)}
        cache.set(k, resp)
    text = resp["raw"]["choices"][0]["message"]["content"] or ""
    usage = resp["raw"].get("usage", {})
    return text, usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0), resp["ms"]


def extract_json(text):
    """The first {...} object found in the model's answer, or {} if there is none."""
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return {}
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return {}
