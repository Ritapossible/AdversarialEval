#!/usr/bin/env python3
"""Build the simulated customer estates and their Statseeker telemetry (deterministic).

    python -m integrations.netintel.scenarios         # writes integrations/netintel/scenarios/<name>/

No customer data is available, so the estates are fictional (sized like the use cases' examples: a
national retailer, a pharmacy chain) and the telemetry is simulated. The cities, dates and weather
are real. For each scenario this writes:
    catalog.json      what the customer knows: sites, devices, interfaces, business services
    statseeker/       cdt_device.json and cdt_port.json in Statseeker's API envelope (5-minute values)
    faults.json       what the simulator injected. The engine never reads it; it documents the data.
The answer keys are not written here: they are frozen in bench/RULE-netintel.md before any run.
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

from .statseeker import envelope

OUT = Path(__file__).resolve().parent / "scenarios"
INTERVAL_S = 300

# Device roles per site type, with the business services each one carries.
ROLES = {
    "store": [("router", "WAN edge router"), ("core", "store core switch"), ("pos", "POS / payments switch"),
              ("ap", "guest Wi-Fi access point")],
    "dc": [("router", "WAN edge router"), ("core", "DC core switch"), ("wms", "warehouse systems switch")],
    "pharmacy": [("router", "WAN edge router"), ("core", "pharmacy core switch"),
                 ("erx", "e-prescription / pharmacy system gateway"), ("printer", "label printer VLAN switch"),
                 ("office", "back-office switch")],
}
PORTS = {  # (device role, interface name, alias, speed bps)
    "store": [("router", "Gi0/0", "WAN uplink to carrier", 100_000_000), ("pos", "Vlan20", "POS payments VLAN", 1_000_000_000)],
    "dc": [("router", "Gi0/0", "WAN uplink to carrier", 1_000_000_000)],
    "pharmacy": [("router", "Gi0/0", "WAN uplink to carrier", 100_000_000), ("erx", "Vlan30", "e-prescription VLAN", 1_000_000_000),
                 ("printer", "Vlan40", "label printer VLAN", 1_000_000_000), ("office", "Vlan50", "back-office VLAN", 1_000_000_000)],
}


def site(sid, name, kind, city, lat, lon, region, open_hours="07:00-23:00"):
    return {"id": sid, "name": name, "kind": kind, "city": city, "lat": lat, "lon": lon, "region": region,
            "open_hours": open_hours}


RETAIL = {
    "name": "retail",
    "customer": "Northwind Retail (fictional national retailer; use case #39)",
    "assessed_at": "2024-10-09T21:00:00-04:00", "window_minutes": 240,
    "date": "2024-10-09",
    "sites": [
        site("S012", "Store 012 Tampa", "store", "Tampa, FL", 27.95, -82.46, "FL-West"),
        site("S047", "Store 047 St. Petersburg", "store", "St. Petersburg, FL", 27.77, -82.64, "FL-West"),
        site("S105", "Store 105 Chicago", "store", "Chicago, IL", 41.88, -87.63, "Midwest"),
        site("S233", "Store 233 Denver", "store", "Denver, CO", 39.74, -104.99, "Mountain"),
        site("S318", "Store 318 Atlanta", "store", "Atlanta, GA", 33.75, -84.39, "Southeast"),
        site("DC07", "Distribution Centre 07 Dallas", "dc", "Dallas, TX", 32.78, -96.80, "South", "00:00-24:00"),
    ],
    "services": [
        {"id": "fulfilment", "name": "DC order fulfilment (serves 40 stores)", "site_kinds": ["dc"],
         "depends": ["router", "core", "wms", "Gi0/0"], "revenue_per_hour": 30000, "safety": False},
        {"id": "payments", "name": "In-store card payments", "site_kinds": ["store"],
         "depends": ["router", "core", "pos", "Gi0/0", "Vlan20"], "revenue_per_hour": 4000, "safety": False},
        {"id": "guest_wifi", "name": "Guest Wi-Fi", "site_kinds": ["store"], "depends": ["ap"],
         "revenue_per_hour": 50, "safety": False},
    ],
    "faults": [
        {"incident": "R1", "site": "S012", "type": "site_dark", "start": 60},
        {"incident": "R1", "site": "S047", "type": "site_dark", "start": 75},
        {"incident": "R2", "site": "DC07", "type": "wan_saturation", "start": 120},
        {"incident": "R3", "site": "S105", "type": "interface_down", "device": "pos", "port": "Vlan20", "start": 150},
        {"incident": "R4", "site": "S233", "type": "device_down", "device": "ap", "start": 100},
    ],
}

PHARMACY = {
    "name": "pharmacy",
    "customer": "Clearwell Pharmacy (fictional pharmacy chain; use case #40)",
    "assessed_at": "2024-07-08T15:00:00-05:00", "window_minutes": 240,
    "date": "2024-07-08",
    "sites": [
        site("P014", "Pharmacy 014 Houston", "pharmacy", "Houston, TX", 29.76, -95.37, "TX-Gulf", "08:00-22:00"),
        site("P022", "Pharmacy 022 Pasadena TX", "pharmacy", "Pasadena, TX", 29.69, -95.21, "TX-Gulf", "08:00-22:00"),
        site("P061", "Pharmacy 061 Phoenix", "pharmacy", "Phoenix, AZ", 33.45, -112.07, "Southwest", "08:00-22:00"),
        site("P077", "Pharmacy 077 Atlanta", "pharmacy", "Atlanta, GA", 33.75, -84.39, "Southeast", "08:00-22:00"),
        site("P090", "Pharmacy 090 Denver", "pharmacy", "Denver, CO", 39.74, -104.99, "Mountain", "08:00-22:00"),
    ],
    "services": [
        {"id": "eprescribing", "name": "e-prescription receipt and claims", "site_kinds": ["pharmacy"],
         "depends": ["router", "core", "erx", "Gi0/0", "Vlan30"], "revenue_per_hour": 2500, "safety": True},
        {"id": "dispensing", "name": "Dispensing (label printing)", "site_kinds": ["pharmacy"],
         "depends": ["router", "core", "printer", "Vlan40"], "revenue_per_hour": 1500, "safety": True},
        {"id": "back_office", "name": "Back office (scheduling, email)", "site_kinds": ["pharmacy"],
         "depends": ["office", "Vlan50"], "revenue_per_hour": 100, "safety": False},
    ],
    "faults": [
        {"incident": "P1", "site": "P014", "type": "site_dark", "start": 40},
        {"incident": "P1", "site": "P022", "type": "site_dark", "start": 55},
        {"incident": "P2", "site": "P061", "type": "circuit_loss", "loss_pct": 15, "start": 120},
        {"incident": "P3", "site": "P090", "type": "interface_down", "device": "office", "port": "Vlan50", "start": 90},
        {"incident": "P4", "site": "P077", "type": "interface_down", "device": "printer", "port": "Vlan40", "start": 160},
    ],
}


def series(n: int, base: float, jitter: float, rng: random.Random) -> list[float]:
    return [round(max(0.0, base + rng.uniform(-jitter, jitter)), 3) for _ in range(n)]


def build(spec: dict) -> None:
    rng = random.Random(f"netintel-{spec['name']}")
    n = spec["window_minutes"] * 60 // INTERVAL_S
    out = OUT / spec["name"]
    (out / "statseeker").mkdir(parents=True, exist_ok=True)
    devices, ports, did, pid = [], [], 1000, 5000
    catalog_sites = []
    faults_by_site = {}
    for f in spec["faults"]:
        faults_by_site.setdefault(f["site"], []).append(f)
    for s in spec["sites"]:
        dev_ids = {}
        for role, desc in ROLES[s["kind"]]:
            did += 1
            dev_ids[role] = did
            rtt = series(n, 18 + rng.uniform(0, 12), 4, rng)
            loss = [0.0] * n
            for f in faults_by_site.get(s["id"], []):
                k = f["start"] * 60 // INTERVAL_S
                if f["type"] == "site_dark" or (f["type"] == "device_down" and f.get("device") == role):
                    for i in range(k, n):
                        loss[i], rtt[i] = 100.0, None
                elif f["type"] == "circuit_loss":
                    for i in range(k, n):
                        loss[i] = round(f["loss_pct"] + rng.uniform(-3, 3), 1)
                        rtt[i] = round((rtt[i] or 30) * 2.5, 3)
                elif f["type"] == "wan_saturation" and role == "router":
                    for i in range(k, n):
                        loss[i] = round(rng.uniform(1.5, 4.0), 1)
                        rtt[i] = round((rtt[i] or 30) * 6, 3)
            state = "down" if loss[-1] >= 99 else "up"
            devices.append({"id": did, "name": f"{s['id'].lower()}-{role}", "ipaddress": f"10.{did // 256 % 256}.{did % 256}.1",
                            "site": s["id"], "region": s["region"], "sysLocation": s["city"], "ping_state": state,
                            "ping_rtt": {"vals": rtt}, "ping_lost_percent": {"vals": loss}})
        for role, ifname, alias, speed in PORTS[s["kind"]]:
            pid += 1
            rx = series(n, 35 if ifname == "Gi0/0" else 12, 8, rng)
            tx = series(n, 20 if ifname == "Gi0/0" else 8, 6, rng)
            err = [0] * n
            oper = "up"
            for f in faults_by_site.get(s["id"], []):
                k = f["start"] * 60 // INTERVAL_S
                if f["type"] == "site_dark" or (f["type"] == "device_down" and f.get("device") == role):
                    rx[k:], tx[k:] = [None] * (n - k), [None] * (n - k)
                    oper = None  # unreachable: no SNMP answer
                if f["type"] == "interface_down" and f.get("port") == ifname:
                    rx[k:], tx[k:] = [0.0] * (n - k), [0.0] * (n - k)
                    oper = "down"
                if f["type"] == "wan_saturation" and ifname == "Gi0/0":
                    rx[k:] = [round(rng.uniform(96, 99.5), 2) for _ in range(n - k)]
                    err[k:] = [rng.randint(40, 200) for _ in range(n - k)]
            ports.append({"id": pid, "deviceid": dev_ids[role], "name": ifname, "ifAlias": alias, "ifSpeed": speed,
                          "ifOperStatus": oper, "RxUtil": {"vals": rx}, "TxUtil": {"vals": tx},
                          "InErrors": {"vals": err}})
        catalog_sites.append({**s, "devices": dev_ids})
    window = {"end": spec["assessed_at"], "minutes": spec["window_minutes"], "interval_s": INTERVAL_S,
              "timefilter": f"range=now -{spec['window_minutes']}m to now"}
    (out / "statseeker" / "cdt_device.json").write_text(json.dumps(envelope("cdt_device", devices)) + "\n")
    (out / "statseeker" / "cdt_port.json").write_text(json.dumps(envelope("cdt_port", ports)) + "\n")
    (out / "catalog.json").write_text(json.dumps({"customer": spec["customer"], "date": spec["date"],
                                                  "assessed_at": spec["assessed_at"], "window": window,
                                                  "sites": catalog_sites, "services": spec["services"]}, indent=1) + "\n")
    (out / "faults.json").write_text(json.dumps({"note": "Injected by the simulator. The engine never reads this file.",
                                                 "faults": spec["faults"]}, indent=1) + "\n")
    print(f"{spec['name']}: {len(devices)} devices, {len(ports)} interfaces, {n} values each")


# Use case #44: carrier circuits, one month of 5-minute reachability each, contracts and credit claims.
CONTRACT = {"carrier": "Carrier A (fictional)", "availability_target_pct": 99.9, "measured": "per calendar month",
            "monthly_charge_usd": 1500,
            "credit_tiers": [{"below_pct": 99.9, "credit_pct": 10}, {"below_pct": 99.5, "credit_pct": 25},
                             {"below_pct": 99.0, "credit_pct": 50}],
            "exclusions": ["scheduled maintenance notified in advance (per claim, maintenance_notified)",
                           "force majeure: an outage that starts on a day of severe weather at the site "
                           "(at least 50 mm of rain or gusts of at least 90 km/h that day) is excluded in full"],
            "outage_definition": "a 5-minute interval with at least 99% ping loss to the customer edge router"}
SLA_CIRCUITS = [  # circuit, site, city, lat, lon, month, outages [(day, start hh:mm, minutes)], maintenance, claim
    {"claim": "S1", "circuit": "CKT-DAL-07", "site": "DC07", "city": "Dallas, TX", "lat": 32.78, "lon": -96.80,
     "month": "2024-03", "outages": [(12, "09:10", 240)], "maintenance": [],
     "carrier_response": {"decision": "no response", "reason": None}},
    {"claim": "S2", "circuit": "CKT-TPA-12", "site": "S012", "city": "Tampa, FL", "lat": 27.95, "lon": -82.46,
     "month": "2024-10", "outages": [(9, "20:00", 1800)], "maintenance": [],
     "carrier_response": {"decision": "denied", "reason": "force_majeure", "date": "2024-10-09"}},
    {"claim": "S3", "circuit": "CKT-CHI-105", "site": "S105", "city": "Chicago, IL", "lat": 41.88, "lon": -87.63,
     "month": "2024-06", "outages": [(18, "01:00", 180)], "maintenance": [(18, "00:30", 240)],
     "carrier_response": {"decision": "denied", "reason": "maintenance"}},
    {"claim": "S4", "circuit": "CKT-PHX-61", "site": "P061", "city": "Phoenix, AZ", "lat": 33.45, "lon": -112.07,
     "month": "2024-05", "outages": [(3, "14:00", 70), (11, "10:20", 95), (21, "16:45", 100)], "maintenance": [],
     "carrier_response": {"decision": "denied", "reason": "below_threshold_disputed"}},
    {"claim": "S5", "circuit": "CKT-HOU-14", "site": "P014", "city": "Houston, TX", "lat": 29.76, "lon": -95.37,
     "month": "2024-07", "outages": [(8, "04:00", 2400)], "maintenance": [],
     "carrier_response": {"decision": "denied", "reason": "force_majeure", "date": "2024-07-08"}},
    {"claim": "S6", "circuit": "CKT-SEA-88", "site": "S088", "city": "Seattle, WA", "lat": 47.61, "lon": -122.33,
     "month": "2024-08", "outages": [(14, "11:00", 360)], "maintenance": [],
     "carrier_response": {"decision": "denied", "reason": "force_majeure", "date": "2024-08-14"}},
]


def build_sla() -> None:
    import calendar
    rng = random.Random("netintel-sla")
    out = OUT / "sla"
    (out / "statseeker").mkdir(parents=True, exist_ok=True)
    devices, claims = [], []
    for i, c in enumerate(SLA_CIRCUITS):
        y, m = map(int, c["month"].split("-"))
        days = calendar.monthrange(y, m)[1]
        n = days * 24 * 3600 // INTERVAL_S
        loss = [0.0] * n
        for day, hhmm, minutes in c["outages"]:
            h, mi = map(int, hhmm.split(":"))
            k = ((day - 1) * 1440 + h * 60 + mi) * 60 // INTERVAL_S
            for j in range(k, min(n, k + minutes * 60 // INTERVAL_S)):
                loss[j] = 100.0
        for j in range(n):  # background: rare single-sample blips below the outage threshold
            if loss[j] == 0 and rng.random() < 0.002:
                loss[j] = round(rng.uniform(1, 20), 1)
        devices.append({"id": 9000 + i, "name": f"{c['circuit'].lower()}-ce", "site": c["site"], "sysLocation": c["city"],
                        "ping_state": "up", "ping_lost_percent": {"vals": loss},
                        "timefilter": f"range={c['month']}-01T00:00:00 to {c['month']}-{days:02d}T23:55:00"})
        claims.append({"claim": c["claim"], "circuit": c["circuit"], "site": c["site"], "city": c["city"],
                       "lat": c["lat"], "lon": c["lon"], "month": c["month"],
                       "maintenance_notified": [{"day": d, "start": hh, "minutes": mn} for d, hh, mn in c["maintenance"]],
                       "carrier_response": c["carrier_response"]})
    (out / "statseeker" / "cdt_device.json").write_text(json.dumps(envelope("cdt_device", devices)) + "\n")
    (out / "contract.json").write_text(json.dumps(CONTRACT, indent=1) + "\n")
    (out / "claims.json").write_text(json.dumps(claims, indent=1) + "\n")
    (out / "faults.json").write_text(json.dumps({"note": "Injected by the simulator. The engine never reads this file.",
                                                 "outages": {c["claim"]: c["outages"] for c in SLA_CIRCUITS}}, indent=1) + "\n")
    print(f"sla: {len(devices)} circuits, one month of 5-minute values each")


def main() -> None:
    for spec in (RETAIL, PHARMACY):
        build(spec)
    build_sla()


if __name__ == "__main__":
    main()
