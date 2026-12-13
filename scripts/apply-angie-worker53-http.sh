#!/usr/bin/env bash
# One-time: port-80 vhost for worker53 (no xray/443). Requires sudo.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ANGIE=/opt/xray-vps-setup/angie.conf
MARKER="server_name worker53.lovebali.lol"

if [[ "$(id -u)" -ne 0 ]]; then
  echo "Run with sudo: sudo bash $ROOT/scripts/apply-angie-worker53-http.sh" >&2
  exit 1
fi

if grep -q "$MARKER" "$ANGIE"; then
  echo "angie: worker53 port 80 block already present"
else
  BAK="${ANGIE}.bak-worker53-port80-$(date +%Y%m%d%H%M%S)"
  cp "$ANGIE" "$BAK"
  python3 <<'PY'
from pathlib import Path

angie = Path("/opt/xray-vps-setup/angie.conf")
text = angie.read_text()
needle = "    server {\n        listen 80;\n        listen [::]:80;\n        return 301 https://$host$request_uri;"
if needle not in text:
    raise SystemExit("angie.conf layout unexpected — not patching")
block = """    server {
        listen 80;
        listen [::]:80;
        server_name worker53.lovebali.lol;

        location / {
            proxy_pass http://127.0.0.1:8765;
            proxy_http_version 1.1;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
        }
    }

"""
angie.write_text(text.replace(needle, block + needle, 1))
print("patched; backup:", BAK if False else "see " + str(angie) + ".bak-*")
PY
  echo "backup: latest ${ANGIE}.bak-worker53-port80-*"
fi

docker exec angie angie -t
docker compose -f /opt/xray-vps-setup/docker-compose.yml exec -T angie angie -s reload 2>/dev/null || \
  docker exec angie angie -s reload
echo "angie reloaded (port 80 vhost only)"
echo "Cloudflare: set worker53.lovebali.lol to A 2.27.120.173 DNS only (remove Tunnel type)"