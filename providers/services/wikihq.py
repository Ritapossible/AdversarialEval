"""Where is an organisation headquartered? Wikidata's headquarters location (P159) and its coordinates.

Used by Cascade only to place an organisation on the map when no register address is known (no LEI,
a government body, a private company). Not part of any registered Miner. The rule:
  1. search Wikidata for the name (label or alias match only, never a description match);
  2. organisations Wikidata records as dissolved (P576) are dropped; with a jurisdiction given, if any candidate is in that country (P17) only those are kept, so a
     foreign namesake is never used; then the first, in Wikidata's search order, with a headquarters;
  3. read the headquarters place's coordinates (P625) and country code (P297 of its P17).
A name with no such candidate is unknown, never guessed. Data: Wikidata, CC0.
"""
from __future__ import annotations

import urllib.parse

from ..kit.answer import Answer, Evidence, unverified
from ..kit.http import Fetcher, SourceError
from ..kit.names import fold
from ..kit.service import MissingParam

API = "https://www.wikidata.org/w/api.php?"
UA = {"User-Agent": "adversarialeval-providers/0.1 (https://github.com/Ritapossible/AdversarialEval)"}
COUNTRY = {"australia": "Q408", "au": "Q408", "new zealand": "Q664", "nz": "Q664", "united states": "Q30", "us": "Q30",
           "usa": "Q30", "united kingdom": "Q145", "uk": "Q145", "gb": "Q145", "japan": "Q17", "france": "Q142",
           "germany": "Q183", "india": "Q668", "china": "Q148", "singapore": "Q334", "canada": "Q16"}
EMPTY = {"headquarters": None, "lat": None, "lon": None, "country_code": None}


_memo: dict[str, dict] = {}


def _get(f: Fetcher, **q) -> dict:
    """One Wikidata API call. Only good answers are remembered: a refusal (rate limit, an error body
    sent with HTTP 200, a non-JSON page) raises, so it is never mistaken for "no such organisation"."""
    url = API + urllib.parse.urlencode({**q, "format": "json", "maxlag": 5})
    if url in _memo:
        return _memo[url]
    r = f.get(url, headers=UA, ttl=0)
    if r.status != 200:
        raise SourceError(f"Wikidata answered HTTP {r.status}")
    try:
        d = r.json() or {}
    except ValueError:
        raise SourceError("Wikidata sent a non-JSON page (likely a rate limit)")
    if d.get("error"):
        raise SourceError(f"Wikidata refused: {(d['error'] or {}).get('code', 'error')}")
    if len(_memo) > 4000:
        _memo.clear()
    _memo[url] = d
    return d


def _ids(claims: dict, prop: str) -> list[str]:
    return [(c.get("mainsnak", {}).get("datavalue", {}).get("value") or {}).get("id") for c in claims.get(prop, [])
            if c.get("rank") != "deprecated" and not c.get("qualifiers", {}).get("P582")]


def handle_hq(body: dict, f: Fetcher) -> Answer:
    name = next((str(body[k]).strip() for k in ("company", "organisation", "organization", "name", "entity")
                 if isinstance(body.get(k), str) and body[k].strip()), "")
    if not name:
        raise MissingParam("give company=<name>")
    want = COUNTRY.get(str(body.get("jurisdiction") or "").strip().lower())
    hits = _get(f, action="wbsearchentities", search=name, language="en", type="item", limit=8).get("search") or []
    mn = body.get("_orig") or name  # on the "<name> <country>" retry, still match the name itself
    hits = [h for h in hits if (h.get("match") or {}).get("type") in ("label", "alias")
            and fold((h.get("match") or {}).get("text", "")) == fold(mn)] or \
           [h for h in hits if (h.get("match") or {}).get("type") in ("label", "alias")
            and fold(mn) in fold((h.get("match") or {}).get("text", ""))]
    if not hits:
        return unverified(EMPTY, f"Wikidata has no organisation named {name!r}.")
    ents = _get(f, action="wbgetentities", ids="|".join(h["id"] for h in hits), props="claims|labels|descriptions",
                languages="en").get("entities") or {}
    cands = [(h["id"], ents.get(h["id"]) or {}) for h in hits]
    if want and not any(want in _ids(e.get("claims", {}), "P17") for _, e in cands) and not body.get("_retry"):
        # No namesake in the country asked about: try "<name> <country>" once (IGA is Australia's IGA,
        # not Guatemala's) before accepting a foreign organisation.
        again = handle_hq({**body, "company": f"{name} {body.get('jurisdiction')}", "_retry": True, "_strict": want, "_orig": name}, f)
        if again.verified:
            return again
        if len(name) <= 4 and name.isupper():  # an acronym with no namesake at home is too ambiguous abroad
            return unverified(EMPTY, f"{name!r} is an acronym with no organisation of that name in the country asked about; "
                              "a foreign namesake is not used.")
    cands = [c for c in cands if not c[1].get("claims", {}).get("P576")]  # dissolved: a past namesake, not today's body
    home = [c for c in cands if want and want in _ids(c[1].get("claims", {}), "P17")]
    if body.get("_strict") and not home:
        return unverified(EMPTY, f"No organisation named {name!r} in the country asked about.")
    if home:  # an organisation of that name exists in the country asked about: never use a foreign namesake
        cands = home
    cands = [(q, e) for q, e in cands if _ids(e.get("claims", {}), "P159")]
    if not cands:
        return unverified(EMPTY, f"Wikidata lists no headquarters for {name!r}"
                          + (" in the country asked about." if home else "."))
    q, e = cands[0]
    hq = _ids(e["claims"], "P159")[0]
    place = (_get(f, action="wbgetentities", ids=hq, props="claims|labels", languages="en").get("entities") or {}).get(hq) or {}
    coord = ((place.get("claims", {}).get("P625") or [{}])[0].get("mainsnak", {}).get("datavalue", {}).get("value") or {})
    pc = _ids(place.get("claims", {}), "P17")
    cc = None
    if pc:
        ce = (_get(f, action="wbgetentities", ids=pc[0], props="claims").get("entities") or {}).get(pc[0]) or {}
        cc = ((ce.get("claims", {}).get("P297") or [{}])[0].get("mainsnak", {}).get("datavalue", {}).get("value"))
    label = (e.get("labels", {}).get("en") or {}).get("value", name)
    hql = (place.get("labels", {}).get("en") or {}).get("value", hq)
    if "latitude" not in coord:
        return unverified(EMPTY, f"Wikidata gives {label}'s headquarters as {hql} but no coordinates for it.")
    ev = [Evidence("Wikidata headquarters location (P159)", f"https://www.wikidata.org/wiki/{q}",
                   f"{label} ({(e.get('descriptions', {}).get('en') or {}).get('value', '')}): headquarters {hql}")]
    text = f"{label} is headquartered in {hql}" + (f" ({cc})" if cc else "") + ", according to Wikidata."
    return Answer(fields={"headquarters": hql, "lat": coord["latitude"], "lon": coord["longitude"], "country_code": cc},
                  verified=True, label="headquarters", confidence=0.8, answer=text, reason=text, evidence=ev,
                  limitations=["Wikidata is community-edited; a headquarters city is not a registered office.",
                               "Matched by name: a namesake can be picked when several organisations share it."],
                  extra={"wikidata": q, "organisation": label, "headquarters_wikidata": hq})
