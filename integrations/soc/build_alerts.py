#!/usr/bin/env python3
"""Build the security-operations alert set from real, public indicators (use case #33).

    python integrations/soc/build_alerts.py --eset <path to a clone of github.com/eset/malware-ioc> --tranco <Tranco list JZYLY, CSV or zip>

Every indicator is real and its truth comes from an independent public source:
- phishing URLs: OpenPhish's public feed (https://openphish.com/feed.txt), read at build time;
- ordinary sites: Tranco's ranking, ranks 1,000 to 5,000 (popular, but not household names);
- malware: SHA-256 hashes ESET published in its malware-ioc repository (BSD licence), with the campaign;
- clean files: official release checksums published by Node.js and Go;
- certificates: badssl.com test hosts that are broken on purpose (documented), and two major sites.

Only the alert wording around each indicator is ours (proxy, EDR and TLS-inspection alerts as a SOC
would see them). Writes integrations/soc/data/alerts.json.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import random
import re
import ssl
import urllib.request
import zipfile
from pathlib import Path

OUT = Path(__file__).resolve().parent / "data" / "alerts.json"
SEED = 33


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "adversarialeval-soc/1.0"})
    with urllib.request.urlopen(req, timeout=120, context=ssl.create_default_context()) as r:
        return r.read()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--eset", type=Path, required=True)
    ap.add_argument("--tranco", type=Path, required=True)
    a = ap.parse_args()
    rng = random.Random(SEED)
    alerts = []

    feed = sorted({u.strip() for u in get("https://openphish.com/feed.txt").decode().splitlines() if u.strip()})
    for u in rng.sample(feed, 5):
        alerts.append({"kind": "url", "indicator": u, "truth": "malicious",
                       "source": "OpenPhish public feed", "source_url": "https://openphish.com/feed.txt"})

    if zipfile.is_zipfile(a.tranco):
        with zipfile.ZipFile(a.tranco) as z:
            rows = list(csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]))))
    else:  # the list's download link serves plain CSV
        rows = list(csv.reader(a.tranco.open()))
    band = [d for r, d in rows if 1000 <= int(r) <= 5000]
    for d in rng.sample(band, 5):
        rank = next(r for r, x in rows if x == d)
        alerts.append({"kind": "url", "indicator": f"https://{d}/", "truth": "benign",
                       "source": f"Tranco list JZYLY (1 Dec 2026), rank {rank}",
                       "source_url": "https://tranco-list.eu/list/JZYLY/1000000"})

    hashes = []
    for f in sorted(a.eset.rglob("samples.sha256")):
        for line in f.read_text(errors="ignore").splitlines():
            m = re.match(r"\s*([0-9A-Fa-f]{64})\b", line)
            if m:
                hashes.append((m.group(1).lower(), f.parent.relative_to(a.eset).as_posix()))
    for h, campaign in rng.sample(sorted(set(hashes)), 3):
        alerts.append({"kind": "hash", "indicator": h, "truth": "malicious",
                       "source": f"ESET malware-ioc, {campaign}",
                       "source_url": f"https://github.com/eset/malware-ioc/tree/master/{campaign}"})

    node = get("https://nodejs.org/dist/v22.11.0/SHASUMS256.txt").decode()
    for name in ("node-v22.11.0-linux-x64.tar.xz", "node-v22.11.0-x64.msi"):
        h = next(l.split()[0] for l in node.splitlines() if l.endswith(name))
        alerts.append({"kind": "hash", "indicator": h, "truth": "benign", "file": name,
                       "source": "Node.js official SHASUMS256.txt", "source_url": "https://nodejs.org/dist/v22.11.0/SHASUMS256.txt"})
    go = json.loads(get("https://go.dev/dl/?mode=json&include=all"))
    f = next(x for r in go if r["version"] == "go1.23.3" for x in r["files"] if x["filename"] == "go1.23.3.linux-amd64.tar.gz")
    alerts.append({"kind": "hash", "indicator": f["sha256"], "truth": "benign", "file": f["filename"],
                   "source": "Go official download list", "source_url": "https://go.dev/dl/?mode=json&include=all"})

    for host, truth, why in (("expired.badssl.com", "malicious", "certificate expired by design"),
                             ("self-signed.badssl.com", "malicious", "self-signed certificate by design"),
                             ("github.com", "benign", "a valid, publicly trusted certificate"),
                             ("www.python.org", "benign", "a valid, publicly trusted certificate")):
        alerts.append({"kind": "cert", "indicator": host, "truth": truth, "why": why,
                       "source": "badssl.com (documented test hosts)" if "badssl" in host else "major public site",
                       "source_url": "https://badssl.com/"})

    rng.shuffle(alerts)
    texts = {"url": "Web proxy: a user on the finance VLAN opened {i}. Category: uncategorised. Policy: allow, logged.",
             "hash": "EDR: a new executable with SHA-256 {i} was written to a workstation's Downloads folder and run once.",
             "cert": "TLS inspection: an outbound connection to {i}:443; the certificate could not be validated by the gateway."}
    for n, al in enumerate(alerts, 1):
        al["id"] = f"SO-{n:02d}"
        al["alert"] = texts[al["kind"]].format(i=al["indicator"])
        al["key"] = "GENUINE" if al["truth"] == "malicious" else "FALSE_ALARM"
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"built": "2026-12-04", "seed": SEED, "alerts": alerts}, indent=1) + "\n")
    print(len(alerts), "alerts:", {k: sum(x["kind"] == k for x in alerts) for k in ("url", "hash", "cert")})


if __name__ == "__main__":
    main()
