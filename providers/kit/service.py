"""A Service is one Miner: a few Endpoints, each serving one canonical intent.

The Service also describes itself (sources, licences, limitations), so the registration YAML and
the README rows are generated from the same object the code runs: they cannot drift apart.

handle() is the only entry point the hosting layer calls. It never raises: a source fault becomes
an honest unverified answer, and only a request with nothing usable in it is a 400.
"""
from __future__ import annotations

import contextvars
import logging
import os
from dataclasses import dataclass, field
from typing import Callable

from . import params as P
from .answer import Answer, unverified
from .http import Deadline, Fetcher, SourceError

log = logging.getLogger("providers")

MAX_BODY = 65_536
# One time budget for everything a request does; the hosting function stops at 30 s.
REQUEST_BUDGET = float(os.environ.get("PROVIDERS_REQUEST_BUDGET", "25"))

# The caller's address for the request being handled, set by the hosting layer. Services that spend
# a paid resource (the patch review calls a hosted model) use it for their own, tighter quota.
CLIENT: contextvars.ContextVar[str] = contextvars.ContextVar("client", default="local")


@dataclass(frozen=True)
class Param:
    name: str
    type: str
    description: str
    required: bool = True
    max_length: int = 2048


@dataclass(frozen=True)
class Source:
    name: str
    url: str
    licence: str


@dataclass
class Endpoint:
    path: str                 # e.g. "/cvss"; served at {base}/{slug}{path}
    intent: str               # canonical intent name, e.g. "CVE_LOOKUP_CVSS"
    description: str
    params: list[Param]
    handler: Callable[[dict, Fetcher], Answer]
    output: dict[str, str]    # intent field -> key in our answer (usually the same name)
    units: dict[str, str] = field(default_factory=dict)
    empty: dict[str, object] = field(default_factory=dict)  # field values when nothing is known


@dataclass
class Service:
    slug: str
    name: str
    version: str
    description: str
    endpoints: list[Endpoint]
    sources: list[Source]
    limitations: list[str] = field(default_factory=list)
    label_field: str = "label"
    # Intents written into the registration YAML; None means all. Unlisted endpoints stay served.
    register: tuple[str, ...] | None = None
    # Top-level output_schema for the registration YAML (a JSON Schema of the answer body). Optional
    # in the Miner standard; the dashboard requires it when the intent has no published response
    # format yet (a newly registered intent). None leaves it out, so existing YAMLs are unchanged.
    output_schema: dict | None = None
    # How long Telegraph may reuse an answer. Live prices need seconds; the default keeps existing YAMLs unchanged.
    cache_ttl_sec: int = 300

    def registered(self) -> list[Endpoint]:
        return [e for e in self.endpoints if self.register is None or e.intent in self.register]

    def endpoint(self, path: str) -> Endpoint | None:
        path = "/" + path.strip("/")
        return next((e for e in self.endpoints if e.path == path), None)

    @property
    def intents(self) -> list[str]:
        return [e.intent for e in self.endpoints]

    def handle(self, path: str, raw: bytes | str | dict | None, fetcher: Fetcher) -> tuple[int, dict]:
        ep = self.endpoint(path)
        if ep is None:
            return 404, {"error": f"unknown endpoint {path!r}",
                         "endpoints": [e.path for e in self.endpoints]}
        if isinstance(raw, (bytes, str)) and len(raw) > MAX_BODY:
            return 413, {"error": f"body larger than {MAX_BODY} bytes"}
        body = P.parse_body(raw)
        try:
            ans = ep.handler(body, Deadline(fetcher, REQUEST_BUDGET))
        except MissingParam as e:
            return 400, {"error": str(e), "expected": [p.name for p in ep.params if p.required]}
        except SourceError as e:
            log.warning("%s%s source error: %s", self.slug, ep.path, e)
            ans = unverified(dict(ep.empty), f"The source could not be reached just now ({e}). "
                             "Nothing was guessed; ask again shortly.")
        except Exception:  # never leak a traceback to a caller; never guess
            log.exception("%s%s handler failed", self.slug, ep.path)
            ans = unverified(dict(ep.empty), "Internal error while checking the source. Nothing was guessed.")
        return 200, ans.to_dict(self.slug, self.version)

    def health(self) -> dict:
        return {"ok": True, "service": self.slug, "version": self.version,
                "endpoints": {e.path: e.intent for e in self.endpoints},
                "sources": [s.name for s in self.sources]}


class MissingParam(ValueError):
    """The request carries nothing the endpoint can use (the only 400 a handler raises)."""
