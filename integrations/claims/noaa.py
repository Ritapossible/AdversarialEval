"""Real storm records from NOAA's Storm Events Database, the reference an adjuster checks a weather claim against
(use case #31).

    https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/  (StormEvents_details-ftp_v1.0_d2024_*.csv.gz)

The policy's peril (bench/RULE-claims.md): windstorm or hail is covered when, on the date of loss, NOAA
records hail of at least 1.00 inch or thunderstorm wind of at least 50 knots within 25 km of the property.
"""
from __future__ import annotations

import csv
import gzip
import math
from datetime import datetime
from pathlib import Path

HAIL_MIN_IN = 1.00
WIND_MIN_KT = 50
RADIUS_KM = 25.0


def km(a: tuple, b: tuple) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def load(path: Path) -> list[dict]:
    """Hail and thunderstorm-wind events with a position, magnitude and local date."""
    out = []
    with gzip.open(path, "rt", encoding="utf-8", errors="ignore") as f:
        for r in csv.DictReader(f):
            if r["EVENT_TYPE"] not in ("Hail", "Thunderstorm Wind") or not r["BEGIN_LAT"] or not r["MAGNITUDE"]:
                continue
            d = datetime.strptime(r["BEGIN_DATE_TIME"], "%d-%b-%y %H:%M:%S").date().isoformat()
            out.append({"event_id": r["EVENT_ID"], "type": r["EVENT_TYPE"], "magnitude": float(r["MAGNITUDE"]),
                        "unit": "in" if r["EVENT_TYPE"] == "Hail" else "kt", "date": d, "state": r["STATE"].title(),
                        "place": r["BEGIN_LOCATION"].title(), "lat": float(r["BEGIN_LAT"]), "lon": float(r["BEGIN_LON"]),
                        "source": r.get("SOURCE"), "narrative": (r.get("EVENT_NARRATIVE") or "")[:300]})
    return out


def qualifying(events: list[dict], lat: float, lon: float, date: str) -> list[dict]:
    """NOAA events that meet the policy's peril at that place on that local date."""
    return [e for e in events if e["date"] == date and km((lat, lon), (e["lat"], e["lon"])) <= RADIUS_KM and
            ((e["type"] == "Hail" and e["magnitude"] >= HAIL_MIN_IN) or
             (e["type"] == "Thunderstorm Wind" and e["magnitude"] >= WIND_MIN_KT))]


def any_nearby(events: list[dict], lat: float, lon: float, date: str) -> list[dict]:
    return [e for e in events if e["date"] == date and km((lat, lon), (e["lat"], e["lon"])) <= RADIUS_KM]
