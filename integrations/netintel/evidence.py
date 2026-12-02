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


def archive_day(lat: float, lon: float, date: str) -> dict | None:
    """The archive's record for one day at a point: temp_max_c, precipitation_mm, gust_kmh, severe."""
    q = urllib.parse.urlencode({"latitude": lat, "longitude": lon, "start_date": date, "end_date": date,
                                "daily": "temperature_2m_max,precipitation_sum,wind_gusts_10m_max", "timezone": "auto"})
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


class WeatherEvidence:
    """Buys and checks weather answers, caching every one in <cache>/weather.ndjson so a re-score never pays twice."""

    def __init__(self, cache_dir: Path, ask=None, archive=archive_day, buy: bool = True):
        self.cache = Path(cache_dir) / "weather.ndjson"
        self.cache.parent.mkdir(parents=True, exist_ok=True)
        self.ask, self.archive, self.buy = ask, archive, buy
        self.seen = {}
        if self.cache.exists():
            for line in self.cache.read_text().splitlines():
                r = json.loads(line)
                self.seen[(r["city"], r["date"])] = r

    def get(self, city: str, lat: float, lon: float, date: str) -> dict:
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
        verdict = judge_weather(answer, truth)
        rec = {"city": city, "date": date, **verdict, "answer": answer, "archive": truth,
               "miner_id": a.get("miner_id"), "cost_usd": a.get("cost_usd"), "receipt": a.get("receipt"),
               "signal_hash": a.get("signal_hash"), "error": a.get("error")}
        with open(self.cache, "a") as f:
            f.write(json.dumps(rec) + "\n")
        self.seen[key] = rec
        return rec
