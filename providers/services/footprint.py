"""Infrastructure Footprint: which outside providers a domain visibly depends on, from public DNS.

Endpoints:
  /footprint  one domain   -> its providers by layer, each tied to the exact DNS record that shows it
  /shared     2-6 domains  -> the providers two or more of them have in common, by layer

Layers and the records that show them:
  dns-hosting      NS records of the domain
  email-inbound    MX records
  email-sending    include: terms of the SPF record (and one level of the domain's own includes)
  dmarc-reporting  rua/ruf addresses of the DMARC record
  web-edge         the CNAME chain of www.<domain>
  network          the origin AS of the web addresses (Team Cymru IP-to-ASN, a public DNS service)
  saas-verified    domain-verification TXT tokens (e.g. atlassian-domain-verification=)

Every DNS question is asked of two independent DNS-over-HTTPS resolvers (Cloudflare, Google). A
provider is named only when a record matches a known provider suffix or token; anything else is
listed as unattributed, never guessed. The answer says what the records show and nothing more:

  - A shared provider is a shared dependency, not evidence of a shared incident or attack.
  - A verification token shows the domain was once proved to that SaaS, not that it is in use now.
  - Only DNS-visible dependencies appear. Embedded scripts, APIs, payroll, logistics or private
    links (the usual path of a software supply-chain incident) are not visible in DNS.

Only public resolvers are contacted; the service never connects to the domain itself.
"""
from __future__ import annotations

import ipaddress
import re
from concurrent.futures import ThreadPoolExecutor

from ..kit import params as P
from ..kit.answer import Answer, Evidence, unverified
from ..kit.http import Fetcher
from ..kit.service import Endpoint, MissingParam, Param, Service, Source
from .dnstls import doh

CYMRU_ORIGIN = "{rev}.origin.asn.cymru.com"
CYMRU_AS = "AS{asn}.asn.cymru.com"
MAX_SHARED = 6
MAX_IPS = 4
MAX_OWN_INCLUDES = 4

# (suffix, provider) per layer. A hostname matches when it equals the suffix or ends with "." + it.
NS_PROVIDERS = (
    ("awsdns", "AWS Route 53"), ("akam.net", "Akamai Edge DNS"), ("akamaiedge.net", "Akamai Edge DNS"),
    ("azure-dns.com", "Azure DNS"), ("azure-dns.net", "Azure DNS"), ("azure-dns.org", "Azure DNS"),
    ("azure-dns.info", "Azure DNS"), ("ns.cloudflare.com", "Cloudflare DNS"), ("ultradns.net", "Vercara UltraDNS"),
    ("ultradns.com", "Vercara UltraDNS"), ("ultradns.org", "Vercara UltraDNS"), ("ultradns.biz", "Vercara UltraDNS"),
    ("nsone.net", "IBM NS1 Connect"), ("googledomains.com", "Google Cloud DNS"), ("dynect.net", "Oracle Dyn"),
    ("domaincontrol.com", "GoDaddy DNS"), ("dnsmadeeasy.com", "DNS Made Easy"), ("registrar-servers.com", "Namecheap DNS"),
    ("worldnic.com", "Network Solutions"), ("vercel-dns.com", "Vercel DNS"),
    ("digitalocean.com", "DigitalOcean DNS"), ("linode.com", "Akamai Linode DNS"), ("ovh.net", "OVHcloud DNS"),
    ("cscdns.net", "CSC Global DNS"), ("markmonitor.com", "MarkMonitor DNS"), ("netlify.com", "Netlify DNS"),
    ("hichina.com", "Alibaba Cloud DNS"), ("dnspod.net", "Tencent DNSPod"), ("easydns.com", "easyDNS"),
    ("anycast.me", "OVHcloud DNS"), ("hetzner.com", "Hetzner DNS"), ("squarespacedns.com", "Squarespace DNS"),
    ("wixdns.net", "Wix DNS"), ("shopify.com", "Shopify DNS"), ("cloudns.net", "ClouDNS"),
)
MX_PROVIDERS = (
    ("mail.protection.outlook.com", "Microsoft 365 (Exchange Online)"), ("outlook.com", "Microsoft 365 (Exchange Online)"),
    ("google.com", "Google Workspace"), ("googlemail.com", "Google Workspace"), ("pphosted.com", "Proofpoint"),
    ("ppe-hosted.com", "Proofpoint Essentials"), ("mimecast.com", "Mimecast"), ("mimecast.co.za", "Mimecast"),
    ("messagelabs.com", "Broadcom Email Security.cloud"), ("iphmx.com", "Cisco Secure Email"),
    ("barracudanetworks.com", "Barracuda Email Protection"), ("tmes.trendmicro.com", "Trend Micro Email Security"),
    ("tmes.trendmicro.eu", "Trend Micro Email Security"), ("fireeyecloud.com", "Trellix Email Security"),
    ("hydra.sophos.com", "Sophos Email"), ("mailcontrol.com", "Forcepoint Email Security"),
    ("hornetsecurity.com", "Hornetsecurity"), ("zoho.com", "Zoho Mail"), ("zoho.com.au", "Zoho Mail"),
    ("secureserver.net", "GoDaddy Email"), ("mailgun.org", "Mailgun"), ("amazonaws.com", "Amazon SES (inbound)"),
    ("icloud.com", "Apple iCloud Mail"), ("yandex.net", "Yandex Mail"), ("mx.cloudflare.net", "Cloudflare Email Routing"),
    ("emailsrvr.com", "Rackspace Email"), ("arsmtp.com", "Cisco Secure Email"), ("everycloudtech.com", "Cisco Secure Email"),
)
SPF_PROVIDERS = (
    ("spf.protection.outlook.com", "Microsoft 365 (Exchange Online)"), ("_spf.google.com", "Google Workspace"),
    ("amazonses.com", "Amazon SES"), ("_spf.salesforce.com", "Salesforce"), ("exacttarget.com", "Salesforce Marketing Cloud"),
    ("sendgrid.net", "Twilio SendGrid"), ("mailgun.org", "Mailgun"), ("servers.mcsv.net", "Mailchimp"),
    ("mandrillapp.com", "Mailchimp Transactional (Mandrill)"), ("spf.exclaimer.net", "Exclaimer"),
    ("mktomail.com", "Adobe Marketo Engage"), ("mail.zendesk.com", "Zendesk"), ("_spf.atlassian.net", "Atlassian"),
    ("messagelabs.com", "Broadcom Email Security.cloud"), ("pphosted.com", "Proofpoint"), ("mimecast.com", "Mimecast"),
    ("freshdesk.com", "Freshdesk"), ("helpscoutemail.com", "Help Scout"), ("service-now.com", "ServiceNow"),
    ("sparkpostmail.com", "SparkPost"), ("hubspotemail.net", "HubSpot"), ("mailjet.com", "Mailjet"),
    ("mtasv.net", "Postmark"), ("rsys2.net", "Oracle Responsys"), ("rsys3.net", "Oracle Responsys"),
    ("rsys5.net", "Oracle Responsys"), ("smtp2go.com", "SMTP2GO"), ("qualtrics.com", "Qualtrics"),
    ("emarsys.net", "SAP Emarsys"), ("zoho.com", "Zoho"), ("klaviyo.com", "Klaviyo"), ("sendinblue.com", "Brevo"),
    ("brevo.com", "Brevo"), ("iphmx.com", "Cisco Secure Email"), ("ppe-hosted.com", "Proofpoint Essentials"),
    ("secureserver.net", "GoDaddy Email"), ("mailchimpapp.net", "Mailchimp"), ("mail.workday.com", "Workday"),
    ("_spf.successfactors.com", "SAP SuccessFactors"), ("smartsheet.com", "Smartsheet"), ("docusign.net", "DocuSign"),
    ("spf.mandrillapp.com", "Mailchimp Transactional (Mandrill)"), ("customer.io", "Customer.io"),
    ("medallia.com", "Medallia"), ("sapsf.com", "SAP SuccessFactors"), ("braze.com", "Braze"), ("sailthru.com", "Sailthru"), ("cmail1.com", "Campaign Monitor"),
    ("cmail2.com", "Campaign Monitor"), ("_spf.createsend.com", "Campaign Monitor"), ("createsend.com", "Campaign Monitor"),
)
DMARC_PROVIDERS = (
    ("emaildefense.proofpoint.com", "Proofpoint"), ("easydmarc.com", "EasyDMARC"), ("easydmarc.us", "EasyDMARC"),
    ("easydmarc.eu", "EasyDMARC"), ("uriports.com", "URIports"), ("dmarcian.com", "dmarcian"), ("dmarcian.eu", "dmarcian"),
    ("agari.com", "Agari (Fortra)"), ("vali.email", "Valimail"), ("valimail.com", "Valimail"),
    ("ondmarc.com", "Red Sift OnDMARC"), ("mimecast.com", "Mimecast"), ("mimecast.org", "Mimecast"),
    ("powerdmarc.com", "PowerDMARC"), ("dmarc.postmarkapp.com", "Postmark"), ("dmarcanalyzer.com", "Mimecast DMARC Analyzer"),
    ("returnpath.net", "Validity"), ("250ok.net", "Validity"), ("cloudflare.net", "Cloudflare DMARC Management"),
    ("dmarc-reports.cloudflare.net", "Cloudflare DMARC Management"), ("sendmarc.com", "Sendmarc"),
    ("fraudmarc.com", "Fraudmarc"), ("glockapps.com", "GlockApps"), ("mxtoolbox.com", "MxToolbox"),
    ("rua.agari.com", "Agari (Fortra)"), ("dmarc.everycloudtech.com", "Cisco"), ("dmarc.cyber.gov.au", "ACSC"),
)
EDGE_PROVIDERS = (
    ("edgekey.net", "Akamai"), ("akamaiedge.net", "Akamai"), ("edgesuite.net", "Akamai"), ("akamaized.net", "Akamai"),
    ("akamai.net", "Akamai"), ("cloudfront.net", "AWS CloudFront"), ("elb.amazonaws.com", "AWS Elastic Load Balancing"),
    ("awsglobalaccelerator.com", "AWS Global Accelerator"), ("amazonaws.com", "Amazon Web Services"),
    ("cdn.cloudflare.net", "Cloudflare"), ("fastly.net", "Fastly"), ("fastlylb.net", "Fastly"),
    ("azurefd.net", "Azure Front Door"), ("azureedge.net", "Azure CDN"), ("trafficmanager.net", "Azure Traffic Manager"),
    ("cloudapp.azure.com", "Microsoft Azure"), ("azurewebsites.net", "Azure App Service"), ("cloudapp.net", "Microsoft Azure"),
    ("incapdns.net", "Imperva"), ("impervadns.net", "Imperva"), ("edgecastcdn.net", "Edgio"), ("llnwd.net", "Edgio"),
    ("vercel-dns.com", "Vercel"), ("vercel.app", "Vercel"), ("netlify.app", "Netlify"), ("netlify.com", "Netlify"),
    ("herokudns.com", "Heroku"), ("herokuapp.com", "Heroku"), ("myshopify.com", "Shopify"), ("shopify.com", "Shopify"),
    ("squarespace.com", "Squarespace"), ("wpengine.com", "WP Engine"), ("github.io", "GitHub Pages"),
    ("ghs.googlehosted.com", "Google"), ("googlehosted.com", "Google"), ("googleusercontent.com", "Google Cloud"),
    ("appspot.com", "Google App Engine"), ("force.com", "Salesforce"), ("salesforce-sites.com", "Salesforce"),
    ("zendesk.com", "Zendesk"), ("hubspot.net", "HubSpot"), ("hs-sites.com", "HubSpot"), ("wixdns.net", "Wix"),
    ("b-cdn.net", "Bunny CDN"), ("cdn77.org", "CDN77"), ("sucuri.net", "Sucuri"), ("stackpathdns.com", "StackPath"),
    ("kxcdn.com", "KeyCDN"), ("alicdn.com", "Alibaba Cloud CDN"), ("acquia-sites.com", "Acquia"),
    ("pantheonsite.io", "Pantheon"), ("webflow.io", "Webflow"), ("sitecorecloud.io", "Sitecore"),
)
# Domain-verification TXT tokens: prefix (lowercase) -> SaaS.
VERIFY_TOKENS = (
    ("google-site-verification=", "Google (Search Console / Workspace)"), ("ms=", "Microsoft 365"),
    ("atlassian-domain-verification=", "Atlassian"), ("docusign=", "DocuSign"), ("apple-domain-verification=", "Apple"),
    ("facebook-domain-verification=", "Meta"), ("adobe-idp-site-verification=", "Adobe"),
    ("adobe-sign-verification=", "Adobe Acrobat Sign"), ("zoom_verify_", "Zoom"), ("zoom-domain-verification", "Zoom"),
    ("slack-domain-verification=", "Slack"), ("hubspot-", "HubSpot"), ("onetrust-domain-verification=", "OneTrust"),
    ("netlify-challenge=", "Netlify"), ("miro-verification=", "Miro"), ("mongodb-site-verification=", "MongoDB Atlas"),
    ("canva-site-verification=", "Canva"), ("anthropic-domain-verification", "Anthropic"),
    ("openai-domain-verification=", "OpenAI"), ("stripe-verification=", "Stripe"),
    ("cisco-ci-domain-verification=", "Cisco"), ("webexdomainverification", "Cisco Webex"),
    ("dropbox-domain-verification=", "Dropbox"), ("box-domain-verification=", "Box"),
    ("postman-domain-verification=", "Postman"), ("confluent-verification=", "Confluent"),
    ("jamf-site-verification=", "Jamf"), ("workplace-domain-verification=", "Meta Workplace"),
    ("safetyculture-domain-verification=", "SafetyCulture"), ("ecostruxure-it-verification=", "Schneider Electric EcoStruxure IT"),
    ("okta-verification=", "Okta"), ("zscaler-verification", "Zscaler"), ("knowbe4-site-verification=", "KnowBe4"),
    ("globalsign-domain-verification=", "GlobalSign"), ("globalsign-smime-dv=", "GlobalSign"),
    ("yahoo-verification-key=", "Yahoo"), ("smartsheet-site-validation=", "Smartsheet"),
    ("citrix-verification-code=", "Citrix"), ("have-i-been-pwned-verification=", "Have I Been Pwned"),
    ("segment-site-verification=", "Twilio Segment"), ("wrike-verification=", "Wrike"),
    ("airtable-verification=", "Airtable"), ("asana-verification", "Asana"), ("figma-domain-verification", "Figma"),
    ("notion-domain-verification", "Notion"), ("linear-domain-verification", "Linear"),
    ("github-verification", "GitHub"), ("gitlab-verification", "GitLab"), ("teamviewer-sso-verification=", "TeamViewer"),
    ("lastpass-verification-code=", "LastPass"), ("1password-site-verification", "1Password"),
    ("duo_sso_verification=", "Cisco Duo"), ("pardot", "Salesforce Pardot"), ("salesforce-domain-verification", "Salesforce"),
    ("sophos-domain-verification=", "Sophos"), ("mailru-verification", "Mail.ru"), ("uber-domain-verification", "Uber"),
    ("extensis-domain-verification=", "Extensis"), ("amazonses:", "Amazon SES"), ("brevo-code:", "Brevo"),
    ("klaviyo-site-verification", "Klaviyo"), ("loom-site-verification", "Loom"), ("cursor-domain-verification", "Cursor"),
    ("intercom-domain-verification", "Intercom"), ("zapier-domain-verification", "Zapier"),
    ("shopify-verification-code", "Shopify"), ("tiktok-developers-site-verification", "TikTok"),
    ("pinterest-site-verification", "Pinterest"), ("bugcrowd-verification", "Bugcrowd"), ("hackerone", "HackerOne"),
)
LAYERS = ("dns-hosting", "email-inbound", "email-sending", "dmarc-reporting", "web-edge", "network", "saas-verified")
LAYER_WORDS = {"dns-hosting": "DNS hosting", "email-inbound": "inbound email", "email-sending": "email sending",
               "dmarc-reporting": "DMARC reporting", "web-edge": "web edge/CDN", "network": "hosting network",
               "saas-verified": "SaaS (domain verification)"}
LIMITS = [
    "Only dependencies visible in public DNS are shown; embedded scripts, APIs, private links and "
    "suppliers without a DNS footprint are not.",
    "A shared provider is a shared dependency, not evidence of a shared incident or attack.",
    "A domain-verification token shows the domain was proved to that service at some time, not current use.",
]


def match(host: str, table: tuple[tuple[str, str], ...]) -> str | None:
    h = host.lower().rstrip(".")
    for suffix, name in table:
        if h == suffix or h.endswith("." + suffix) or (suffix == "awsdns" and ".awsdns-" in "." + h):
            return name
    return None


def parse_domain(body: dict) -> str:
    flat = P.flatten(body)
    for k in ("domain", "name", "host", "url", "email", "website"):
        v = flat.get(k)
        if isinstance(v, str) and "@" in v and " " not in v.strip():
            flat = dict(flat, **{k: v.strip().rsplit("@", 1)[1]})
            body = {**body, k: flat[k]}
    h = P.host(body, ("domain", "name", "host", "url", "email", "website"))
    if not h:
        raise MissingParam("no domain name in the request (e.g. {\"domain\": \"woolworths.com.au\"})")
    try:
        ipaddress.ip_address(h)
        raise MissingParam("an IP address was given; this check needs a domain name")
    except ValueError:
        pass
    return h[4:] if h.startswith("www.") else h


class Lookup:
    """Two-resolver DNS for one footprint: records found, and where the resolvers disagreed or failed."""

    def __init__(self, f: Fetcher):
        self.f, self.urls, self.disagree, self.failed = f, {}, [], []

    def __call__(self, name: str, rtype: str) -> list[str]:
        res = doh(name, rtype, self.f)
        ok = [r for r in res if "error" not in r]
        self.urls[(name, rtype)] = res[0]["url"]
        if not ok:
            self.failed.append(f"{rtype} {name}")
            return []
        sets = [frozenset(_norm(rtype, str(x)) for x in r["records"]) for r in ok]
        # Address records rotate on CDNs, so only a difference in NS, MX, TXT or CNAME is reported.
        if len(set(sets)) > 1 and rtype != "A" and ".asn.cymru.com" not in name:
            self.disagree.append(f"{rtype} {name}")
        recs = []
        for s in sets:  # union, in a stable order
            recs += [x for x in sorted(s) if x not in recs]
        return recs


def _norm(rtype: str, x: str) -> str:
    if rtype in ("NS", "MX", "CNAME"):
        return x.rstrip(".").lower()
    return _txt(x) if rtype == "TXT" else x


def _txt(s: str) -> str:
    """DoH TXT data arrives quoted and sometimes split into several quoted strings."""
    parts = re.findall(r'"((?:[^"\\]|\\.)*)"', s)
    return "".join(parts) if parts else s


def footprint(domain: str, f: Fetcher) -> dict:
    """{'domain', 'providers': [{provider, layer, record}], 'unattributed': [...], 'asns': [...],
    'lookup': Lookup}. Every provider entry names the record that shows it."""
    look = Lookup(f)
    jobs = {"NS": (domain, "NS"), "MX": (domain, "MX"), "TXT": (domain, "TXT"),
            "DMARC": ("_dmarc." + domain, "TXT"), "WWW_CNAME": ("www." + domain, "CNAME"),
            "WWW_A": ("www." + domain, "A"), "A": (domain, "A")}
    with ThreadPoolExecutor(max_workers=7) as ex:
        got = dict(zip(jobs, ex.map(lambda j: look(*j), jobs.values())))
    prov: list[dict] = []
    unattr: list[dict] = []

    def add(layer: str, name: str | None, record: str, source: str) -> None:
        if name:
            if not any(p["provider"] == name and p["layer"] == layer for p in prov):
                prov.append({"provider": name, "layer": layer, "record": record, "source": source})
        elif record:
            unattr.append({"layer": layer, "record": record})

    for ns in got["NS"]:
        add("dns-hosting", match(ns, NS_PROVIDERS), f"NS {ns}", f"NS {domain}")
    for mx in got["MX"]:
        host = mx.split()[-1]
        own = host == domain or host.endswith("." + domain)
        if not own:
            add("email-inbound", match(host, MX_PROVIDERS), f"MX {mx}", f"MX {domain}")
        else:
            unattr.append({"layer": "email-inbound", "record": f"MX {mx} (the domain's own mail servers)"})
    txts = [_txt(t) for t in got["TXT"]]
    spf = next((t for t in txts if t.lower().startswith("v=spf1")), "")
    includes = re.findall(r"(?:include|redirect)[:=]([^\s]+)", spf, re.I)
    own_inc = [i for i in includes if i.lower().rstrip(".").endswith("." + domain)][:MAX_OWN_INCLUDES]
    if own_inc:
        with ThreadPoolExecutor(max_workers=len(own_inc)) as ex:
            for inc, recs in zip(own_inc, ex.map(lambda n: look(n, "TXT"), own_inc)):
                sub = next((_txt(t) for t in recs if _txt(t).lower().startswith("v=spf1")), "")
                includes += [i for i in re.findall(r"(?:include|redirect)[:=]([^\s]+)", sub, re.I) if i not in includes]
    for inc in includes:
        if inc in own_inc:
            continue
        add("email-sending", match(inc, SPF_PROVIDERS), f"SPF include:{inc}", f"TXT {domain}")
    dmarc = next((_txt(t) for t in got["DMARC"] if _txt(t).lower().startswith("v=dmarc1")), "")
    for addr in re.findall(r"mailto:[^@,;\s]+@([^,;\s!]+)", dmarc, re.I):
        a = addr.lower().rstrip(".")
        if a == domain or a.endswith("." + domain):
            continue
        add("dmarc-reporting", match(a, DMARC_PROVIDERS), f"DMARC report address @{a}", f"TXT _dmarc.{domain}")
    chain = list(dict.fromkeys(got["WWW_CNAME"] + [x for x in got["WWW_A"] if not _is_ip(x)]))
    for c in chain:
        add("web-edge", match(c, EDGE_PROVIDERS), f"www CNAME {c}", f"CNAME www.{domain}")
    for t in txts:
        tl = t.lower()
        name = next((n for p, n in VERIFY_TOKENS if tl.startswith(p)), None)
        if name:
            add("saas-verified", name, f"TXT {t[:60]}", f"TXT {domain}")
    ips = list(dict.fromkeys([x for x in got["WWW_A"] + got["A"] if _is_ip(x)]))[:MAX_IPS]
    asns = asn_lookup(ips, look) if ips else []
    for a in asns:
        add("network", f"AS{a['asn']} {a['name']}" if a.get("name") else f"AS{a['asn']}",
            f"{a['ip']} in {a['prefix']} (AS{a['asn']})", "Team Cymru IP-to-ASN")
    return {"domain": domain, "providers": prov, "unattributed": unattr, "asns": asns,
            "spf": spf, "dmarc": dmarc, "lookup": look}


def _is_ip(x: str) -> bool:
    try:
        ipaddress.ip_address(x)
        return True
    except ValueError:
        return False


def asn_lookup(ips: list[str], look: Lookup) -> list[dict]:
    """Origin AS of each address from Team Cymru's public IP-to-ASN DNS zone."""
    def origin(ip: str) -> dict | None:
        rev = ".".join(reversed(ip.split("."))) if ":" not in ip else ipaddress.ip_address(ip).reverse_pointer.replace(".ip6.arpa", "")
        zone = "origin.asn.cymru.com" if ":" not in ip else "origin6.asn.cymru.com"
        recs = look(f"{rev}.{zone}", "TXT")
        if not recs:
            return None
        parts = [p.strip() for p in _txt(recs[0]).split("|")]
        if len(parts) < 3 or not parts[0].split()[0].isdigit():
            return None
        return {"ip": ip, "asn": parts[0].split()[0], "prefix": parts[1], "country": parts[2]}

    with ThreadPoolExecutor(max_workers=max(1, len(ips))) as ex:
        found = [o for o in ex.map(origin, ips) if o]
    names: dict[str, str] = {}
    uniq = list(dict.fromkeys(o["asn"] for o in found))
    if uniq:
        with ThreadPoolExecutor(max_workers=len(uniq)) as ex:
            for asn, recs in zip(uniq, ex.map(lambda a: look(CYMRU_AS.format(asn=a), "TXT"), uniq)):
                if recs:
                    parts = [p.strip() for p in _txt(recs[0]).split("|")]
                    names[asn] = parts[-1] if len(parts) >= 5 else ""
    out, seen = [], set()
    for o in found:
        if o["asn"] in seen:
            continue
        seen.add(o["asn"])
        out.append({**o, "name": names.get(o["asn"], "")})
    return out


def _evidence(fp: dict) -> list[Evidence]:
    look: Lookup = fp["lookup"]
    ev = []
    by_src: dict[str, list[str]] = {}
    for p in fp["providers"]:
        by_src.setdefault(p["source"], []).append(f"{p['provider']} ({p['record']})")
    for src, items in by_src.items():
        if src == "Team Cymru IP-to-ASN":
            url = "https://www.team-cymru.com/ip-asn-mapping"
        else:
            rtype, name = src.split(" ", 1)
            url = look.urls.get((name, rtype)) or f"https://dns.google/resolve?name={name}&type={rtype}"
        ev.append(Evidence(f"{src} via Cloudflare and Google DoH" if src != "Team Cymru IP-to-ASN" else src,
                           url, "; ".join(items)[:400]))
    return ev


def _health(fp: dict) -> tuple[bool, float, list[str]]:
    look: Lookup = fp["lookup"]
    lim = list(LIMITS)
    if look.disagree:
        lim.append("The two resolvers returned different records for: " + ", ".join(look.disagree)
                   + "; the union is used.")
    if look.failed:
        lim.append("No resolver answered: " + ", ".join(look.failed) + ".")
    core_failed = any(x.startswith(("NS ", "MX ")) and x.endswith(" " + fp["domain"]) for x in look.failed)
    conf = 1.0 if not look.disagree and not look.failed else 0.8
    return not core_failed, conf, lim


def _summary(providers: list[dict]) -> str:
    parts = []
    for layer in LAYERS:
        names = [p["provider"] for p in providers if p["layer"] == layer]
        if names and layer != "saas-verified":
            parts.append(f"{LAYER_WORDS[layer]}: {', '.join(names[:3])}{' and more' if len(names) > 3 else ''}")
    return "; ".join(parts)


def handle_footprint(body: dict, f: Fetcher) -> Answer:
    domain = parse_domain(body)
    fp = footprint(domain, f)
    ok, conf, lim = _health(fp)
    look: Lookup = fp["lookup"]
    fields = {"domain": domain, "provider_count": len({p["provider"] for p in fp["providers"]}),
              "providers": [{k: p[k] for k in ("provider", "layer", "record")} for p in fp["providers"]]}
    extra = {"unattributed": fp["unattributed"][:20], "asns": fp["asns"], "spf": fp["spf"], "dmarc": fp["dmarc"]}
    if not ok:
        ans = unverified({**fields, "provider_count": None}, f"The NS or MX lookup for {domain} got no answer from "
                         "either resolver, so its footprint cannot be stated. Nothing was guessed.",
                         evidence=_evidence(fp), limitations=lim)
        ans.extra = extra
        return ans
    if not any(look(domain, "SOA")) and not fp["providers"] and not fp["unattributed"]:
        return Answer(fields={**fields, "provider_count": 0}, verified=True, label="no-domain",
                      reason=f"{domain} has no NS, MX, TXT or web records: it does not appear to exist in DNS.",
                      evidence=_evidence(fp), limitations=lim, extra=extra)
    s = _summary(fp["providers"])
    saas = [p["provider"] for p in fp["providers"] if p["layer"] == "saas-verified"]
    reason = (f"{domain} visibly depends on {fields['provider_count']} outside provider(s)"
              + (f": {s}" if s else "") + (f"; domain verified with {len(saas)} SaaS service(s)" if saas else "") + ".")
    return Answer(fields=fields, verified=True, label="mapped", confidence=conf, reason=reason,
                  evidence=_evidence(fp), limitations=lim, extra=extra)


def parse_domains(body: dict) -> list[str]:
    flat = P.flatten(body)
    raw = flat.get("domains") or flat.get("organisations") or flat.get("organizations") or flat.get("text") or ""
    items = raw if isinstance(raw, list) else re.split(r"[,\s;]+", str(raw))
    out = []
    for it in items:
        if not isinstance(it, str) or not it.strip():
            continue
        try:
            d = parse_domain({"domain": it.strip()})
        except MissingParam:
            continue
        if d not in out:
            out.append(d)
    if len(out) < 2:
        raise MissingParam("give 2 to 6 domains, e.g. {\"domains\": [\"woolworths.com.au\", \"bunnings.com.au\"]}")
    if len(out) > MAX_SHARED:
        raise MissingParam(f"at most {MAX_SHARED} domains per request")
    return out


def handle_shared(body: dict, f: Fetcher) -> Answer:
    domains = parse_domains(body)
    with ThreadPoolExecutor(max_workers=len(domains)) as ex:
        fps = list(ex.map(lambda d: footprint(d, f), domains))
    lim = list(LIMITS)
    missing = []
    for fp in fps:
        ok, _, l2 = _health(fp)
        if not ok:
            missing.append(fp["domain"])
        lim += [x for x in l2 if x not in lim]
    groups: dict[tuple[str, str], list[dict]] = {}
    for fp in fps:
        for p in fp["providers"]:
            key = (p["layer"], p["provider"].split(" ", 1)[0] if p["layer"] == "network" else p["provider"])
            groups.setdefault(key, []).append({"domain": fp["domain"], "provider": p["provider"], "record": p["record"]})
    shared = [{"provider": v[0]["provider"], "layer": k[0],
               "domains": [x["domain"] for x in v], "records": [f"{x['domain']}: {x['record']}" for x in v]}
              for k, v in groups.items() if len({x["domain"] for x in v}) >= 2]
    order = {l: i for i, l in enumerate(LAYERS)}
    shared.sort(key=lambda s: (order[s["layer"]], -len(s["domains"]), s["provider"]))
    fields = {"domains": domains, "shared_count": len(shared), "shared": shared}
    ev = [e for fp in fps for e in _evidence(fp)][:24]
    extra = {"footprints": {fp["domain"]: [f"{p['layer']}: {p['provider']}" for p in fp["providers"]] for fp in fps}}
    if missing:
        ans = unverified({**fields, "shared_count": None}, "No resolver answered the NS or MX lookup for "
                         + ", ".join(missing) + ", so what is shared cannot be stated. Nothing was guessed.",
                         evidence=ev, limitations=lim)
        ans.extra = extra
        return ans
    core = [s for s in shared if s["layer"] != "saas-verified"]
    if shared:
        head = "; ".join(f"{s['provider']} ({LAYER_WORDS[s['layer']]}, {len(s['domains'])} of {len(domains)})"
                         for s in (core or shared)[:4])
        reason = (f"{len(shared)} provider(s) are shared by at least two of {', '.join(domains)}: {head}"
                  + (" and more" if len(core or shared) > 4 else "") + ". A shared provider is a shared dependency, "
                  "not evidence of a shared incident.")
    else:
        reason = f"No provider visible in DNS is shared by any two of {', '.join(domains)}."
    return Answer(fields=fields, verified=True, label="shared" if shared else "none-shared",
                  confidence=1.0 if not any("different records" in x or "No resolver" in x for x in lim) else 0.8,
                  reason=reason, evidence=ev, limitations=lim, extra=extra)


SERVICE = Service(
    slug="infra-footprint",
    name="Infrastructure Footprint (shared providers from public DNS) by AdversarialEval",
    version="1.0.0",
    description=("Which outside providers a domain visibly depends on, and which providers several "
                 "organisations share: DNS hosting (NS), inbound email (MX), email senders (SPF includes), "
                 "DMARC reporting, web edge/CDN (www CNAME chain), hosting network (origin AS from Team Cymru) "
                 "and SaaS domain verifications. Every provider is tied to the exact public DNS record that "
                 "shows it, asked of two independent DNS-over-HTTPS resolvers; unknown records are listed as "
                 "unattributed, never guessed. Built for cyber-impact work (which organisations share the "
                 "provider in an incident) and says plainly that a shared provider is not a shared incident."),
    endpoints=[
        Endpoint(path="/footprint", intent="INFRASTRUCTURE_FOOTPRINT",
                 description=("The outside providers one domain visibly depends on, by layer, each with the "
                              "DNS record that shows it."),
                 params=[Param("domain", "string", "Domain name, URL or email address, e.g. woolworths.com.au")],
                 handler=handle_footprint, output={"provider_count": "provider_count"},
                 empty={"domain": None, "provider_count": None, "providers": []}),
        Endpoint(path="/shared", intent="INFRASTRUCTURE_SHARED_PROVIDERS",
                 description=("The providers that two or more of 2-6 domains have in common, by layer, with "
                              "the record behind each."),
                 params=[Param("domains", "list", "2 to 6 domain names")],
                 handler=handle_shared, output={"shared_count": "shared_count"},
                 empty={"domains": [], "shared_count": None, "shared": []}),
    ],
    sources=[
        Source("Cloudflare DNS over HTTPS", "https://developers.cloudflare.com/1.1.1.1/encryption/dns-over-https/",
               "public resolver, free use"),
        Source("Google Public DNS over HTTPS", "https://developers.google.com/speed/public-dns/docs/doh",
               "public resolver, free use"),
        Source("Team Cymru IP to ASN mapping (DNS)", "https://www.team-cymru.com/ip-asn-mapping",
               "free public service"),
    ],
    limitations=LIMITS + ["DNS answers are cached for 60 s.",
                          "Provider names come from a published suffix table in the source code; "
                          "records outside it are returned as unattributed."],
    register=(),
)
