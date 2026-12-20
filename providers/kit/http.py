"""Outbound HTTP for source lookups: GET only, bounded, cached.

- Timeouts on every call, and a total deadline across retries.
- Retries only on network errors, 429 and 5xx, with short backoff. A 404 is an answer, not a fault.
- Response size capped, so a hostile or broken source cannot exhaust memory.
- A small TTL cache: Telegraph re-asks the same questions, and public sources rate-limit (NVD
  allows 5 requests per 30 s without a key).
- Uses the environment's proxy settings (urllib's default), so it works behind the agent proxy too.

A Fetcher is injectable: tests pass a fake one, so no test touches the network.
"""
from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Protocol

USER_AGENT = "adversarialeval-providers/0.1 (+https://github.com/Ritapossible/AdversarialEval)"


@dataclass
class Response:
    status: int
    body: bytes
    url: str

    def json(self) -> Any:
        return json.loads(self.body.decode("utf-8"))


class SourceError(Exception):
    """The source could not be reached or answered with a fault (not a 'not found')."""


class Fetcher(Protocol):
    def get(self, url: str, *, headers: dict[str, str] | None = None, ttl: float | None = None,
            max_bytes: int | None = None) -> Response: ...


class TTLCache:
    def __init__(self, max_entries: int = 2048):
        self._d: dict[str, tuple[float, Response]] = {}
        self._max = max_entries
        self._lock = threading.Lock()

    def get(self, key: str) -> Response | None:
        with self._lock:
            hit = self._d.get(key)
            if not hit:
                return None
            if hit[0] < time.monotonic():
                self._d.pop(key, None)
                return None
            return hit[1]

    def put(self, key: str, value: Response, ttl: float) -> None:
        with self._lock:
            if len(self._d) >= self._max:  # drop the entry closest to expiry
                self._d.pop(min(self._d, key=lambda k: self._d[k][0]), None)
            self._d[key] = (time.monotonic() + ttl, value)


class HttpFetcher:
    def __init__(self, *, timeout: float = 8.0, deadline: float = 20.0, retries: int = 2,
                 max_bytes: int = 4_000_000, default_ttl: float = 300.0, cache: TTLCache | None = None):
        self.timeout, self.deadline, self.retries = timeout, deadline, retries
        self.max_bytes, self.default_ttl = max_bytes, default_ttl
        self.cache = cache or TTLCache()

    def get(self, url: str, *, headers: dict[str, str] | None = None, ttl: float | None = None,
            max_bytes: int | None = None) -> Response:
        """max_bytes raises the size cap for one known bulk download (a published list file)."""
        ttl = self.default_ttl if ttl is None else ttl
        cap = max_bytes or self.max_bytes
        key = url + "|" + json.dumps(sorted((headers or {}).items()))
        if ttl > 0 and (hit := self.cache.get(key)):
            return hit
        hdrs = {"User-Agent": USER_AGENT, "Accept": "application/json"}
        hdrs.update(headers or {})
        start, last = time.monotonic(), "no attempt"
        for attempt in range(self.retries + 1):
            left = self.deadline - (time.monotonic() - start)
            if left <= 0.5:
                break
            try:
                req = urllib.request.Request(url, headers=hdrs, method="GET")
                with urllib.request.urlopen(req, timeout=min(self.timeout, left)) as r:
                    resp = Response(r.status, r.read(cap + 1), url)
            except urllib.error.HTTPError as e:
                body = e.read(cap + 1) if e.fp else b""
                resp = Response(e.code, body, url)
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                last = f"{type(e).__name__}: {e}"
                time.sleep(min(0.5 * 2 ** attempt, max(0.0, left - 0.5)))
                continue
            if len(resp.body) > cap:
                raise SourceError(f"{url}: response larger than {cap} bytes")
            if resp.status == 429 or resp.status >= 500:
                last = f"HTTP {resp.status}"
                time.sleep(min(1.0 * 2 ** attempt, max(0.0, left - 0.5)))
                continue
            if ttl > 0 and (resp.status < 400 or resp.status == 404):
                self.cache.put(key, resp, ttl)
            return resp
        raise SourceError(f"{url}: {last}")
