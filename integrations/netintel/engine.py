"""Turn Statseeker telemetry into business-impact incidents and a recovery queue (use cases 39, 40, 41).

Input: the customer's catalog (sites, devices, interfaces, business services and what they depend on)
and Statseeker telemetry (cdt_device, cdt_port). Never the simulator's fault list.

1. Detect, per site, from the last 30 minutes of the window:
   - device down: at least 99% ping loss in the last 3 samples;
   - circuit loss: average ping loss of at least 5%;
   - latency: average round trip more than 3 times the window's first 30 minutes;
   - interface down: ifOperStatus "down";
   - saturation: average RxUtil or TxUtil of at least 90%.

   A site whose devices are all down is dark.
2. Group into incidents. Dark sites in the same region at the same time form one regional incident.
3. Classify the cause (use case 41). A regional blackout is "severe_weather" only when verified weather
   evidence says so; otherwise "regional_outage", which may be a carrier or power fault. The weather asked
   about is the site's local day on which the blackout began (the earliest site in the region to go dark;
   at the latest the start of the window), so a storm that struck in the evening is asked about that day.
4. Map business impact: each service at the site depends on device roles and interfaces. A down
   dependency stops the service; a degraded one halves it. Revenue at risk per hour adds up; a
   patient-safety service (pharmacy) triples the priority.
5. Recovery queue: every incident the network team can act on, by priority. Severe-weather incidents go
   to the emergency path instead: no field dispatch into a storm, fail over to cellular, re-check after.

baseline_queue() is the conventional comparison: threshold alarms ranked by severity
(device down 3, interface down 2, degraded 1), then by how many elements alarm.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone

TAIL = 6  # 30 minutes of 5-minute samples
INTERVAL_S = 300


def _vals(field) -> list:
    return list((field or {}).get("vals") or []) if isinstance(field, dict) else []


def _mean(xs):
    xs = [x for x in xs if isinstance(x, (int, float))]
    return sum(xs) / len(xs) if xs else None


def detect(catalog: dict, devices: list[dict], ports: list[dict]) -> dict[str, list[dict]]:
    """Findings per site id."""
    by_site = defaultdict(list)
    role_of = {}
    for s in catalog["sites"]:
        for role, did in s["devices"].items():
            role_of[did] = (s["id"], role)
    for d in devices:
        site, role = role_of.get(d["id"], (d.get("site"), d.get("name")))
        loss, rtt = _vals(d.get("ping_lost_percent")), _vals(d.get("ping_rtt"))
        if loss and all(isinstance(x, (int, float)) and x >= 99 for x in loss[-3:]):
            k = len(loss)
            while k > 0 and isinstance(loss[k - 1], (int, float)) and loss[k - 1] >= 99:
                k -= 1
            by_site[site].append({"kind": "device_down", "role": role, "device": d["name"],
                                  "down_for_s": (len(loss) - k) * INTERVAL_S})
            continue
        if (_mean(loss[-TAIL:]) or 0) >= 5:
            by_site[site].append({"kind": "circuit_loss", "role": role, "device": d["name"],
                                  "loss_pct": round(_mean(loss[-TAIL:]), 1)})
        base, now = _mean(rtt[:TAIL]), _mean(rtt[-TAIL:])
        if base and now and now > 3 * base:
            by_site[site].append({"kind": "latency", "role": role, "device": d["name"],
                                  "rtt_ms": round(now, 1), "baseline_ms": round(base, 1)})
    dev_site = {d["id"]: role_of.get(d["id"], (d.get("site"), None))[0] for d in devices}
    for p in ports:
        site = dev_site.get(p["deviceid"])
        if p.get("ifOperStatus") == "down":
            by_site[site].append({"kind": "interface_down", "port": p["name"], "alias": p.get("ifAlias")})
            continue
        rx, tx = _mean(_vals(p.get("RxUtil"))[-TAIL:]), _mean(_vals(p.get("TxUtil"))[-TAIL:])
        if max(rx or 0, tx or 0) >= 90:
            by_site[site].append({"kind": "saturation", "port": p["name"], "alias": p.get("ifAlias"),
                                  "util_pct": round(max(rx or 0, tx or 0), 1),
                                  "errors_per_5min": round(_mean(_vals(p.get("InErrors"))[-TAIL:]) or 0)})
    return by_site


def incidents(catalog: dict, findings: dict[str, list[dict]]) -> list[dict]:
    sites = {s["id"]: s for s in catalog["sites"]}
    dark = [sid for sid, f in findings.items()
            if sid in sites and {x["role"] for x in f if x["kind"] == "device_down"} >= set(sites[sid]["devices"])]
    out, used = [], set()
    by_region = defaultdict(list)
    for sid in dark:
        by_region[sites[sid]["region"]].append(sid)
    for region, sids in sorted(by_region.items()):
        kind = "regional_dark" if len(sids) > 1 else "site_dark"
        # a site is dark from when its last device went down; the region from its first dark site
        dark_for = max(min(x["down_for_s"] for x in findings[sid] if x["kind"] == "device_down") for sid in sids)
        out.append({"id": f"{kind}:{region}" if len(sids) > 1 else f"site_dark:{sids[0]}", "kind": kind,
                    "sites": sorted(sids), "region": region, "dark_for_s": dark_for,
                    "findings": [{"kind": "site_dark"}]})
        used.update(sids)
    for sid, fs in sorted(findings.items()):
        if sid in used or sid not in sites:
            continue
        # One root per site for the WAN path: every device behind a saturated or lossy uplink shows
        # loss and latency too. Those are symptoms, folded into the root incident.
        wan_sat = [f for f in fs if f["kind"] == "saturation" and f.get("port") == "Gi0/0"]
        router_loss = [f for f in fs if f["kind"] == "circuit_loss" and f.get("role") == "router"]
        path = [f for f in fs if f["kind"] in ("circuit_loss", "latency")]
        rest = [f for f in fs if f not in wan_sat and f not in path]
        if wan_sat:
            out.append({"id": f"saturation:{sid}:Gi0/0", "kind": "saturation", "sites": [sid],
                        "region": sites[sid]["region"], "findings": wan_sat + path})
        elif router_loss:
            out.append({"id": f"circuit_loss:{sid}", "kind": "circuit_loss", "sites": [sid],
                        "region": sites[sid]["region"], "findings": router_loss + [f for f in path if f not in router_loss]})
        else:
            rest += path
        for f in rest:
            key = f.get("port") or f.get("role")
            out.append({"id": f"{f['kind']}:{sid}:{key}", "kind": f["kind"], "sites": [sid],
                        "region": sites[sid]["region"], "findings": [f]})
    return out


CAUSES = {
    "site_dark": "site_unreachable", "device_down": "device_down", "interface_down": "interface_down",
    "saturation": "wan_saturation", "circuit_loss": "circuit_degradation", "latency": "latency_degradation",
}
ACTIONS = {
    "severe_weather": "Emergency path: no field dispatch into the storm; fail over to cellular backup where fitted; "
                      "re-check reachability when the weather clears.",
    "regional_outage": "Open a P1 with the carrier for every affected circuit and check utility power; "
                       "consider cellular failover.",
    "regional_unexplained": "Treat as a carrier or power fault (P1, check utility power, cellular failover); "
                            "the weather is not confirmed either way, so check it before dispatching.",
    "site_unreachable": "Check site power and the carrier circuit; dispatch if not restored in 30 minutes.",
    "wan_saturation": "Find the top talkers on the uplink, apply QoS to protect business traffic, and raise "
                      "a bandwidth upgrade if sustained.",
    "circuit_degradation": "Open a carrier ticket with the loss figures; move critical traffic to the backup path.",
    "interface_down": "Check the interface and its VLAN on the switch; remote bounce first, then dispatch.",
    "device_down": "Power-cycle remotely if possible; otherwise replace at the next visit.",
    "latency_degradation": "Watch; investigate the path if it persists.",
}


def began_on(inc: dict, catalog: dict, site: dict) -> str:
    """The site's local calendar day on which the incident began."""
    end = datetime.fromisoformat(catalog["window"]["end"])
    start = end - timedelta(seconds=inc.get("dark_for_s", 0))
    if "utc_offset_hours" in site:  # otherwise the window's own offset
        start = start.astimezone(timezone.utc) + timedelta(hours=site["utc_offset_hours"])
    return start.date().isoformat()


def classify(inc: dict, catalog: dict, weather=None, require_calm: bool = False) -> dict:
    """Cause and the evidence behind it. weather(site) returns verified evidence, or None; the site passed
    carries "date", the local day the blackout began.

    require_calm (rule version 2): "regional_outage" (a carrier or power fault) needs verified calm weather
    at every site. Otherwise the cause is "regional_unexplained": still actionable, but "not severe" is
    not the same claim as "calm"."""
    if inc["kind"] == "regional_dark":
        sites = {s["id"]: s for s in catalog["sites"]}
        ev = [weather({**sites[s], "date": began_on(inc, catalog, sites[s])}) for s in inc["sites"]] if weather else []
        verified = ev and all(e and e.get("check") == "verified" for e in ev)
        if verified and all(e.get("severe") for e in ev):
            return {"cause": "severe_weather", "evidence": ev}
        if require_calm and not (verified and all(e.get("calm") for e in ev)):
            return {"cause": "regional_unexplained", "evidence": ev}
        return {"cause": "regional_outage", "evidence": ev}
    return {"cause": CAUSES[inc["kind"]], "evidence": []}


def impact(inc: dict, catalog: dict) -> dict:
    sites = {s["id"]: s for s in catalog["sites"]}
    down, degraded = set(), set()
    if inc["kind"] in ("site_dark", "regional_dark"):
        down = {"*"}
    for f in inc["findings"]:
        if f["kind"] == "device_down":
            down.add(f["role"])
        elif f["kind"] == "interface_down":
            down.add(f["port"])
        elif f["kind"] in ("saturation", "circuit_loss"):
            degraded.add(f.get("port") or f.get("role"))
            degraded.add("router")
        elif f["kind"] == "latency":
            pass  # noticed, but no service is impaired by latency alone at these levels
    services, revenue, safety = [], 0.0, False
    for sid in inc["sites"]:
        kind = sites[sid]["kind"]
        for svc in catalog["services"]:
            if kind not in svc["site_kinds"]:
                continue
            deps = set(svc["depends"])
            if "*" in down or deps & down:
                factor, state = 1.0, "down"
            elif deps & degraded:
                factor, state = 0.5, "degraded"
            else:
                continue
            services.append({"site": sid, "service": svc["id"], "state": state})
            revenue += svc["revenue_per_hour"] * factor
            safety = safety or svc["safety"]
    priority = revenue * (3 if safety else 1)
    return {"services": services, "revenue_at_risk_per_hour": round(revenue), "patient_safety": safety,
            "priority": round(priority)}


def assess(catalog: dict, devices: list[dict], ports: list[dict], weather=None, require_calm: bool = False) -> dict:
    """The full assessment: every incident with cause, impact and action; the recovery queue; the emergency list."""
    incs = incidents(catalog, detect(catalog, devices, ports))
    for inc in incs:
        inc.update(classify(inc, catalog, weather, require_calm))
        inc.update(impact(inc, catalog))
        inc["action"] = ACTIONS[inc["cause"]]
    queue = sorted([i for i in incs if i["cause"] != "severe_weather" and i["services"]],
                   key=lambda i: (-i["priority"], i["id"]))
    emergency = [i for i in incs if i["cause"] == "severe_weather"]
    watch = [i for i in incs if i["cause"] != "severe_weather" and not i["services"]]
    return {"assessed_at": catalog.get("assessed_at"), "incidents": incs,
            "recovery_queue": [i["id"] for i in queue], "emergency_path": [i["id"] for i in emergency],
            "watch": [i["id"] for i in watch]}


def baseline_queue(catalog: dict, devices: list[dict], ports: list[dict]) -> list[str]:
    """Conventional threshold monitoring: alarms by severity, then by how many elements alarm."""
    sev = {"device_down": 3, "site_dark": 3, "interface_down": 2, "saturation": 1, "circuit_loss": 1, "latency": 1}
    incs = incidents(catalog, detect(catalog, devices, ports))
    scored = []
    for i in incs:
        n = len(i["sites"]) * (len(catalog["sites"][0]["devices"]) if i["kind"] in ("site_dark", "regional_dark") else 1)
        scored.append((-sev.get(i["kind"] if i["kind"] != "regional_dark" else "site_dark", 1), -n, i["id"]))
    return [s[2] for s in sorted(scored)]


def local_date(ts: str) -> str:
    return datetime.fromisoformat(ts).date().isoformat()
