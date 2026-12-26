"""DNS and TLS Facts: what two public resolvers and a live TLS handshake say, right now.

Intents:
  /dns    DNS_RECORD_LOOKUP_GENERAL  has_record : the {type} lookup for {name} returned a record
  /email  EMAIL_SECURITY_GENERAL     lookup_ok  : the {type} lookup for {domain} ended NOERROR
  /tls    SSL_VERIFICATION_CERT      certificate_valid : the certificate of {host} is valid and trusted

DNS is asked of two independent DNS-over-HTTPS resolvers (Cloudflare and Google). When they agree,
the answer is verified. When they disagree, it is not, and both answers are shown. When only one
answers, its answer is returned with lower confidence and the gap listed.

TLS is a real handshake with the system trust store, SNI and hostname checking. A verification
failure (expired, self-signed, wrong host, untrusted chain) is a verified "false" with the reason.
A host that cannot be reached is unverified, because it says nothing about the certificate.
A certificate that verifies is then looked up in its CA's revocation list (the CRL named in the
certificate, which most public CAs include): listed means a verified "false". If the CRL
cannot be read, the handshake result stands and the gap is listed. The CRL signature is not
re-checked; its URL comes from a certificate that has just verified.

Integrity guard: a network that intercepts TLS (a proxy re-signing traffic) makes every certificate
look valid, and a missing trust store makes every certificate look invalid. Before trusting a
handshake, the service checks two canaries: a certificate known to be expired must fail and a
known-good one must pass. If either does not, every TLS answer abstains instead of being wrong.
"""
from __future__ import annotations

import ipaddress
import re
import socket
import ssl
import threading
import time
import urllib.parse
from typing import Callable

from ..kit import params as P
from ..kit.answer import Answer, Evidence, unverified
from ..kit.http import Fetcher, HttpFetcher, SourceError
from ..kit.service import Endpoint, MissingParam, Param, Service, Source

RESOLVERS = (
    ("Cloudflare DoH", "https://cloudflare-dns.com/dns-query?name={name}&type={type}"),
    ("Google Public DNS DoH", "https://dns.google/resolve?name={name}&type={type}"),
)
RCODES = {0: "NOERROR", 1: "FORMERR", 2: "SERVFAIL", 3: "NXDOMAIN", 4: "NOTIMP", 5: "REFUSED"}
TYPES = {"A": 1, "NS": 2, "CNAME": 5, "SOA": 6, "PTR": 12, "MX": 15, "TXT": 16, "AAAA": 28,
         "SRV": 33, "CAA": 257, "DS": 43, "DNSKEY": 48, "HTTPS": 65, "SVCB": 64}
DNS_TYPES = ("A", "AAAA", "CNAME", "MX", "NS", "TXT", "SOA", "CAA", "SRV", "PTR")
# Email words that are not record types: the record they live in, said so in the answer.
EMAIL_ALIASES = {"SPF": ("TXT", ""), "DMARC": ("TXT", "_dmarc."), "MTA-STS": ("TXT", "_mta-sts."),
                 "MTASTS": ("TXT", "_mta-sts."), "TLSRPT": ("TXT", "_smtp._tls."), "BIMI": ("TXT", "default._bimi.")}
CANARY = "expired.badssl.com"  # its certificate expired in 2015; it must never verify
CONTROL = "www.google.com"      # a certificate that must always verify
CA_BUNDLES = ("/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt",
              "/etc/ssl/cert.pem", "/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem")


def trust_context() -> ssl.SSLContext:
    """The default context, plus a system CA bundle if Python's build did not find one."""
    import os
    ctx = ssl.create_default_context()
    if not ctx.get_ca_certs():
        for path in CA_BUNDLES:
            if os.path.exists(path):
                ctx.load_verify_locations(cafile=path)
                break
    return ctx


# ---------------------------------------------------------------- DNS

def ptr_name(name: str) -> str:
    try:
        return ipaddress.ip_address(name).reverse_pointer
    except ValueError:
        return name


def doh(name: str, rtype: str, f: Fetcher) -> list[dict]:
    """One result per resolver: {resolver, url, status, records} or {resolver, url, error}."""
    out = []
    for label, tmpl in RESOLVERS:
        url = tmpl.format(name=urllib.parse.quote(name), type=rtype)
        try:
            r = f.get(url, headers={"Accept": "application/dns-json"}, ttl=60)
            if r.status != 200:
                raise SourceError(f"HTTP {r.status}")
            d = r.json()
            want = TYPES.get(rtype)
            recs = [a.get("data") for a in d.get("Answer") or [] if a.get("type") == want]
            out.append({"resolver": label, "url": url, "status": int(d.get("Status", -1)), "records": recs})
        except (SourceError, ValueError) as e:
            out.append({"resolver": label, "url": url, "error": str(e)})
    return out


def _dns_evidence(results: list[dict]) -> list[Evidence]:
    ev = []
    for r in results:
        if "error" in r:
            ev.append(Evidence(r["resolver"], r["url"], f"no answer: {r['error']}"))
        else:
            recs = r["records"]
            shown = "; ".join(str(x) for x in recs[:5]) + (" ..." if len(recs) > 5 else "")
            ev.append(Evidence(r["resolver"], r["url"],
                               f"{RCODES.get(r['status'], r['status'])}, {len(recs)} record(s)" + (f": {shown}" if recs else "")))
    return ev


def dns_answer(name: str, rtype: str, f: Fetcher, *, field: str, decide: Callable[[dict], bool],
               extra_lim: list[str] | None = None) -> Answer:
    results = doh(name, rtype, f)
    ok = [r for r in results if "error" not in r]
    ev = _dns_evidence(results)
    lim = list(extra_lim or [])
    base = {"name": name, "record_type": rtype,
            "resolvers": [{k: v for k, v in r.items() if k != "url"} for r in results]}
    if not ok:
        ans = unverified({field: None}, f"Neither resolver answered the {rtype} lookup for {name}.",
                         evidence=ev, limitations=lim)
        ans.extra = base
        return ans
    votes = {decide(r) for r in ok}
    if len(votes) > 1:
        ans = unverified({field: None}, f"The resolvers disagree on the {rtype} lookup for {name}; "
                         "both answers are shown, none is chosen.", evidence=ev, limitations=lim)
        ans.extra = base
        return ans
    value = votes.pop()
    if len(ok) < len(results):
        lim.append("Only one resolver answered; the other is listed in evidence.")
    first = ok[0]
    base.update({"status": RCODES.get(first["status"], str(first["status"])), "records": first["records"]})
    return Answer(fields={field: value}, verified=True, label="yes" if value else "no",
                  confidence=1.0 if len(ok) == len(results) else 0.8,
                  reason=(f"{rtype} lookup for {name}: {base['status']}, {len(first['records'])} record(s); "
                          f"{len(ok)} of {len(results)} resolvers agree."),
                  evidence=ev, limitations=lim, extra=base)


def _record_type(body: dict, names: tuple[str, ...], allowed: tuple[str, ...]) -> str:
    t = P.choice(body, names, allowed)
    if not t:
        raise MissingParam(f"no record type (one of {', '.join(allowed)}) in the request")
    return t


# A DNS name as given, underscore labels included (_dmarc, selector._domainkey, _mta-sts, _smtp._tls).
# Hostname parsing drops those labels, which would look up a different name than the one asked.
DNS_NAME_RE = re.compile(r"(?:[a-z0-9_](?:[a-z0-9_-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", re.I)


def _domain(body: dict, names: tuple[str, ...]) -> str:
    flat = P.flatten(body)
    for k in names:  # an IP for PTR, or a DNS name exactly as given
        v = flat.get(k)
        if isinstance(v, str) and v.strip():
            try:
                return str(ipaddress.ip_address(v.strip()))
            except ValueError:
                pass
            t = v.strip().rstrip(".").lower()
            if DNS_NAME_RE.fullmatch(t):
                return t
    h = P.host(body, names)
    if not h:
        raise MissingParam("no domain name in the request")
    return h


# Types a question can ask for beyond the core ten, and the order ANY is answered in.
EXTRA_TYPES = ("DS", "DNSKEY", "HTTPS", "SVCB")
ANY_ORDER = ("A", "AAAA", "CNAME", "MX", "NS", "TXT")
# "the A record of x": a type written next to the word record(s). A lone "a" in a sentence is an
# article, so the one-letter type counts only in capitals; longer types in any case.
TYPE_IN_TEXT_RE = re.compile(r"\b([A-Za-z]{2,6}|A)[- ]?records?\b")


def _dns_type(body: dict) -> tuple[str, list[str]]:
    """The record type asked, as (type, limitations). No type at all answers A, and says so."""
    allowed = DNS_TYPES + EXTRA_TYPES + tuple(EMAIL_ALIASES) + ("ANY",)
    # A named field may hold any of them. Free text is scanned for the core types only: "any" and
    # "https" are ordinary words in a question ("does x have any MX records", "https://x").
    named = {k: v for k, v in P.flatten(body).items() if k in ("record_type", "type", "rrtype")}
    t = P.choice(named, ("record_type", "type", "rrtype"), allowed) if named else None
    if not t:
        t = P.choice(body, ("record_type", "type", "rrtype"), DNS_TYPES + tuple(EMAIL_ALIASES))
    if not t:
        for text in P.candidates(body, ()):
            for m in TYPE_IN_TEXT_RE.finditer(text):
                if m.group(1).upper() in allowed and (len(m.group(1)) > 1 or m.group(1) == "A"):
                    return m.group(1).upper(), []
        return "A", ["No record type was given, so the A lookup (the name's IPv4 addresses) was answered."]
    return t, []


def handle_dns(body: dict, f: Fetcher) -> Answer:
    name = _domain(body, ("name", "domain", "host", "hostname"))
    rtype, lim = _dns_type(body)
    if rtype in EMAIL_ALIASES:  # SPF, DMARC, ...: words for TXT records, at the name they live at
        real, prefix = EMAIL_ALIASES[rtype]
        if prefix and name.startswith(prefix):
            prefix = ""
        lim.append(f"{rtype} is not a DNS record type: the {real} record at {prefix}{name} was looked up.")
        name, rtype = prefix + name, real
    if rtype == "ANY":
        # Public resolvers answer ANY minimally (RFC 8482), so the common types are asked one by one
        # and the first that has records answers; a name with none of them has no record.
        lim.append("ANY is answered by asking A, AAAA, CNAME, MX, NS and TXT in turn (public resolvers "
                   "do not answer ANY in full); the first type with records is shown.")
        ans = None
        for t in ANY_ORDER:
            ans = dns_answer(name, t, f, field="has_record", decide=lambda r: bool(r["records"]), extra_lim=lim)
            if ans.fields.get("has_record") is not False:
                break
        return ans
    q = ptr_name(name) if rtype == "PTR" else name
    return dns_answer(q, rtype, f, field="has_record", decide=lambda r: bool(r["records"]), extra_lim=lim)


def handle_email(body: dict, f: Fetcher) -> Answer:
    domain = _domain(body, ("domain", "name", "host"))
    aliases = tuple(EMAIL_ALIASES) + ("DKIM",)
    lim = []
    rtype = P.choice(body, ("record_type", "type", "rrtype"), tuple(TYPES) + aliases)
    if not rtype:
        # An email domain asked about with no record type: its mail servers (MX) are the lookup that
        # says whether the domain takes email, so that is the one answered, and the answer says so.
        rtype = "MX"
        lim.append("No record type was given, so the MX lookup (the domain's mail servers) was answered.")
    if rtype == "DKIM":
        if "._domainkey." in "." + domain:
            lim.append(f"DKIM is not a DNS record type: the TXT record at {domain} was looked up.")
        else:
            lim.append("DKIM records live at <selector>._domainkey.<domain> and no selector was given, so the "
                       f"TXT lookup at {domain} itself was answered.")
        rtype = "TXT"
    elif rtype in EMAIL_ALIASES:
        real, prefix = EMAIL_ALIASES[rtype]
        if prefix and domain.startswith(prefix):
            prefix = ""  # the name asked already carries the label
        lim.append(f"{rtype} is not a DNS record type: the {real} record at {prefix}{domain} was looked up.")
        domain, rtype = prefix + domain, real
    return dns_answer(domain, rtype, f, field="lookup_ok", decide=lambda r: r["status"] == 0, extra_lim=lim)


# ---------------------------------------------------------------- TLS

# Ports where a TLS service is expected. Anything else is refused, so the service can't be used to
# probe arbitrary ports on someone's host.
TLS_PORTS = frozenset({443, 8443, 4443, 9443, 465, 993, 995, 636, 853, 990, 5061, 6697, 5223, 8883})


class BlockedTarget(ValueError):
    """The name resolves to an address that is not on the public internet."""


def public_ips(host: str, port: int) -> list[str]:
    """The addresses to connect to, in resolver order, only if EVERY address the name resolves to is public.

    Server-side request forgery guard: a caller must not be able to point the handshake (or the
    CRL download) at loopback, private, link-local (cloud metadata, 169.254.169.254), CGNAT,
    multicast or reserved space. All addresses are checked, not just the first, and the caller
    connects to the returned address itself, so a second DNS answer can't swap in a private one
    between check and connect (DNS rebinding).
    """
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (socket.gaierror, UnicodeError) as e:
        raise OSError(f"cannot resolve {host}: {e}") from e
    addrs = []
    for info in infos:
        a = ipaddress.ip_address(info[4][0].split("%")[0])
        if isinstance(a, ipaddress.IPv6Address) and a.ipv4_mapped:
            a = a.ipv4_mapped
        if not a.is_global or a.is_multicast:
            raise BlockedTarget(f"{host} resolves to {a}, which is not a public internet address")
        if str(a) not in addrs:
            addrs.append(str(a))
    if not addrs:
        raise OSError(f"cannot resolve {host}")
    return addrs


def public_ip(host: str, port: int) -> str:
    return public_ips(host, port)[0]


def tls_probe(host: str, port: int = 443, timeout: float = 6.0, budget: float = 10.0) -> dict:
    """{'ok': True, cert...} | {'ok': False, 'verify': code, 'message': ...} | {'unreachable': msg}
    | {'blocked': msg} when the host is not a public address (never connected to).

    Every resolved address is tried in order (at most three) until one accepts the connection, all
    inside one overall budget, so a dead first address does not make a live site look unreachable
    and a dead host cannot hold the request near the platform's time limit."""
    ctx = trust_context()
    try:
        ips = public_ips(host, port)[:3]
    except BlockedTarget as e:
        return {"blocked": str(e)}
    except OSError as e:
        return {"unreachable": f"{type(e).__name__}: {e}"}
    start, errors = time.monotonic(), []
    for ip in ips:
        left = budget - (time.monotonic() - start)
        if left < 0.5:
            break
        try:
            s = socket.create_connection((ip, port), timeout=min(timeout, left))
        except OSError as e:  # this address does not answer: try the next one
            errors.append(f"{ip}: {type(e).__name__}: {e}")
            continue
        try:
            with s, ctx.wrap_socket(s, server_hostname=host) as t:
                c = t.getpeercert()
                return {"ok": True, "not_after": c.get("notAfter"), "not_before": c.get("notBefore"),
                        "issuer": dict(x[0] for x in c.get("issuer", ())).get("organizationName"),
                        "subject": dict(x[0] for x in c.get("subject", ())).get("commonName"),
                        "tls_version": t.version(), "serial": c.get("serialNumber"), "address": ip,
                        "crl": [u for u in c.get("crlDistributionPoints") or () if u.startswith("http")]}
        except ssl.SSLCertVerificationError as e:
            return {"ok": False, "verify": e.verify_code, "message": e.verify_message or str(e)}
        except ssl.SSLError as e:
            return {"ok": False, "verify": None, "message": f"TLS handshake failed: {e.reason or e}"}
        except OSError as e:
            errors.append(f"{ip}: {type(e).__name__}: {e}")
    return {"unreachable": "; ".join(errors) or f"{host}: no address answered within {budget:.0f} s"}


def _der(b: bytes, i: int) -> tuple[int, int, int]:
    """(tag, start of value, end of value) of the DER element at i."""
    tag, n = b[i], b[i + 1]
    i += 2
    if n & 0x80:
        k = n & 0x7F
        n, i = int.from_bytes(b[i:i + k], "big"), i + k
    return tag, i, i + n


def _children(b: bytes, start: int, end: int):
    while start < end:
        tag, vs, ve = _der(b, start)
        yield tag, vs, ve
        start = ve


def crl_revocation(crl: bytes, serial_hex: str) -> str | None:
    """The revocation time if serial_hex is listed in this DER CRL, else None.

    CertificateList ::= SEQ { tbsCertList SEQ { version?, sigAlg, issuer, thisUpdate, nextUpdate?,
    revokedCertificates SEQ OF SEQ { serial INTEGER, revocationDate Time, ext? }?, [0] ext? }, ... }
    """
    want = int(serial_hex, 16)
    _, s0, e0 = _der(crl, 0)
    _, s1, e1 = _der(crl, s0)
    fields = list(_children(crl, s1, e1))
    # revokedCertificates is the first SEQUENCE after issuer (the 2nd SEQUENCE, or 3rd with no version)
    seqs = [f for f in fields if f[0] == 0x30]
    if len(seqs) < 3:
        return None  # no revoked certificates at all
    _, rs, re_ = seqs[2]
    for _, es, ee in _children(crl, rs, re_):
        items = list(_children(crl, es, ee))
        if items and items[0][0] == 0x02 and int.from_bytes(crl[items[0][1]:items[0][2]], "big", signed=False) == want:
            t = crl[items[1][1]:items[1][2]].decode("ascii", "replace") if len(items) > 1 else ""
            m = re.fullmatch(r"(\d{2}|\d{4})(\d\d)(\d\d)(\d\d)(\d\d)(\d\d)Z", t)
            if not m:
                return t or "an unstated time"
            y = m.group(1) if len(m.group(1)) == 4 else ("20" if int(m.group(1)) < 50 else "19") + m.group(1)
            return f"{y}-{m.group(2)}-{m.group(3)} {m.group(4)}:{m.group(5)}:{m.group(6)} UTC"
    return None


# A CRL may not hold up a TLS answer for long: a slow CA server means "not checked", not a timeout.
# Redirects are not followed: the CRL host is checked to be public before the call, and a redirect
# could point anywhere (an internal address, cloud metadata) that was never checked.
CRL_FETCHER: Fetcher | None = HttpFetcher(timeout=4.0, deadline=6.0, retries=1, max_bytes=8_000_000,
                                          follow_redirects=False)


def revocation_check(r: dict, f: Fetcher) -> tuple[str | None, str | None, str]:
    """('revoked'|'good'|None, revocation time, detail). None when the CRL could not be read."""
    if not r.get("serial") or not r.get("crl"):
        return None, None, "the certificate names no CRL"
    url, f = r["crl"][0], CRL_FETCHER or f
    u = urllib.parse.urlsplit(url)
    try:
        if u.scheme not in ("http", "https") or not u.hostname or u.port not in (None, 80, 443):
            return None, None, f"CRL URL {url} is not a plain web address, so it was not fetched"
        public_ip(u.hostname, u.port or (443 if u.scheme == "https" else 80))
    except BlockedTarget:
        return None, None, f"CRL URL {url} points at a non-public address, so it was not fetched"
    except (OSError, ValueError):
        return None, None, f"CRL host of {url} could not be resolved"
    try:
        resp = f.get(url, ttl=3600)
        if resp.status != 200:
            return None, None, f"CRL {url} answered HTTP {resp.status}"
        when = crl_revocation(resp.body, r["serial"])
    except (SourceError, IndexError, ValueError) as e:
        return None, None, f"CRL {url} could not be read ({type(e).__name__})"
    if when is None:
        return "good", None, f"serial {r['serial']} is not in the CA's CRL {url}"
    return "revoked", when, f"serial {r['serial']} is listed in the CA's CRL {url}, revoked at {when}"


class _Canary:
    """Can this network and trust store judge certificates? Re-checked every 10 minutes per instance.

    Two-sided: the expired canary must fail AND the control must pass. Otherwise either TLS is
    intercepted (everything passes) or the trust store is missing (everything fails), and any
    answer would be wrong.
    """

    def __init__(self, probe: Callable[..., dict], ttl: float = 600):
        self.probe, self.ttl = probe, ttl
        self._at, self._state, self._lock = 0.0, None, threading.Lock()

    def problem(self) -> str | None:
        """None when TLS can be judged, else a sentence saying why not."""
        with self._lock:
            if self._state is None or time.monotonic() - self._at > self.ttl:
                bad, good = self.probe(CANARY), self.probe(CONTROL)
                if any(k in r for r in (bad, good) for k in ("unreachable", "blocked")):
                    self._state = ""  # cannot tell; do not block (per-host results still stand)
                elif bad.get("ok"):
                    self._state = (f"This network intercepts TLS: {CANARY}, whose certificate expired, verified. "
                                   "No certificate can be judged here.")
                elif not good.get("ok"):
                    self._state = (f"The trust store cannot verify {CONTROL} ({good.get('message')}). "
                                   "No certificate can be judged here.")
                else:
                    self._state = ""
                self._at = time.monotonic()
            return self._state or None


PROBE: Callable[..., dict] = tls_probe
CANARY_CHECK = _Canary(lambda h: PROBE(h))
RETRY_DELAYS: tuple[float, ...] = (0.5, 1.5)  # pauses before the 2nd and 3rd attempt
TLS_DEADLINE = 12.0  # seconds for every attempt together; the platform cuts the request at 30 s


def probe_with_retry(host: str, port: int = 443, deadline: float = TLS_DEADLINE) -> tuple[dict, int]:
    """Probe again when the host could not be reached quickly (a reset or a refusal): some hosts
    drop connections now and then. A handshake that completes, good or bad, is final at once. A
    probe that timed out is not repeated when a second one could not finish inside the deadline,
    so a dead host answers in about 10 s instead of three full timeouts."""
    start = time.monotonic()
    r, tries = PROBE(host, port), 1
    for d in RETRY_DELAYS:
        took = time.monotonic() - start
        if "unreachable" not in r or took + d + 6.0 > deadline:
            break
        time.sleep(d)
        r, tries = PROBE(host, port), tries + 1
    return r, tries


def handle_tls(body: dict, f: Fetcher) -> Answer:
    flat = P.flatten(body)
    raw = next((flat[k] for k in ("host", "hostname", "domain", "url") if isinstance(flat.get(k), str)), "")
    host = P.host(body, ("host", "hostname", "domain", "url"))
    if not host:
        raise MissingParam("no hostname in the request")
    m = re.search(r":(\d{1,5})(?:[/?#]|$)", re.sub(r"^[a-z]+://", "", raw.strip(), flags=re.I))
    port = int(m.group(1)) if m and 0 < int(m.group(1)) < 65536 else 443
    if port not in TLS_PORTS:
        raise MissingParam(f"port {port} is not a TLS service port this check covers ({', '.join(map(str, sorted(TLS_PORTS)))})")
    try:
        lit = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        lit = None
    if lit is not None and (not lit.is_global or lit.is_multicast):
        raise MissingParam(f"{host} is not a public internet address; only public hosts are checked")
    target = f"{host}:{port}"
    ev_url = f"https://{host}:{port}/" if port != 443 else f"https://{host}/"
    problem = CANARY_CHECK.problem()
    if problem:
        return unverified({"certificate_valid": None}, problem + " Nothing was guessed.",
                          evidence=[Evidence("canary handshakes", f"https://{CANARY}/",
                                             f"{CANARY} must fail and {CONTROL} must pass")])
    r, tries = probe_with_retry(host, port)
    if "blocked" in r:
        raise MissingParam(r["blocked"] + "; only public hosts are checked")
    if "unreachable" in r:
        times = f" ({tries} attempts)" if tries > 1 else ""
        return unverified({"certificate_valid": None}, f"Could not reach {target}{times}: {r['unreachable']}. "
                          "That says nothing about its certificate.", evidence=[Evidence("TLS handshake", ev_url, r["unreachable"])])
    if r["ok"]:
        detail = f"valid; issuer {r['issuer']}; expires {r['not_after']}; {r['tls_version']}"
        rev, when, rev_detail = revocation_check(r, f)
        extra = {"host": host, "port": port, "issuer": r["issuer"], "not_after": r["not_after"],
                 "not_before": r["not_before"], "tls_version": r["tls_version"],
                 "revocation": rev or "not checked"}
        crl_ev = Evidence("CA revocation list (CRL)", r["crl"][0] if r.get("crl") else ev_url, rev_detail)
        if rev == "revoked":
            ans = Answer(fields={"certificate_valid": False}, verified=True, label="invalid",
                         reason=f"The certificate of {target} was revoked by its CA (issuer {r['issuer']}) at {when}.",
                         evidence=[Evidence("TLS handshake", ev_url, detail), crl_ev])
            ans.extra = extra
            return ans
        ans = Answer(fields={"certificate_valid": True}, verified=True, label="valid",
                     reason=f"The certificate of {target} is valid and trusted (issuer {r['issuer']}, expires {r['not_after']}"
                            + (", not revoked)." if rev == "good" else ")."),
                     evidence=[Evidence("TLS handshake", ev_url, detail), crl_ev])
        if rev is None:
            ans.limitations.append(f"Revocation not checked: {rev_detail}.")
        ans.extra = extra
        return ans
    ans = Answer(fields={"certificate_valid": False}, verified=True, label="invalid",
                 reason=f"The certificate of {target} failed verification: {r['message']}.",
                 evidence=[Evidence("TLS handshake", ev_url, f"verification failed: {r['message']}")])
    ans.extra = {"host": host, "port": port, "verify_code": r.get("verify"), "verify_message": r["message"]}
    return ans


SERVICE = Service(
    slug="dns-tls-facts",
    name="DNS and TLS Facts (two resolvers, live handshake) by AdversarialEval",
    version="1.0.0",
    description=("Live DNS and TLS facts with their evidence. DNS lookups are asked of two independent "
                 "DNS-over-HTTPS resolvers (Cloudflare and Google) and verified only when they agree; "
                 "both raw answers are returned. Email record words (SPF, DMARC, MTA-STS, TLSRPT, BIMI) "
                 "are looked up at the record they live in, and the answer says so. TLS is a real "
                 "handshake with the system trust store and hostname checking; a failed verification "
                 "is a definite false with its reason, an unreachable host is no answer, and a canary "
                 "makes the service abstain on any network that intercepts TLS."),
    endpoints=[
        Endpoint(path="/dns", intent="DNS_RECORD_LOOKUP_GENERAL",
                 description=("Whether the DNS lookup of one record type for one name returned at least one "
                              "record, checked by two resolvers, with the records, status code and both raw "
                              "answers. PTR accepts an IP address."),
                 params=[Param("name", "string", "Domain name (an IP address for PTR)"),
                         Param("record_type", "string", "DNS record type: A, AAAA, CNAME, MX, NS, TXT, SOA, CAA, SRV or PTR")],
                 handler=handle_dns, output={"has_record": "has_record"}, empty={"has_record": None}),
        Endpoint(path="/email", intent="EMAIL_SECURITY_GENERAL",
                 description=("Whether the DNS lookup of one record type for an email domain succeeded "
                              "(status NOERROR), checked by two resolvers, with the records found (MX, SPF "
                              "TXT, DMARC at _dmarc and the rest)."),
                 params=[Param("domain", "string", "Email domain, e.g. example.com"),
                         Param("record_type", "string", "DNS record type, e.g. MX or TXT (SPF and DMARC also accepted)")],
                 handler=handle_email, output={"lookup_ok": "lookup_ok"}, empty={"lookup_ok": None}),
        Endpoint(path="/tls", intent="SSL_VERIFICATION_CERT",
                 description=("Whether the TLS certificate of a host is currently valid and trusted, from a live "
                              "handshake with hostname checking; returns issuer, expiry and, on failure, the "
                              "verification reason (expired, self-signed, wrong host)."),
                 params=[Param("host", "string", "Hostname, optionally with :port")],
                 handler=handle_tls, output={"certificate_valid": "certificate_valid"},
                 empty={"certificate_valid": None}),
    ],
    sources=[
        Source("Cloudflare DNS over HTTPS", "https://developers.cloudflare.com/1.1.1.1/encryption/dns-over-https/",
               "public resolver, free use"),
        Source("Google Public DNS over HTTPS", "https://developers.google.com/speed/public-dns/docs/doh",
               "public resolver, free use"),
        Source("TLS handshake", "https://datatracker.ietf.org/doc/html/rfc8446", "live check, no third-party data"),
    ],
    limitations=["DNS answers are cached for 60 s.",
                 "TLS checks use the host's system trust store and port 443 unless a port is given."],
)
