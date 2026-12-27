"""Every Miner the kit serves, by slug. The hosting layer routes /p/<slug>/<endpoint> here."""
from __future__ import annotations

from . import asxannounce, asxfacts, asxquote, cicheck, cryptoprice, cvecvss, cvefacts, fxnow, dnstls, filings, footprint, registry, sanctions, usprice, gasprice, threatintel

REGISTRY = {s.slug: s for s in (cvefacts.SERVICE, dnstls.SERVICE, cicheck.SERVICE, sanctions.SERVICE, registry.SERVICE, footprint.SERVICE, filings.SERVICE, asxquote.SERVICE, asxannounce.SERVICE, asxfacts.SERVICE, cvecvss.SERVICE, cryptoprice.SERVICE, fxnow.SERVICE, usprice.SERVICE, gasprice.SERVICE, threatintel.SERVICE)}
