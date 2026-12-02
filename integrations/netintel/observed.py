"""Build the observed scenarios: real reachability from RIPE Atlas probes, in Statseeker's envelope.

    python -m integrations.netintel.observed            # uses the cached raw results (fetches if missing)

Each site of a fictional customer is one real, public RIPE Atlas probe at that place. Every outage in
these scenarios happened: the probe really stopped reaching the internet at that time. What is fictional
is only the business layer: the customer's name, which site is a store or a pharmacy, and the revenue
figures. That mapping is listed in each scenario's source.json with the public URL of every probe's data.

Scenarios:
- observed-retail (#39): 10 Oct 2024, 06:00 UTC (02:00 in Florida), Hurricane Milton over Tampa Bay and
  Orlando; at the same moment, real outages in California, Tennessee, Minnesota and New York.
- observed-pharmacy (#40): 8 Jul 2024, 18:00 UTC (13:00 in Houston), Hurricane Beryl over Houston; at
  the same moment, real outages in California, Nevada, Colorado and Georgia.
- observed-sla (#44): seven real circuit-months (Jul and Oct 2024) with real outages, and a fictional
  carrier contract and carrier responses.
"""
from __future__ import annotations

import calendar
import json
from pathlib import Path

from integrations.netintel import atlas
from integrations.netintel.statseeker import envelope

OUT = Path(__file__).resolve().parent / "scenarios"
REFERENCE = {"2024-07": [52867, 34156, 33076, 3579, 3548], "2024-10": [52867, 34156, 1002511, 7199, 55114]}
CITY = {  # city centres, for the weather questions (probe locations are public but rounded by RIPE)
    "Tampa, FL": (27.95, -82.46), "Clearwater, FL": (27.97, -82.80), "Orlando, FL": (28.54, -81.38),
    "Los Angeles, CA": (34.05, -118.24), "San Jose, CA": (37.34, -121.89), "Chattanooga, TN": (35.05, -85.31),
    "Duluth, MN": (46.79, -92.10), "Buffalo, NY": (42.89, -78.88), "Chicago, IL": (41.88, -87.63),
    "Atlanta, GA": (33.75, -84.39), "Houston, TX": (29.76, -95.37), "Pasadena, TX": (29.69, -95.21),
    "Spring, TX": (30.08, -95.42), "Conroe, TX": (30.31, -95.46), "Morgan Hill, CA": (37.13, -121.65),
    "Las Vegas, NV": (36.17, -115.14), "Frisco, CO": (39.57, -106.10), "Cartersville, GA": (34.17, -84.80),
    "Phoenix, AZ": (33.45, -112.07), "Eugene, OR": (44.05, -123.09),
}

UTC_OFFSET = {  # summer time on both dates
    "FL": -4, "GA": -4, "TN": -4, "NY": -4, "MN": -5, "IL": -5, "TX": -5, "CO": -6, "AZ": -7, "NV": -7, "CA": -7, "OR": -7,
}

RETAIL = {
    "name": "observed-retail", "customer": "Northwind Retail (fictional; use case #39). Sites are real RIPE Atlas probes.",
    "moment": "2024-10-10T06:00:00Z", "assessed_at": "2024-10-10T02:00:00-04:00", "date": "2024-10-10",
    "window_minutes": 240, "month": "2024-10",
    "sites": [  # id, kind, city, region, probe
        ("S011", "store", "Tampa, FL", "FL-West", 50480), ("S012", "store", "Tampa, FL", "FL-West", 51482),
        ("S013", "store", "Tampa, FL", "FL-West", 7199), ("S021", "store", "Clearwater, FL", "FL-West", 52609),
        ("S022", "store", "Clearwater, FL", "FL-West", 33435), ("S023", "store", "Clearwater, FL", "FL-West", 60369),
        ("S024", "store", "Clearwater, FL", "FL-West", 16103), ("S031", "store", "Orlando, FL", "FL-Central", 52219),
        ("S032", "store", "Orlando, FL", "FL-Central", 52630), ("S041", "store", "Los Angeles, CA", "West", 7330),
        ("S042", "store", "San Jose, CA", "West", 7311), ("DC05", "dc", "Chattanooga, TN", "Southeast", 61246),
        ("S051", "store", "Duluth, MN", "Midwest", 801), ("S061", "store", "Buffalo, NY", "Northeast", 1008962),
        ("S071", "store", "Chicago, IL", "Midwest", 52867), ("S081", "store", "Atlanta, GA", "Southeast", 34156),
    ],
    "services": [
        {"id": "fulfilment", "name": "DC order fulfilment (serves 40 stores)", "site_kinds": ["dc"],
         "depends": ["router"], "revenue_per_hour": 30000, "safety": False},
        {"id": "payments", "name": "In-store card payments", "site_kinds": ["store"], "depends": ["router"],
         "revenue_per_hour": 4000, "safety": False},
    ],
}
PHARMACY = {
    "name": "observed-pharmacy", "customer": "Bayside Pharmacy (fictional; use case #40). Sites are real RIPE Atlas probes.",
    "moment": "2024-07-08T18:00:00Z", "assessed_at": "2024-07-08T13:00:00-05:00", "date": "2024-07-08",
    "window_minutes": 240, "month": "2024-07",
    "sites": [
        ("P011", "pharmacy", "Houston, TX", "TX-Gulf", 35701), ("P012", "pharmacy", "Pasadena, TX", "TX-Gulf", 35594),
        ("P013", "pharmacy", "Spring, TX", "TX-Gulf", 27214), ("P014", "pharmacy", "Conroe, TX", "TX-Gulf", 62396),
        ("P015", "pharmacy", "Houston, TX", "TX-Gulf", 26735), ("P016", "pharmacy", "Houston, TX", "TX-Gulf", 3579),
        ("P017", "pharmacy", "Houston, TX", "TX-Gulf", 34691), ("P021", "pharmacy", "San Jose, CA", "West", 345),
        ("P022", "pharmacy", "Morgan Hill, CA", "West", 14226), ("CF01", "central_fill", "Las Vegas, NV", "Mountain", 60822),
        ("P031", "pharmacy", "Frisco, CO", "Mountain-North", 1194), ("OF01", "office", "Cartersville, GA", "Southeast", 12144),
        ("P041", "pharmacy", "Phoenix, AZ", "Southwest", 33076), ("P051", "pharmacy", "Atlanta, GA", "Southeast", 34156),
    ],
    "services": [
        {"id": "central_fill", "name": "Central fill: prescriptions for 60 pharmacies (patient safety)",
         "site_kinds": ["central_fill"], "depends": ["router"], "revenue_per_hour": 20000, "safety": True},
        {"id": "e_prescriptions", "name": "E-prescriptions and dispensing (patient safety)", "site_kinds": ["pharmacy"],
         "depends": ["router"], "revenue_per_hour": 2500, "safety": True},
        {"id": "back_office", "name": "Regional back office", "site_kinds": ["office"], "depends": ["router"],
         "revenue_per_hour": 500, "safety": False},
    ],
}
SLA = [  # claim, probe, city, month, UTC offset (hours), carrier response
    ("R1", 27214, "Spring, TX", "2024-07", -5, {"reason": "force_majeure", "text": "Hurricane Beryl"}),
    ("R2", 60369, "Clearwater, FL", "2024-10", -4, {"reason": "force_majeure", "text": "Hurricane Milton"}),
    ("R3", 52609, "Clearwater, FL", "2024-10", -4, {"reason": "force_majeure", "text": "Hurricane Milton and its aftermath"}),
    ("R4", 1194, "Frisco, CO", "2024-07", -6, {"reason": "force_majeure", "text": "severe weather in the region"}),
    ("R5", 3483, "Eugene, OR", "2024-10", -7, {"reason": "none", "text": "no response"}),
    ("R6", 16103, "Clearwater, FL", "2024-10", -4, {"reason": "target_met", "text": "availability target met"}),
    ("R7", 7199, "Tampa, FL", "2024-10", -4, {"reason": "target_met", "text": "availability target met"}),
]
CONTRACT = {"carrier": "Carrier A (fictional)", "availability_target_pct": 99.9, "measured": "per calendar month (UTC)",
            "monthly_charge_usd": 1500,
            "credit_tiers": [{"below_pct": 99.9, "credit_pct": 10}, {"below_pct": 99.5, "credit_pct": 25},
                             {"below_pct": 99.0, "credit_pct": 50}],
            "exclusions": ["intervals RIPE Atlas did not measure at all (no data from any reference probe)",
                           "force majeure: an outage that starts on a day (site local time) of severe weather at the "
                           "site (at least 50 mm of rain or gusts of at least 90 km/h that day) is excluded in full"]}


def _ts(iso: str) -> int:
    from datetime import datetime
    return int(datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp())


def _month(ym: str) -> tuple[int, int]:
    y, m = map(int, ym.split("-"))
    return calendar.timegm((y, m, 1, 0, 0, 0)), calendar.timegm((y + (m == 12), m % 12 + 1, 1, 0, 0, 0))


def build_moment(spec: dict, offline: bool = False) -> None:
    stop = _ts(spec["moment"])
    start = stop - spec["window_minutes"] * 60
    n = spec["window_minutes"] * 60 // atlas.INTERVAL_S
    refs = [atlas.fetch(p, start, stop, offline=offline) for p in REFERENCE[spec["month"]]]
    gaps = atlas.platform_gaps(refs, start, n)
    devices, sites, sources = [], [], []
    for i, (sid, kind, city, region, probe) in enumerate(spec["sites"]):
        raw = atlas.fetch(probe, start, stop, offline=offline)
        rtt, loss = atlas.series(raw, start, n, gaps)
        did = 2001 + i
        lat, lon = CITY[city]
        devices.append({"id": did, "name": f"{sid.lower()}-router", "site": sid, "region": region, "sysLocation": city,
                        "ping_state": "down" if (loss[-1] or 0) >= 99 else "up",
                        "ping_rtt": {"vals": rtt}, "ping_lost_percent": {"vals": loss},
                        "ping_samples": {"vals": atlas.samples(raw, start, n)}})
        sites.append({"id": sid, "name": f"{kind.replace('_', ' ')} {sid} {city}", "kind": kind, "city": city,
                      "lat": lat, "lon": lon, "utc_offset_hours": UTC_OFFSET[city[-2:]], "region": region,
                      "devices": {"router": did}})
        sources.append({"site": sid, "ripe_atlas_probe": probe, "url": atlas.source_url(probe, start, stop)})
    out = OUT / spec["name"]
    (out / "statseeker").mkdir(parents=True, exist_ok=True)
    (out / "statseeker" / "cdt_device.json").write_text(json.dumps(envelope("cdt_device", devices)) + "\n")
    (out / "statseeker" / "cdt_port.json").write_text(json.dumps(envelope("cdt_port", [])) + "\n")
    window = {"end": spec["assessed_at"], "minutes": spec["window_minutes"], "interval_s": atlas.INTERVAL_S,
              "timefilter": f"range=now -{spec['window_minutes']}m to now"}
    (out / "catalog.json").write_text(json.dumps({"customer": spec["customer"], "date": spec["date"],
                                                  "assessed_at": spec["assessed_at"], "window": window,
                                                  "sites": sites, "services": spec["services"]}, indent=1) + "\n")
    (out / "source.json").write_text(json.dumps({
        "telemetry": "RIPE Atlas built-in measurement 1001 (IPv4 ping to a DNS root server, every 4 minutes), public data",
        "window_utc": [start, stop], "reference_probes": REFERENCE[spec["month"]],
        "reference_reporting_min": min(sum(1 for r in refs if atlas.samples(r, start, n)[i]) for i in range(n)),
        "platform_gap_intervals": sorted(gaps), "sites": sources}, indent=1) + "\n")
    down = [d["site"] for d in devices if d["ping_state"] == "down"]
    print(f"{spec['name']}: {len(devices)} sites, {n} values each, down at the moment: {', '.join(down)}")


def build_sla(offline: bool = False) -> None:
    out = OUT / "observed-sla"
    (out / "statseeker").mkdir(parents=True, exist_ok=True)
    devices, claims, sources = [], [], []
    for i, (cid, probe, city, month, offset, response) in enumerate(SLA):
        start, stop = _month(month)
        n = (stop - start) // atlas.INTERVAL_S
        refs = [atlas.fetch(p, start, stop, offline=offline) for p in REFERENCE[month]]
        gaps = atlas.platform_gaps(refs, start, n)
        raw = atlas.fetch(probe, start, stop, offline=offline)
        rtt, loss = atlas.series(raw, start, n, gaps)
        lat, lon = CITY[city]
        devices.append({"id": 9101 + i, "name": f"ckt-{cid.lower()}-ce", "site": cid, "sysLocation": city,
                        "ping_rtt": {"vals": rtt}, "ping_lost_percent": {"vals": loss},
                        "ping_samples": {"vals": atlas.samples(raw, start, n)}})
        claims.append({"claim": cid, "circuit": f"CKT-{cid}", "site": cid, "city": city, "lat": lat, "lon": lon,
                       "month": month, "utc_offset_hours": offset, "maintenance_notified": [],
                       "carrier_response": response})
        sources.append({"claim": cid, "ripe_atlas_probe": probe, "url": atlas.source_url(probe, start, stop),
                        "platform_gap_intervals": len(gaps)})
    (out / "statseeker" / "cdt_device.json").write_text(json.dumps(envelope("cdt_device", devices)) + "\n")
    (out / "claims.json").write_text(json.dumps(claims, indent=1) + "\n")
    (out / "contract.json").write_text(json.dumps(CONTRACT, indent=1) + "\n")
    (out / "source.json").write_text(json.dumps({
        "telemetry": "RIPE Atlas built-in measurement 1001, public data; one probe per circuit, a whole month each",
        "reference_probes": REFERENCE, "claims": sources}, indent=1) + "\n")
    print(f"observed-sla: {len(claims)} circuit-months")


def main() -> None:
    import sys
    offline = "--offline" in sys.argv
    build_moment(RETAIL, offline)
    build_moment(PHARMACY, offline)
    build_sla(offline)


if __name__ == "__main__":
    main()
