"""CVE_LOOKUP_CVSS truth source: NVD's own CVSS v3 base score for one CVE, under one fixed rule.

    GET /api/truth_cvss?cve_id=CVE-2021-44228 -> 200 {"cve_id", "cvss_score", "severity", "cvss_version",
                                                      "vector", "scored_by", "source", "source_url", "fetched_at"}
                                                 400 malformed id, 404 no CVSS v3 score in NVD's record,
                                                 503 neither copy of the NVD record reachable

Evaluation material, not a Miner. The intent asks "What is the CVSS v3 base score of {key}?", so the
rule takes CVSS v3 only, always in the same order:
  1. NVD's own score (type Primary): v3.1, then v3.0
  2. else the CNA's score as NVD records it (type Secondary): v3.1, then v3.0
  3. else no score: 404 (never v2, never v4, never a guess)
The NVD record is read from CIRCL Vulnerability-Lookup's mirror of the NVD feed (it serves NVD's CVE
object unchanged and answers far more reliably than NVD's API), with the NVD CVE API 2.0 as fallback.
Both carry the same NVD data and the rule is the same, so the answer does not depend on which served it.
Self-contained on purpose: it shares no code with our CVE Miners (providers/services/cvefacts.py).
This product uses NVD data but is not endorsed or certified by the NVD.
"""
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler

MIRROR = "https://vulnerability.circl.lu/api/vulnerability/fkie_{}"
NVD = "https://services.nvd.nist.gov/rest/json/cves/2.0?cveId={}"
PAGE = "https://nvd.nist.gov/vuln/detail/{}"
CVE_ID = re.compile(r"CVE-\d{4}-\d{4,}")
ORDER = (("cvssMetricV31", "Primary"), ("cvssMetricV30", "Primary"),
         ("cvssMetricV31", "Secondary"), ("cvssMetricV30", "Secondary"))
UA = {"User-Agent": "adversarialeval-truth/1.0"}
BUDGET = 15.0


def rating(score: float) -> str:
    return ("NONE" if score == 0 else "LOW" if score < 4 else "MEDIUM" if score < 7
            else "HIGH" if score < 9 else "CRITICAL")


def select(cve: dict) -> dict | None:
    """The score under the rule, from one NVD CVE object; None when it has no CVSS v3 score."""
    metrics = cve.get("metrics") or {}
    for key, kind in ORDER:
        for m in metrics.get(key) or []:
            data = m.get("cvssData") or {}
            score = data.get("baseScore")
            if m.get("type") == kind and isinstance(score, (int, float)) and 0 <= score <= 10:
                return {"cve_id": cve.get("id"), "cvss_score": float(score),
                        "severity": (data.get("baseSeverity") or rating(score)).upper(),
                        "cvss_version": data.get("version"), "vector": data.get("vectorString"),
                        "scored_by": "NVD" if kind == "Primary" else m.get("source")}
    return None


def _get(url: str, timeout: float) -> tuple[int, dict | None]:
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, None
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return 0, None


def record(cve_id: str, get=_get, clock=time.monotonic) -> tuple[str, dict | None]:
    """('mirror'|'nvd', cve object) | ('missing', None) | ('failed', None), within one time budget."""
    end = clock() + BUDGET
    left = lambda cap: min(cap, end - clock())
    for _ in range(2):
        if left(4) <= 0.25:
            break
        st, d = get(MIRROR.format(cve_id.lower()), left(4))
        if st == 200 and d and d.get("id"):
            return "mirror", d
        if st == 404:
            break  # the mirror does not know it yet: NVD may be newer
    for _ in range(2):
        if left(6) <= 0.25:
            break
        st, d = get(NVD.format(urllib.parse.quote(cve_id)), left(6))
        if st == 200:
            v = (d or {}).get("vulnerabilities") or []
            return ("nvd", v[0].get("cve") or {}) if len(v) == 1 else ("missing", None)
        if st == 404:
            return "missing", None
    return "failed", None


def lookup(cve_id: str, get=_get) -> tuple[int, dict]:
    via, cve = record(cve_id, get)
    if via == "failed":
        return 503, {"error": "NVD record unavailable from the mirror and from NVD", "cve_id": cve_id}
    ans = select(cve) if cve else None
    if not ans:
        return 404, {"error": "no CVSS v3 base score in NVD's record for this CVE", "cve_id": cve_id}
    ans.update(source="NVD record via CIRCL Vulnerability-Lookup (FKIE-CAD NVD feed)" if via == "mirror"
               else "NVD CVE API 2.0", source_url=PAGE.format(cve_id),
               fetched_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    return 200, ans


class handler(BaseHTTPRequestHandler):  # Vercel's Python runtime looks for this name
    def _send(self, status: int, obj: dict, cache: str) -> None:
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", cache)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        raw = (q.get("cve_id") or q.get("cve") or q.get("key") or q.get("question") or q.get("query")
               or [""])[0].strip().upper()
        m = CVE_ID.search(raw)
        if not m:
            return self._send(400, {"error": "give ?cve_id=CVE-YYYY-NNNN, e.g. CVE-2021-44228"}, "no-store")
        status, obj = lookup(m.group(0))
        cache = ("public, s-maxage=86400, stale-while-revalidate=604800" if status == 200
                 else "public, s-maxage=21600" if status == 404 else "no-store")
        self._send(status, obj, cache)

    def log_message(self, *args):
        pass
