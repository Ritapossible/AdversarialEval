"""External evidence for network incidents and SLA disputes: bought from Telegraph, then checked.

Weather is the evidence that matters most here. A region going dark at once, or a carrier refusing a
credit for "force majeure", turns on one question: was there severe weather at that site that day?

    severe weather (the contract's definition): at least 50 mm of rain, or gusts of at least 90 km/h

The answer is bought from Telegraph (WEATHER_FORECAST_VERIFY_GENERAL, ranked route, with receipt and
signal hash), then checked free against the Open-Meteo historical archive (ERA5 reanalysis):
- the bought maximum temperature must be within 2.0 °C of the archive's;
- the bought answer's own severity (precipitation, or a condition naming a storm or heavy rain)
  must agree with the archive's severity.

Only an answer that passes both checks may decide anything. Anything else is "unverified", and the
engine then treats the cause as unknown: exactly as if no evidence had been bought.
"""
from __future__ import annotations

import json
import re
import ssl
import urllib.parse
import urllib.request
from pathlib import Path

SEVERE_RAIN_MM = 50.0
SEVERE_GUST_KMH = 90.0
TEMP_TOLERANCE_C = 2.0
STORM_WORDS = re.compile(r"hurricane|tropical|storm|heavy rain|thunder|tornado|cyclone|high wind|gale|squall", re.I)
ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"


def archive_day(lat: float, lon: float, date: str, elevation: float | None = None) -> dict | None:
    """The archive's record for one day at a point: temp_max_c, precipitation_mm, gust_kmh, severe.
    The archive downscales to the point's own ground elevation, or to `elevation` when given."""
    params = {"latitude": lat, "longitude": lon, "start_date": date, "end_date": date,
              "daily": "temperature_2m_max,precipitation_sum,wind_gusts_10m_max", "timezone": "auto"}
    if elevation is not None:
        params["elevation"] = elevation
    q = urllib.parse.urlencode(params)
    d = None
    for _ in range(3):  # the archive is free and idempotent: retry transient network failures
        try:
            req = urllib.request.Request(f"{ARCHIVE}?{q}", headers={"User-Agent": "netintel/1.0"})
            with urllib.request.urlopen(req, timeout=30, context=ssl.create_default_context()) as r:
                d = json.loads(r.read())["daily"]
            break
        except (OSError, ValueError, KeyError):
            continue
    if d is None:
        return None
    t, p, g = d["temperature_2m_max"][0], d["precipitation_sum"][0], d["wind_gusts_10m_max"][0]
    if t is None:
        return None
    return {"temp_max_c": t, "precipitation_mm": p, "gust_kmh": g,
            "severe": (p or 0) >= SEVERE_RAIN_MM or (g or 0) >= SEVERE_GUST_KMH}


def _num(v):
    try:
        return None if v is None or isinstance(v, bool) else float(v)
    except (TypeError, ValueError):
        return None


def judge_weather(answer: dict | None, truth: dict | None) -> dict:
    """Check one bought weather answer against the archive. Returns check, severe (only when verified), why."""
    if truth is None:
        return {"check": "unchecked", "severe": None, "why": "the archive could not be read"}
    if not isinstance(answer, dict):
        return {"check": "no answer", "severe": None, "why": "Telegraph returned no usable answer"}
    t = _num(answer.get("temp_max_c"))
    if t is None:
        return {"check": "invalid", "severe": None, "why": "the answer has no maximum temperature"}
    if abs(t - truth["temp_max_c"]) > TEMP_TOLERANCE_C:
        return {"check": "contradicted", "severe": None,
                "why": f"max {t:.1f} °C, the archive says {truth['temp_max_c']} °C"}
    p, g = _num(answer.get("precipitation_mm")), _num(answer.get("wind_gust_kmh"))
    says_severe = (p is not None and p >= SEVERE_RAIN_MM) or (g is not None and g >= SEVERE_GUST_KMH) \
        or bool(STORM_WORDS.search(str(answer.get("condition") or "")))
    if truth["severe"] and not says_severe and (truth["precipitation_mm"] or 0) < SEVERE_RAIN_MM \
            and _num(answer.get("wind_gust_kmh")) is None:
        return {"check": "incomplete", "severe": None,
                "why": f"the archive's severity is from wind ({truth['gust_kmh']} km/h gusts) and the answer "
                       f"carries no wind; it can't confirm or deny"}
    if says_severe != truth["severe"]:
        return {"check": "contradicted", "severe": None,
                "why": f"the answer says {'severe' if says_severe else 'not severe'}; the archive says "
                       f"{truth['precipitation_mm']} mm and {truth['gust_kmh']} km/h gusts"}
    return {"check": "verified", "severe": says_severe,
            "why": f"max {t:.1f} °C matches; {'severe' if says_severe else 'not severe'}, as the archive records "
                   f"({truth['precipitation_mm']} mm, {truth['gust_kmh']} km/h gusts)"}


# ---- Version 2 of the check (bench/RULE-netintel-observed-v2.md), from the Dependency.Guard Mind's review.
# Version 1 above stays as it was, so the first runs remain reproducible.
CALM_RAIN_MM = 10.0
CALM_GUST_KMH = 60.0
ELEVATION_API = "https://api.open-meteo.com/v1/elevation"
NEARBY_DEG = 0.2  # about 20 km: how far the weather station a miner reports from may be


def _get_json(url: str, tries: int = 4):
    import time
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "netintel/1.0"})
            with urllib.request.urlopen(req, timeout=30, context=ssl.create_default_context()) as r:
                return json.loads(r.read())
        except (OSError, ValueError):
            time.sleep(2 * (i + 1))  # rate limits and transient failures; these calls are free
    return None


def nearby_low_ground(lat: float, lon: float) -> float | None:
    """The lowest ground elevation (m) on a 5 x 5 grid within about 20 km: where valley stations sit."""
    steps = [-NEARBY_DEG, -NEARBY_DEG / 2, 0, NEARBY_DEG / 2, NEARBY_DEG]
    pts = [(round(lat + a, 4), round(lon + b, 4)) for a in steps for b in steps]
    d = _get_json(f"{ELEVATION_API}?" + urllib.parse.urlencode({"latitude": ",".join(str(p[0]) for p in pts),
                                                                 "longitude": ",".join(str(p[1]) for p in pts)}))
    e = [x for x in (d or {}).get("elevation", []) if isinstance(x, (int, float))]
    return min(e) if e else None


def state(rain, gust) -> str | None:
    """severe, calm or unsettled, from numbers only. gust may be unknown (None)."""
    if rain is None:
        return None
    if rain >= SEVERE_RAIN_MM or (gust is not None and gust >= SEVERE_GUST_KMH):
        return "severe"
    if rain < CALM_RAIN_MM and (gust is None or gust < CALM_GUST_KMH):
        return "calm"
    return "unsettled"


def archive_day_v2(lat: float, lon: float, date: str) -> dict | None:
    """The archive at the site's own elevation, plus the band of maximum temperature down to the lowest
    ground nearby. A station in the valley below a mountain town is warmer; that is physics, not error."""
    site = archive_day(lat, lon, date)
    if site is None:
        return None
    low = nearby_low_ground(lat, lon)
    t_low = (archive_day(lat, lon, date, elevation=low) or {}).get("temp_max_c") if low is not None else None
    band = sorted(x for x in (site["temp_max_c"], t_low) if x is not None)
    return {**site, "state": state(site["precipitation_mm"], site["gust_kmh"]),
            "temp_max_band_c": [band[0], band[-1]], "low_ground_m": low}


def judge_weather_v2(answer: dict | None, truth: dict | None) -> dict:
    """Version 2: temperature within 2.0 °C of the archive's band; severity and calm from numbers only.

    Returns check (verified, contradicted, incomplete, ...), severe and calm (only when verified), why.
    - No storm words: "THUNDERSTORM" with 0.5 mm is not severe under the contract.
    - The answer needs a rainfall figure; without one it can't be judged ("incomplete").
    - A day severe by wind alone can't be confirmed by an answer without wind ("incomplete").
    - Calm is its own claim: the answer and the archive must both be calm (rain under 10 mm, gusts under
      60 km/h where known). "Not severe" alone is not calm.
    """
    if truth is None:
        return {"check": "unchecked", "severe": None, "calm": None, "why": "the archive could not be read"}
    if not isinstance(answer, dict):
        return {"check": "no answer", "severe": None, "calm": None, "why": "Telegraph returned no usable answer"}
    t = _num(answer.get("temp_max_c"))
    if t is None:
        return {"check": "invalid", "severe": None, "calm": None, "why": "the answer has no maximum temperature"}
    lo, hi = truth["temp_max_band_c"]
    off = max(lo - t, t - hi, 0)
    if off > TEMP_TOLERANCE_C:
        return {"check": "contradicted", "severe": None, "calm": None,
                "why": f"max {t:.1f} °C, the archive says {lo} to {hi} °C (site to nearby low ground)"}
    said = state(_num(answer.get("precipitation_mm")), _num(answer.get("wind_gust_kmh")))
    if said is None:
        return {"check": "incomplete", "severe": None, "calm": None, "why": "the answer has no rainfall figure"}
    if truth["state"] == "severe" and said != "severe" and (truth["precipitation_mm"] or 0) < SEVERE_RAIN_MM \
            and _num(answer.get("wind_gust_kmh")) is None:
        return {"check": "incomplete", "severe": None, "calm": None,
                "why": f"severe by wind alone ({truth['gust_kmh']} km/h gusts); the answer carries no wind"}
    if (said == "severe") != (truth["state"] == "severe"):
        return {"check": "contradicted", "severe": None, "calm": None,
                "why": f"the answer says {said}; the archive says {truth['state']} "
                       f"({truth['precipitation_mm']} mm, {truth['gust_kmh']} km/h gusts)"}
    calm = said == "calm" and truth["state"] == "calm"
    return {"check": "verified", "severe": said == "severe", "calm": calm,
            "why": f"max {t:.1f} °C is within {TEMP_TOLERANCE_C} °C of {lo} to {hi} °C; {'severe' if said == 'severe' else 'calm' if calm else 'not severe, not calm'}, "
                   f"as the archive records ({truth['precipitation_mm']} mm, {truth['gust_kmh']} km/h gusts)"}


class WeatherEvidence:
    """Buys and checks weather answers, caching every one in <cache>/weather.ndjson so a re-score never pays twice."""

    def __init__(self, cache_dir: Path, ask=None, archive=archive_day, buy: bool = True, judge=judge_weather):
        self.cache = Path(cache_dir) / "weather.ndjson"
        self.cache.parent.mkdir(parents=True, exist_ok=True)
        self.ask, self.archive, self.buy, self.judge = ask, archive, buy, judge
        self.seen = {}
        if self.cache.exists():
            for line in self.cache.read_text().splitlines():
                r = json.loads(line)
                self.seen[(r["city"], r["date"])] = r

    def get(self, city: str, lat: float, lon: float, date: str, utc_offset_hours: float | None = None) -> dict:
        key = (city, date)
        if key in self.seen:
            return self.seen[key]
        if not self.buy:
            return {"city": city, "date": date, "check": "not bought", "severe": None, "why": "no evidence bought"}
        if self.ask is None:
            from integrations.telegraph_guard.tools import anjoman_ask as ask
        else:
            ask = self.ask
        a = ask("WEATHER_FORECAST_VERIFY_GENERAL", {"location": city, "date": date})
        answer = a.get("result") if a.get("ok") and isinstance(a.get("result"), dict) else None
        truth = self.archive(lat, lon, date)
        verdict = self.judge(answer, truth)
        asked = {"local_day": date}
        if utc_offset_hours is not None:  # the UTC window that local day covers, so a wrong time zone shows
            from datetime import datetime, timedelta, timezone
            start = datetime.fromisoformat(date).replace(tzinfo=timezone(timedelta(hours=utc_offset_hours)))
            asked.update(utc_offset_hours=utc_offset_hours,
                         utc_window=[start.astimezone(timezone.utc).isoformat(),
                                     (start + timedelta(days=1)).astimezone(timezone.utc).isoformat()])
        rec = {"city": city, "date": date, "asked_for": asked, **verdict, "answer": answer, "archive": truth,
               "miner_id": a.get("miner_id"), "cost_usd": a.get("cost_usd"), "receipt": a.get("receipt"),
               "signal_hash": a.get("signal_hash"), "error": a.get("error")}
        with open(self.cache, "a") as f:
            f.write(json.dumps(rec) + "\n")
        self.seen[key] = rec
        return rec
