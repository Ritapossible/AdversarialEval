"""Every Miner the kit serves, by slug. The hosting layer routes /p/<slug>/<endpoint> here."""
from __future__ import annotations

from . import cvefacts, dnstls

REGISTRY = {s.slug: s for s in (cvefacts.SERVICE, dnstls.SERVICE)}
