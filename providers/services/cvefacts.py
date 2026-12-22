"""CVE Facts: CVSS from NVD, with CISA KEV and FIRST EPSS as context.

Intents:
  /cvss    CVE_LOOKUP_CVSS              cvss_score (v3 base, falling back to older versions), severity
  /triage  VULNERABILITY_TRIAGE_GENERAL cvss_base_score: strictly the NVD primary CVSS v3.1 score

Which score is returned is the whole question, so the rule is explicit:
  1. NVD's own v3.1 metric (scored by nvd@nist.gov, whatever its type label says).
  2. If NVD has not scored it, the CNA's (Secondary) v3.1 metric, said so in score_source.
  3. /cvss only, the same order as our CVE_LOOKUP_CVSS truth source: v3.0 after v3.1 at each
     level, then v4.0; cvss_version says which. CVSS v2 is retired and never scored (it is
     returned as cvss_v2_score context only when no newer score exists).
  4. If NVD has no record or no such score yet (its analysis backlog), the official CVE record at
     CVE.org: the CNA's score, then CISA's (CISA-ADP), in the same version order. NVD copies these
     in later, so this is the same score earlier, not a different source of truth.
A rejected or unknown CVE is answered verified false with a null score, never a guess.

KEV and EPSS never change the score. They are returned beside it (in_kev, epss) because "is it
exploited?" is what a triage decision needs next. If either feed is down, the score is still
answered and the gap is listed under limitations.
"""
from __future__ import annotations

import os
import urllib.parse

from ..kit import params as P
from ..kit.answer import Answer, Evidence, unverified
from ..kit.http import Fetcher, SourceError
from ..kit.service import Endpoint, MissingParam, Param, Service, Source

NVD_API = "https://services.nvd.nist.gov/rest/json/cves/2.0?cveId={}"
NVD_PAGE = "https://nvd.nist.gov/vuln/detail/{}"
MIRROR = "https://vulnerability.circl.lu/api/vulnerability/fkie_{}"
KEV_FEED = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
EPSS_API = "https://api.first.org/data/v1/epss?cve={}"
NVD_SOURCE = "nvd@nist.gov"
CVEORG_API = "https://cveawg.mitre.org/api/cve/{}"
CVEORG_PAGE = "https://www.cve.org/CVERecord?id={}"


def severity_of(score: float | None, version: str) -> str | None:
    if score is None:
        return None
    if version == "2.0":  # CVSS v2 has no NONE or CRITICAL band
        return "LOW" if score < 4 else "MEDIUM" if score < 7 else "HIGH"
    if score == 0:
        return "NONE"
    return "LOW" if score < 4 else "MEDIUM" if score < 7 else "HIGH" if score < 9 else "CRITICAL"


# One rule, shared with our CVE_LOOKUP_CVSS truth source (truth-sources/cve-cvss/select.js):
# NVD's own v3.1 then v3.0, else the CNA's v3.1 then v3.0, else v4.0. CVSS v2 is never scored.
CVSS_ORDER = (("cvssMetricV31", "Primary"), ("cvssMetricV30", "Primary"),
              ("cvssMetricV31", "Secondary"), ("cvssMetricV30", "Secondary"),
              ("cvssMetricV40", "Primary"), ("cvssMetricV40", "Secondary"))
TRIAGE_ORDER = (("cvssMetricV31", "Primary"), ("cvssMetricV31", "Secondary"))


def role(m: dict) -> str:
    """"Primary" when NVD scored it, else "Secondary" (the CNA or another scorer).

    Decided by who scored it, not by the type label: NVD's records now list NVD's own score as
    type "Secondary" for some CVEs (CVE-2020-1472: Microsoft 5.5 first, then nvd@nist.gov 10.0,
    both "Secondary"), and taking the label at its word returns the CNA's score as if it were
    NVD's.
    """
    src = m.get("source")
    if src == NVD_SOURCE or (m.get("type") == "Primary" and not src):
        return "Primary"
    return "Secondary"


def pick_metric(metrics: dict, order: tuple[tuple[str, str], ...]) -> dict | None:
    for key, typ in order:
        for m in metrics.get(key) or []:
            data = m.get("cvssData") or {}
            if role(m) == typ and isinstance(data.get("baseScore"), (int, float)):
                return {"key": key, "score": float(data["baseScore"]),
                        "version": str(data.get("version") or key[-2] + "." + key[-1]),
                        "vector": data.get("vectorString"),
                        "severity": data.get("baseSeverity") or m.get("baseSeverity"),
                        "source": m.get("source"), "type": typ}
    return None


def nvd_record(cve: str, f: Fetcher) -> tuple[dict | None, Evidence]:
    """NVD's record for the CVE: CIRCL's mirror of the NVD feed first, then the NVD API.

    The same order as our truth source: NVD's API alone failed 11 of 20 lookups from Vercel in
    Part 1, while the mirror (identical records on 18 of 18) answered all 20. A mirror 404 still
    asks NVD, which may be newer.
    """
    ev = Evidence("NVD CVE record", NVD_PAGE.format(cve))
    try:
        r = f.get(MIRROR.format(cve.lower()), ttl=3600)
        if r.status == 200:
            rec = r.json()
            if isinstance(rec, dict) and rec.get("id", "").upper() == cve:
                ev.detail = "read via the CIRCL mirror of the NVD feed"
                return rec, ev
    except (SourceError, ValueError):
        pass  # fall through to NVD itself
    headers = {"apiKey": os.environ["NVD_API_KEY"]} if os.environ.get("NVD_API_KEY") else None
    r = f.get(NVD_API.format(urllib.parse.quote(cve)), headers=headers, ttl=3600)
    if r.status == 404:
        return None, ev
    if r.status != 200:
        raise SourceError(f"NVD answered HTTP {r.status}")
    vulns = r.json().get("vulnerabilities") or []
    ev.detail = "read from the NVD CVE API 2.0"
    return (vulns[0].get("cve") if vulns else None), ev


def cveorg_metric(cve: str, f: Fetcher, *, triage: bool) -> tuple[dict | None, Evidence | None, dict]:
    """The score in the official CVE record (CVE.org): the CNA's, then CISA-ADP's.

    Used only when NVD has no record or no usable score. Returns the metric (shaped like
    pick_metric's), its evidence, and the record's description and dates for the answer body.
    """
    try:
        r = f.get(CVEORG_API.format(urllib.parse.quote(cve)), ttl=3600)
        if r.status != 200:
            return None, None, {}
        d = r.json()
    except (SourceError, ValueError):
        return None, None, {}
    meta = d.get("cveMetadata") or {}
    state = str(meta.get("state", "")).upper()
    if state != "PUBLISHED":  # REJECTED (withdrawn by its CNA) or RESERVED: no score, and the answer says which
        return None, None, ({"state": state} if state else {})
    cont = d.get("containers") or {}
    cna = cont.get("cna") or {}
    scorers = [(meta.get("assignerShortName") or "CNA", cna)]
    adp = sorted(cont.get("adp") or [], key=lambda a: (a.get("providerMetadata") or {}).get("shortName") != "CISA-ADP")
    scorers += [((a.get("providerMetadata") or {}).get("shortName") or "ADP", a) for a in adp]
    info = {"description": next((x.get("value", "") for x in cna.get("descriptions") or [] if x.get("lang", "").startswith("en")), ""),
            "published": (meta.get("datePublished") or "")[:10] or None,
            "references": [x["url"] for x in (cna.get("references") or [])[:5] if x.get("url")]}
    for key in (("cvssV3_1",) if triage else ("cvssV3_1", "cvssV3_0", "cvssV4_0")):
        for who, c in scorers:
            for m in c.get("metrics") or []:
                data = m.get(key) or {}
                if isinstance(data.get("baseScore"), (int, float)):
                    ev = Evidence("CVE.org CVE record", CVEORG_PAGE.format(cve),
                                  f"CVSS {data.get('version')} {data['baseScore']} from {who} (state PUBLISHED)")
                    return ({"key": key, "score": float(data["baseScore"]),
                             "version": str(data.get("version") or key[5] + "." + key[7]),
                             "vector": data.get("vectorString"), "severity": data.get("baseSeverity"),
                             "source": who, "type": "Secondary"}, ev, info)
    return None, None, info


def context(cve: str, f: Fetcher) -> tuple[dict, list[Evidence], list[str]]:
    """KEV and EPSS for the CVE. Failures become limitations, never errors."""
    extra: dict = {"in_kev": None, "kev": None, "epss": None, "epss_percentile": None}
    evidence, gaps = [], []
    try:
        r = f.get(KEV_FEED, ttl=6 * 3600)
        if r.status != 200:
            raise SourceError(f"HTTP {r.status}")
        feed = r.json()
        row = next((v for v in feed.get("vulnerabilities", []) if v.get("cveID") == cve), None)
        extra["in_kev"] = row is not None
        if row:
            extra["kev"] = {"date_added": row.get("dateAdded"), "due_date": row.get("dueDate"),
                            "ransomware": row.get("knownRansomwareCampaignUse"),
                            "required_action": row.get("requiredAction")}
        evidence.append(Evidence("CISA Known Exploited Vulnerabilities", KEV_FEED,
                                 f"catalog {feed.get('catalogVersion')}: "
                                 + ("listed" if row else "not listed")))
    except (SourceError, ValueError) as e:
        gaps.append(f"CISA KEV unavailable ({e}); in_kev unknown")
    try:
        r = f.get(EPSS_API.format(urllib.parse.quote(cve)), ttl=6 * 3600)
        if r.status != 200:
            raise SourceError(f"HTTP {r.status}")
        rows = r.json().get("data") or []
        if rows:
            extra["epss"] = float(rows[0]["epss"])
            extra["epss_percentile"] = float(rows[0]["percentile"])
            evidence.append(Evidence("FIRST EPSS", EPSS_API.format(cve),
                                     f"{extra['epss']:.4f} on {rows[0].get('date')}"))
    except (SourceError, ValueError, KeyError) as e:
        gaps.append(f"EPSS unavailable ({e}); epss unknown")
    return extra, evidence, gaps


def _english(cve_rec: dict) -> str:
    for d in cve_rec.get("descriptions") or []:
        if d.get("lang") == "en":
            text = " ".join(d.get("value", "").split())
            return text if len(text) <= 300 else text[:297].rsplit(" ", 1)[0] + "..."
    return ""


def _answer(cve: str, f: Fetcher, *, triage: bool) -> Answer:
    score_field = "cvss_base_score" if triage else "cvss_score"
    empty = {score_field: None} if triage else {"cve_id": cve, "cvss_score": None, "severity": None}
    rec, ev = nvd_record(cve, f)
    status = (rec or {}).get("vulnStatus", "")
    if status.lower() == "rejected":
        return unverified(empty, f"{cve} is REJECTED in NVD, so it has no score.", evidence=[ev])
    metrics = (rec or {}).get("metrics") or {}
    m = pick_metric(metrics, TRIAGE_ORDER if triage else CVSS_ORDER) if rec else None
    org_ev, org = None, {}
    if m is None:  # NVD has no record or no such score yet: the official CVE record may have it
        m, org_ev, org = cveorg_metric(cve, f, triage=triage)
    if rec is None and m is None and org.get("state") == "REJECTED":
        return unverified(empty, f"{cve} is REJECTED in its CVE.org record (withdrawn by the CVE Numbering "
                          "Authority), so it has no score.", evidence=[ev, Evidence("CVE.org CVE record", CVEORG_PAGE.format(cve))])
    if rec is None and m is None and org.get("state") == "RESERVED":
        return unverified(empty, f"{cve} is RESERVED in CVE.org: the id is assigned but nothing is published yet, "
                          "so it has no score.", evidence=[ev, Evidence("CVE.org CVE record", CVEORG_PAGE.format(cve))])
    if rec is None and m is None:
        org = {k: v for k, v in org.items() if k != "state"}
        why = (f"{cve} is published in the CVE.org record list, but no one has scored it yet and NVD "
               "has not analysed it." if org else f"{cve} is in neither NVD nor CVE.org: it may be reserved "
               "and not yet published, or the id may be mistyped.")
        return unverified(empty, why, evidence=[ev, Evidence("CVE.org CVE record", CVEORG_PAGE.format(cve))]
                          if org else [ev])
    extra, ctx_ev, gaps = context(cve, f)
    published = (rec or {}).get("published") or org.get("published") or ""
    extra.update({"nvd_status": status or ("not in NVD yet" if rec is None else ""),
                  "published": published[:10] or None})
    v2 = pick_metric(metrics, (("cvssMetricV2", "Primary"), ("cvssMetricV2", "Secondary")))
    if v2:  # retired; kept out of the body's fields so the body carries one CVSS score
        ev.detail = f"{ev.detail}; a CVSS v2 score also exists and is not used"
    if m is None:
        if v2:  # the only score there is: worth showing, though it is not answered as the score
            extra["cvss_v2_score"] = v2["score"]
        have = ", ".join(sorted(k.replace("cvssMetric", "") for k in metrics if k.startswith("cvssMetric"))) or "none"
        ans = unverified(empty, f"NVD has no CVSS {'v3.1' if triage else ''} score for {cve} "
                         f"(versions present: {have}; status {status}), and neither does its CVE.org record.",
                         evidence=[ev, *ctx_ev], limitations=gaps)
        ans.extra = extra
        return ans
    nvd_scored = org_ev is None and m["type"] == "Primary"
    sev = (m["severity"] or severity_of(m["score"], m["version"]) or "").upper() or None
    who = "NVD" if nvd_scored else (f"{m['source']} in the CVE.org record" if org_ev else f"the CNA ({m['source']})")
    if org_ev is None:
        ev.detail = f"{ev.detail}; CVSS {m['version']} {m['score']} {sev} from {who}; status {status}"
    extra.update({"cvss_version": m["version"], "cvss_vector": m["vector"],
                  "score_source": "nvd" if nvd_scored else ("cve.org" if org_ev else "cna"),
                  "severity_label": sev})
    lim = list(gaps)
    if not nvd_scored:
        lim.append(f"NVD has not scored this CVE yet; the score from {who} is returned and may be revised.")
    if not triage and not m["version"].startswith("3"):
        lim.append(f"No CVSS v3 score exists; this is the CVSS {m['version']} score.")

    if triage:
        fields = {"cvss_base_score": m["score"]}
    else:
        refs = [r["url"] for r in (rec.get("references") or [])[:5] if r.get("url")] if rec else org.get("references", [])
        desc = _english(rec) if rec else " ".join(org.get("description", "").split())[:300]
        fields = {"cve_id": cve, "cvss_score": m["score"], "severity": sev,
                  "description": desc, "references": refs}
    kev_note = {True: " It is in CISA KEV (exploited in the wild).", False: "", None: ""}[extra["in_kev"]]
    return Answer(fields=fields, verified=True, label=sev,
                  answer=f"{cve} has a CVSS {m['version']} base score of {m['score']} ({sev}), scored by {who}.",
                  confidence=1.0 if nvd_scored else 0.8,
                  reason=f"{cve}: CVSS {m['version']} base score {m['score']} ({sev}), "
                         f"{'NVD primary' if nvd_scored else who} score.{kev_note}",
                  evidence=[e for e in (ev if rec else None, org_ev, *ctx_ev) if e],
                  limitations=lim, extra=extra)


def _cve(body: dict) -> str:
    cve = P.cve_id(body)
    if not cve:
        raise MissingParam("no CVE identifier (CVE-YYYY-NNNN) in the request")
    return cve


SERVICE = Service(
    slug="cve-facts-nvd",
    name="CVE Facts (NVD, CISA KEV, EPSS) by AdversarialEval",
    version="1.0.0",
    description=("CVSS scores for a CVE straight from NVD, with the rule stated: NVD's own v3.1 "
                 "score first, the CNA's only when NVD has not scored it, and which one it is in "
                 "score_source. CISA KEV status and the FIRST EPSS probability come beside the "
                 "score as triage context and never change it. Rejected or unknown CVEs are "
                 "answered verified false with no score."),
    endpoints=[
        Endpoint(path="/cvss", intent="CVE_LOOKUP_CVSS",
                 description=("CVSS base score and severity of one CVE from NVD (v3.1, else v3.0, "
                              "else v4.0; never v2; cvss_version says which), with description, publication "
                              "date, references, CISA KEV status and EPSS."),
                 params=[Param("cve_id", "string", "CVE identifier, e.g. CVE-2024-3094")],
                 handler=lambda b, f: _answer(_cve(b), f, triage=False),
                 output={"cve_id": "cve_id", "cvss_score": "cvss_score", "severity": "severity",
                         "description": "description", "published": "published",
                         "references": "references"},
                 units={"cvss_score": "CVSS score (0-10)"},
                 empty={"cve_id": None, "cvss_score": None, "severity": None}),
        Endpoint(path="/triage", intent="VULNERABILITY_TRIAGE_GENERAL",
                 description=("NVD primary CVSS v3.1 base score of one CVE (the CNA's v3.1 score only "
                              "when NVD has not scored it, flagged in score_source), with CISA KEV "
                              "status and EPSS probability as triage context."),
                 params=[Param("cve_id", "string", "CVE identifier, e.g. CVE-2024-3094")],
                 handler=lambda b, f: _answer(_cve(b), f, triage=True),
                 output={"cvss_base_score": "cvss_base_score"},
                 units={"cvss_base_score": "CVSS score (0-10)"},
                 empty={"cvss_base_score": None}),
    ],
    sources=[
        Source("NVD CVE API 2.0", "https://nvd.nist.gov/developers/vulnerabilities",
               "US government work, public domain; not endorsed by NVD"),
        Source("CIRCL vulnerability-lookup (mirror of the NVD feed)", "https://vulnerability.circl.lu",
               "NVD data, public domain; service by CIRCL"),
        Source("CISA Known Exploited Vulnerabilities", KEV_FEED, "CC0 1.0"),
        Source("FIRST EPSS", "https://www.first.org/epss/", "free use with attribution to FIRST"),
    ],
    limitations=["NVD rate-limits keyless clients to 5 requests per 30 s; answers are cached for 1 hour.",
                 "EPSS and KEV are context only; they never change the score."],
    # /cvss stays served, but only triage is registered: the node rejected CVE_LOOKUP_CVSS twice
    # (0 of 1) on a question it does not publish. See eval/reports/2026-12-18-miner-6493-rejected.md.
    register=("VULNERABILITY_TRIAGE_GENERAL",),
)
