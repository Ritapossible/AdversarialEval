#!/usr/bin/env bash
# One-time executor setup on a fresh Ubuntu/Debian VM (4 GB RAM is enough for the executor
# alone; ports 80/443 open). Safe to re-run.
#   sudo EXEC_HOST=203-0-113-7.sslip.io bash deploy/setup_vm.sh
# Run from /opt/adversarialeval (a clone of the repo at the commit that holds the package).
set -euo pipefail
: "${EXEC_HOST:?set EXEC_HOST to the public hostname, e.g. <ip-with-dashes>.sslip.io}"
ROOT=/opt/adversarialeval
cd "$ROOT"
GO_VERSION=${GO_VERSION:-1.25.7}

apt-get update -y
apt-get install -y git curl python3 gcc debian-keyring debian-archive-keyring apt-transport-https gpg
if ! command -v go >/dev/null || ! go version | grep -q "go1.2[5-9]"; then
  curl -fsSL "https://go.dev/dl/go${GO_VERSION}.linux-$(dpkg --print-architecture).tar.gz" | tar -C /usr/local -xz
fi
export PATH=/usr/local/go/bin:$PATH
if ! command -v caddy >/dev/null; then   # official Caddy apt repository (caddyserver.com/docs/install)
  curl -1sLf https://dl.cloudsmith.io/public/caddy/stable/gpg.key | gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt > /etc/apt/sources.list.d/caddy-stable.list
  apt-get update -y && apt-get install -y caddy
fi

# 2 GB swap so a co-hosted app's spike can't OOM-kill anything; the executor itself is kept
# out of swap by its unit (MemorySwapMax, OOMScoreAdjust). Low swappiness: swap is a last resort.
if ! swapon --show | grep -q /swapfile; then
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi
sysctl -q vm.swappiness=10 && echo 'vm.swappiness=10' > /etc/sysctl.d/99-adversarialeval.conf

bash scripts/setup_foundation_ref.sh        # kit 702b82c + reference-aware foundation (hash-checked)
(cd third_party/minicheck/kit && go build -o "$ROOT/runs/bin/adapterexec" ./cmd/adapterexec)
(cd tools/remotecheck && go build -o "$ROOT/runs/bin/remotecheck" .)
PACKAGE=$(sed -n 's/^PACKAGE=//p' deploy/adapterexec.env.example)
test -f "$PACKAGE" || { echo "package $PACKAGE is not in this checkout"; exit 1; }
bash deploy/package_hash.sh "$PACKAGE" >/dev/null

id adapterexec >/dev/null 2>&1 || useradd --system --no-create-home adapterexec
install -m 0644 deploy/adapterexec.env.example /etc/adapterexec.env
install -m 0644 deploy/adapterexec.service /etc/systemd/system/adapterexec.service
install -m 0644 deploy/Caddyfile /etc/caddy/Caddyfile
mkdir -p /etc/systemd/system/caddy.service.d
printf '[Service]\nEnvironment=EXEC_HOST=%s\n' "$EXEC_HOST" > /etc/systemd/system/caddy.service.d/host.conf
systemctl daemon-reload
systemctl enable adapterexec
systemctl restart adapterexec   # a re-run after a package change must load the new package
systemctl restart caddy
echo "executor: https://$EXEC_HOST/  (check: bash deploy/healthcheck.sh https://$EXEC_HOST/)"
