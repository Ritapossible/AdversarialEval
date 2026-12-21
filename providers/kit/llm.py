"""A small client for NVIDIA's hosted chat models, for the few answers that need reading, not lookup.

The key comes from NVIDIA_API_KEY. Models are tried in order inside one time budget; any failure
(no key, timeout, HTTP error, unreadable reply) moves to the next model, and when none answers the
caller gets None and must say it could not judge, never guess.
"""
from __future__ import annotations

import json
import os
import re
import ssl
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

URL = "https://integrate.api.nvidia.com/v1/chat/completions"


@dataclass
class Reply:
    data: dict
    model: str
    seconds: float


def json_from(text: str | None) -> dict | None:
    """The first JSON object in a reply (a model may add a <think> block or code fences)."""
    if not text:
        return None
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    start = text.find("{")
    while start != -1:
        depth = 0
        for i in range(start, len(text)):
            depth += text[i] == "{"
            depth -= text[i] == "}"
            if depth == 0:
                try:
                    obj = json.loads(text[start:i + 1])
                    return obj if isinstance(obj, dict) else None
                except ValueError:
                    break
        start = text.find("{", start + 1)
    return None


class Chat:
    def __init__(self, models: list[str], *, budget: float = 22.0, key: str | None = None):
        self.models = models
        self.budget = budget
        self.key = key if key is not None else os.environ.get("NVIDIA_API_KEY", "")

    @property
    def configured(self) -> bool:
        return bool(self.key)

    def _call(self, model: str, system: str, user: str, max_tokens: int, timeout: float) -> str | None:
        body = {"model": model, "temperature": 0, "top_p": 1, "max_tokens": max_tokens,
                "chat_template_kwargs": {"enable_thinking": False},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        req = urllib.request.Request(URL, json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "Accept": "application/json",
                                              "Authorization": f"Bearer {self.key}"})
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()) as r:
                return json.loads(r.read())["choices"][0]["message"]["content"]
        except (urllib.error.URLError, TimeoutError, OSError, ValueError, KeyError, IndexError):
            return None

    def ask_json(self, system: str, user: str, *, max_tokens: int = 400, check=None) -> Reply | None:
        """The first model whose reply holds a JSON object that passes `check`, within the budget."""
        if not self.key:
            return None
        start = time.monotonic()
        for i, model in enumerate(self.models):
            left = self.budget - (time.monotonic() - start)
            if left < 3:
                break
            # leave time for the models after this one
            timeout = left if i == len(self.models) - 1 else max(3.0, left * 0.65)
            t0 = time.monotonic()
            data = json_from(self._call(model, system, user, max_tokens, timeout))
            if data is not None and (check is None or check(data)):
                return Reply(data, model, round(time.monotonic() - t0, 2))
        return None
