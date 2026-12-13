#!/usr/bin/env bash
# One-time host setup on lovebali.lol (requires sudo).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
UNIT=worker53.service
RUN_USER=worker

if [[ "$(id -u)" -ne 0 ]]; then
  echo "Run with sudo: sudo bash $ROOT/scripts/setup-server.sh" >&2
  exit 1
fi

if [[ ! -f "$ROOT/.env" ]]; then
  echo "Missing $ROOT/.env — copy .env.example (HOST=127.0.0.1, TRUST_PROXY=1)" >&2
  exit 1
fi

install -d -o "$RUN_USER" -g "$RUN_USER" "$ROOT/data"
chmod 600 "$ROOT/.env"
chown "$RUN_USER:$RUN_USER" "$ROOT/.env"

if ! sudo -u "$RUN_USER" test -x "/home/$RUN_USER/.local/bin/uv"; then
  sudo -u "$RUN_USER" bash -c 'curl -LsSf https://astral.sh/uv/install.sh | sh'
fi

sudo -u "$RUN_USER" bash "$ROOT/scripts/install-venv.sh"

install -m 644 "$ROOT/deploy/$UNIT" "/etc/systemd/system/$UNIT"
systemctl daemon-reload
systemctl enable "$UNIT"
systemctl restart "$UNIT"
systemctl --no-pager status "$UNIT"

echo
echo "Site listens on 127.0.0.1:8765 only. Do not modify Angie/xray (VPN). See deploy/VPN_STACK_DO_NOT_TOUCH.md"