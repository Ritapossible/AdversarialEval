# deploy/: the executor host

The executor is the public HTTPS endpoint registered as `wasmRunnableUrl`. Validators send it
15 public pairs before downloading the package, then re-score the same texts and demand
bit-identical results. So it must run the kit's `adapterexec` on the real foundation, engine
and the **exact registered package bytes**.

| File | What |
|---|---|
| `setup_vm.sh` | One-time setup on Ubuntu/Debian: Go, Caddy, 2 GB swap, kit 702b82c + reference-aware foundation, builds, services |
| `adapterexec.service` | systemd unit (loopback :8080, restarts, read-only filesystem, last to be OOM-killed, at most 512 MB in swap) |
| `adapterexec.env.example` | Paths and public hashes → `/etc/adapterexec.env` |
| `Caddyfile` | TLS via Let's Encrypt on `EXEC_HOST` (e.g. `<ip-with-dashes>.sslip.io`) |
| `healthcheck.sh` | Calls the public URL with the node's own client, SSRF guard on, like a validator |
| `package_hash.sh` | Prints the keccak256 a package was registered under |

Requirements: a public IPv4, 4 GB RAM or more, ports 80 and 443 open, and the registered
package committed in the repo (`PACKAGE` in `adapterexec.env.example`, with its `HASHES.txt`).
Validators refuse private and loopback addresses and don't follow redirects. Keep it running
until the registration is decided (about 1.5 h on testnet), and while the adapter is Canonical.

Measured on 2026-12-20 (`scripts/rehearse.sh`, 4 cores, current foundation `ec915083…`, package
`a5220ae5…`): identity echoed, one 15-pair request (30 texts) in 3 min 36 s, executor peak RSS
2.55 GB. Other apps on the same VM should be capped so they can't push it into swap.

The components were tested locally (`scripts/rehearse.sh`). These deploy files haven't run on
a real VM yet, so the first run of `setup_vm.sh` is where to look if something breaks.
