"""NVIDIA-hosted models (build.nvidia.com), one small client for the industrial, insurance and security work.

The key comes from NVIDIA_API_KEY, or from the session's network proxy. Reasoning is switched off
(chat_template_kwargs.enable_thinking = false) so the model answers with the JSON asked for, at temperature 0.
"""
from __future__ import annotations

import base64
import io
import json
import os
import re
import ssl
import time
import urllib.error
import urllib.request
from pathlib import Path

URL = "https://integrate.api.nvidia.com/v1/chat/completions"
ULTRA = "nvidia/nemotron-3-ultra-550b-a55b"
SUPER_VL = "nvidia/nemotron-3.5-super-vl-120b-a12b"
NANO_OMNI = "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning"


def json_from(text: str | None):
    """The first JSON object in a model's reply, or None."""
    if not text:
        return None
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    i = text.find("{")
    while i != -1:
        depth = 0
        for j in range(i, len(text)):
            depth += text[j] == "{"
            depth -= text[j] == "}"
            if depth == 0:
                try:
                    return json.loads(text[i:j + 1])
                except ValueError:
                    break
        i = text.find("{", i + 1)
    return None


def image_part(path: Path, max_side: int = 1024) -> dict:
    from PIL import Image
    im = Image.open(path).convert("RGB")
    im.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=90)
    return {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()}}


def chat_json(prompt: str, model: str = ULTRA, images: list[Path] | None = None, max_tokens: int = 800,
              tries: int = 3, timeout: int = 180) -> dict:
    """One call; returns {"json": dict|None, "text", "model", "seconds", "usage", "error"}."""
    content = [{"type": "text", "text": prompt}] + [image_part(p) for p in images or []] if images else prompt
    body = {"model": model, "temperature": 0, "max_tokens": max_tokens,
            "chat_template_kwargs": {"enable_thinking": False},
            "messages": [{"role": "user", "content": content}]}
    req = urllib.request.Request(URL, json.dumps(body).encode(), method="POST", headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {os.environ.get('NVIDIA_API_KEY', 'proxy-injected')}"})
    t0, err = time.time(), None
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()) as r:
                d = json.loads(r.read())
            text = d["choices"][0]["message"].get("content")
            out = json_from(text)
            if out is not None:
                return {"json": out, "text": text, "model": model, "seconds": round(time.time() - t0, 2),
                        "usage": d.get("usage"), "error": None}
            err = "no JSON in the reply"
        except (urllib.error.URLError, TimeoutError, OSError, ValueError, KeyError) as e:
            err = str(e)[:200]
        time.sleep(5 * (attempt + 1))
    return {"json": None, "text": None, "model": model, "seconds": round(time.time() - t0, 2), "usage": None, "error": err}
