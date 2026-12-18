# Hosting the Miners

How our provider-kit Miners are hosted, how to run them somewhere else, and how to keep them
reliably up. Read with [`providers/README.md`](../providers/README.md), which covers building a
Miner.

## 1. What the node needs from a host

A Miner is a URL. The node reads `base_url` + `external_path` from the registered YAML and sends
HTTPS POSTs to it. That URL must:

| Need | Why | How we meet it |
|---|---|---|
| Public HTTPS with a valid certificate | the node will not call plain HTTP or a bad certificate | Vercel, or Caddy with Let's Encrypt |
| Answer within the node's timeout | a slow answer counts as a failure | sources cached; each lookup is capped at 20 s |
| Stay up every epoch | an unreachable Miner is disqualified for that epoch | hourly health check, a second host ready |
| Never change behind the YAML | the YAML is pinned by hash on chain | the YAML is generated from code; CI fails on drift |

Reliability is 20 of the 100 points, and most evaluators lost in Part 1 were lost to hosting.
1277 was rejected because its Kaggle host was offline. **Hosting is part of the product.**

## 2. Our setup today: Vercel

```
node  --POST-->  https://adversarialeval.vercel.app/p/<slug>/<endpoint>
                 vercel.json rewrite -> site/api/providers.py (one function)
                 -> site/api/_providers/ (generated copy of providers/) -> the source APIs
```

- The Vercel project's root directory is `site`. Every push to `main` deploys automatically.
- One function serves every Miner, so adding Miners does not use up the free plan's 12 functions.
- `tools/sync_site_api.py` copies `providers/` into `site/api/_providers/`. **Commit the copy in the
  same commit as the change.** CI fails if it is stale, which is what broke run 2bf94ce on 18 Dec.

### Settings (Vercel dashboard, Project, Settings)

| Setting | Value | Note |
|---|---|---|
| Root Directory | `site` | already set |
| Function max duration | 30 s (`site/vercel.json`) | Hobby allows up to 60 s |
| Function region | the one closest to the node (US East, `iad1`) | Settings, Functions |
| `NVD_API_KEY` (optional) | a free NVD key | raises NVD's limit from 5 to 50 requests per 30 s |
| `PROVIDERS_RATE_PER_MIN` (optional) | default 240 | requests per minute per client IP |

To add a key: Settings, Environment Variables, add it for Production, then Redeploy. Keys never go
in the repo or the YAML.

### Check a deploy

```bash
curl -s https://adversarialeval.vercel.app/p | python3 -m json.tool        # every Miner and version
python -m providers.kit.selftest cve-facts-nvd --url https://adversarialeval.vercel.app/p/cve-facts-nvd
python -m providers.kit.selftest dns-tls-facts --url https://adversarialeval.vercel.app/p/dns-tls-facts
```

### Know the limits of the free plan

- **Hobby is for personal, non-commercial use.** A Miner that earns from paid requests is
  commercial use. Before real earnings, move to Vercel Pro (about $20 a month) or to the VM setup
  below. For the hackathon, testnet use is fine.
- Hobby also caps function invocations, bandwidth and duration. Check the current numbers under
  Settings, Usage. Our answers are small JSON, so bandwidth is not the constraint; invocations
  are.
- Vercel functions are stateless, so the cache is per instance and a cold start empties it. This
  is fine for correctness, but the first request after a cold start is slower.

## 3. The second host: a VM (and the plan if Vercel is down)

The same code runs as one standard-library process: `python -m providers.serve`. The routes are
identical to Vercel's, so the same YAML works with only `base_url` changed.

### 3a. Get a machine

Any Linux VM with a public IP works. The **Oracle Cloud Always Free** ARM shape (up to 4 cores and
24 GB) costs nothing and stays on. Sign up at cloud.oracle.com (it asks for a card to check
identity), then create an instance:
- image: Ubuntu 24.04
- shape: VM.Standard.A1.Flex, with 1 OCPU and 6 GB, which is plenty
- download the SSH key it offers

In the VCN's security list, open TCP 80 and 443 for ingress from 0.0.0.0/0.

### 3b. Point a name at it

Caddy needs a domain name to get a certificate. Use a subdomain you own, for example
`miners.yourdomain.com`, with an `A` record set to the VM's public IP. A free DuckDNS name also
works.

### 3c. Install (as root on the VM)

```bash
apt-get update && apt-get install -y python3 git caddy
useradd --system --home /opt/adversarialeval miner
git clone https://github.com/Ritapossible/AdversarialEval /opt/adversarialeval
chown -R miner: /opt/adversarialeval
# host firewall (Ubuntu images on Oracle also have iptables rules: allow 80/443 there too)
iptables -I INPUT 6 -p tcp -m multiport --dports 80,443 -j ACCEPT && netfilter-persistent save

# the Miners, as a service that restarts on failure and on reboot
cp /opt/adversarialeval/deploy/providers/providers.service /etc/systemd/system/
systemctl daemon-reload && systemctl enable --now providers
curl -s 127.0.0.1:8080/healthz                     # {"ok": true}

# HTTPS in front: edit the domain first
sed 's/miners.example.com/miners.yourdomain.com/' /opt/adversarialeval/deploy/providers/Caddyfile > /etc/caddy/Caddyfile
systemctl reload caddy
curl -s https://miners.yourdomain.com/p              # from anywhere
```

Optional keys go in `/etc/providers.env` (`NVD_API_KEY=...`, mode 600), never in the repo.

### 3d. Or with Docker

```bash
docker build -f deploy/providers/Dockerfile -t ae-providers .
docker run -d --name providers --restart unless-stopped -p 127.0.0.1:8080:8080 ae-providers
```

Keep Caddy in front, as in 3c. The image runs as a non-root user and has a health check.

### 3e. Update the VM after a code change

```bash
cd /opt/adversarialeval && sudo -u miner git pull --ff-only && systemctl restart providers
python3 -m providers.kit.selftest dns-tls-facts --url https://miners.yourdomain.com/p/dns-tls-facts
```

### Hosts we do not use for Miners

| Host | Why not |
|---|---|
| Kaggle notebooks | sessions end; this is how 1277 was lost |
| ngrok or Cloudflare quick tunnels | idle limits and URLs that change; 530 errors killed several Part 1 evaluators |
| Hugging Face free Spaces | sleep after 48 hours without traffic, and the next request waits for a cold start |

## 4. Moving a Miner between hosts

`base_url` is in the registered YAML, so a new host means:
1. regenerate the YAML (`python -m providers.kit.yamlgen <slug> --base-url https://new-host --out miner/<slug>.yaml`)
2. commit it
3. send `updateMiner` with the YAML pinned to that commit and its new hash

The Miner keeps its id.

**Better:** register with a domain you control, such as `https://miners.yourdomain.com`, from the
start. That domain can point at Vercel (Settings, Domains) or at the VM. Moving host is then a DNS
change with no transaction, and failover takes minutes. This is the single best reliability
decision we can make before registering more Miners.

## 5. Monitoring

| What | Where | How often |
|---|---|---|
| Our truth cases against the live Miners | GitHub Actions, `miner-health` workflow ([runs](https://github.com/Ritapossible/AdversarialEval/actions/workflows/miner-health.yml)) | hourly, plus Run workflow by hand |
| Whether the node can reach the Miner | `GET https://devnode.telegraphprotocol.com/miner-status?miner=<slug>` | before and after each epoch |
| The node's validation verdict | `GET https://devnode.telegraphprotocol.com/api/miners/<id>/validation` | after registering |
| Our own health route | `GET /p/<slug>` (Vercel) or `/healthz` (VM) | from any uptime monitor |

The hourly workflow only reads and never commits. Its run history is our uptime and correctness
record, and each run keeps its JSON report as an artifact for 30 days. To get emailed when it
fails, watch the repo and turn on Actions notifications in GitHub's settings.

## 6. When something breaks

| Symptom | Likely cause | Action |
|---|---|---|
| `miner-health` red on one case | a source changed a record (NVD rescored a CVE, a DNS record moved) | re-read the source; if the source changed, update the case with today's date; if the Miner is wrong, fix it |
| red on every case | Vercel deploy failed, or a source is down | check the Vercel deploy log; `GET /p`; answers from a down source say `verified: false`, which is honest but scores 0 |
| node says unreachable | host down, or certificate or DNS problem | fail over: point the domain at the VM (section 4) |
| CI red after a change | site copy or YAML not regenerated | `python tools/sync_site_api.py`; `python -m providers.kit.yamlgen <slug> --out miner/<slug>.yaml`; commit everything together |
| answers abstain on TLS | the canary found interception or a missing trust store | expected on proxied networks; on Vercel or a VM it means the CA bundle is missing: install `ca-certificates` |

## 7. Security checklist

- No keys in the repo, YAML or logs. Request bodies are never logged.
- Request bodies are capped at 64 KB, and requests are rate-limited per IP.
- Source data and our own errors never pass through as tracebacks.
- The VM service runs as a non-root user with `NoNewPrivileges` and a read-only system.
- The owner signs registrations and updates from their own wallet. The repo holds no wallet key.
