#!/usr/bin/env bash
# One-time on lovebali: install cloudflared + systemd (requires TUNNEL_TOKEN in .env).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
UNIT=cloudflared-worker53.service

if [[ "$(id -u)" -ne 0 ]]; then
  echo "Run with sudo: sudo bash $ROOT/scripts/setup-cloudflared.sh" >&2
  exit 1
fi

if [[ ! -f "$ROOT/.env" ]]; then
  echo "Missing $ROOT/.env" >&2
  exit 1
fi

if ! grep -qE '^TUNNEL_TOKEN=.+' "$ROOT/.env"; then
  echo "Add TUNNEL_TOKEN=... to $ROOT/.env (see deploy/CLOUDFLARE_TUNNEL.md)" >&2
  exit 1
fi

bash "$ROOT/scripts/install-cloudflared.sh"

# Behind Cloudflare: trust forwarded headers for chat rate limits + Secure cookies
if ! grep -q '^TRUST_PROXY=' "$ROOT/.env"; then
  echo "TRUST_PROXY=1" >> "$ROOT/.env"
elif grep -q '^TRUST_PROXY=0' "$ROOT/.env"; then
  sed -i 's/^TRUST_PROXY=0/TRUST_PROXY=1/' "$ROOT/.env"
fi
chown worker:worker "$ROOT/.env"
chmod 600 "$ROOT/.env"

install -m 644 "$ROOT/deploy/$UNIT" "/etc/systemd/system/$UNIT"
systemctl daemon-reload
systemctl enable "$UNIT"
systemctl restart "$UNIT"
systemctl restart worker53
systemctl --no-pager status "$UNIT"