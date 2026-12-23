"""Every Miner the kit serves, by slug. The hosting layer routes /p/<slug>/<endpoint> here."""
from __future__ import annotations

from . import asxannounce, asxfacts, asxquote, cicheck, cvefacts, dnstls, filings, footprint, registry, sanctions

REGISTRY = {s.slug: s for s in (cvefacts.SERVICE, dnstls.SERVICE, cicheck.SERVICE, sanctions.SERVICE, registry.SERVICE, footprint.SERVICE, filings.SERVICE, asxquote.SERVICE, asxannounce.SERVICE, asxfacts.SERVICE)}
