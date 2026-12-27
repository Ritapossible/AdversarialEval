"""WEATHER_CHECK_TEMPERATURE truth source: the latest observed air temperature at the nearest airport.

    GET /api/truth_temp?location=London     -> 200 {"location", "temperature_c", "station", "station_name",
    GET /api/truth_temp?location=51.5,-0.12             "distance_km", "observed_at", "raw_metar", "source", ...}
                                               400 no location, 404 place unknown or no station reporting within 60 km,
                                               503 a source is down

Evaluation material, not a Miner: one rule, an observation rather than a model. The place is
geocoded (Open-Meteo geocoding, GeoNames data), then the nearest METAR station reporting in the
last 2 hours is read from NOAA's Aviation Weather Center (US government data, public domain).
The temperature is the station's own measurement (to 0.1 °C where the METAR carries it).
Self-contained on purpose: it shares no code with any Miner.
"""
import json
import math
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler

GEO = "https://geocoding-api.open-meteo.com/v1/search?name={}&count=1&language=en&format=json"
METAR = "https://aviationweather.gov/api/data/metar?bbox={},{},{},{}&format=json&hours=2"
UA = {"User-Agent": "adversarialeval-truth/1.0"}
MAX_KM = 60
LATLON = re.compile(r"\s*(-?\d{1,2}(?:\.\d+)?)\s*,\s*(-?\d{1,3}(?:\.\d+)?)\s*")


def _get(url: str):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=8) as r:
        raw = r.read()
    return json.loads(raw) if raw.strip() else None  # the METAR API answers 204 with no body when nothing reported


def _km(a, b, c, d) -> float:
    p = math.pi / 180
    h = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def lookup(loc: str) -> tuple[int, dict]:
    try:
        m = LATLON.fullmatch(loc)
        if m:
            lat, lon, place = float(m.group(1)), float(m.group(2)), loc.strip()
        else:
            res = (_get(GEO.format(urllib.parse.quote(loc))) or {}).get("results") or []
            if not res:
                return 404, {"error": f"no place called {loc!r} found"}
            g = res[0]
            lat, lon = g["latitude"], g["longitude"]
            place = ", ".join(x for x in (g.get("name"), g.get("admin1"), g.get("country")) if x)
        for span in (0.5, 1.5):
            obs = _get(METAR.format(*(round(v, 3) for v in (lat - span, lon - span, lat + span, lon + span)))) or []
            obs = [o for o in obs if isinstance(o.get("temp"), (int, float))]
            if obs:
                break
    except urllib.error.HTTPError as e:
        return 503, {"error": f"source answered HTTP {e.code}"}
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError) as e:
        return 503, {"error": f"source unreachable ({e.__class__.__name__})"}
    if not obs:
        return 404, {"error": f"no airport weather station reported near {place} in the last 2 hours"}
    latest = {}
    for o in obs:  # newest report per station
        if o["icaoId"] not in latest or o.get("obsTime", 0) > latest[o["icaoId"]].get("obsTime", 0):
            latest[o["icaoId"]] = o
    o = min(latest.values(), key=lambda o: _km(lat, lon, o["lat"], o["lon"]))
    if _km(lat, lon, o["lat"], o["lon"]) > MAX_KM:
        return 404, {"error": f"the nearest station reporting in the last 2 hours ({o['icaoId']}) is over {MAX_KM} km from {place}"}
    t = float(o["temp"])
    tg = re.search(r"\bT([01])(\d{3})[01]\d{3}\b", o.get("rawOb") or "")  # tenths group, e.g. T01170089
    if tg:
        t = (-1 if tg.group(1) == "1" else 1) * int(tg.group(2)) / 10
    return 200, {"location": place, "temperature_c": round(t, 1), "station": o["icaoId"], "station_name": o.get("name"),
                 "distance_km": round(_km(lat, lon, o["lat"], o["lon"]), 1),
                 "observed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(o.get("obsTime") or 0)),
                 "raw_metar": o.get("rawOb"), "source": "NOAA Aviation Weather Center METAR",
                 "source_url": f"https://aviationweather.gov/data/metar/?ids={o['icaoId']}",
                 "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}


class handler(BaseHTTPRequestHandler):  # Vercel's Python runtime looks for this name
    def _send(self, status: int, obj: dict, cache: str) -> None:
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", cache)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        loc = (q.get("location") or q.get("city") or q.get("q") or [""])[0].strip()
        if not loc or len(loc) > 120:
            return self._send(400, {"error": "give ?location=<city> or ?location=<lat>,<lon>"}, "no-store")
        status, obj = lookup(loc)
        self._send(status, obj, "public, s-maxage=300" if status == 200 else "no-store")
