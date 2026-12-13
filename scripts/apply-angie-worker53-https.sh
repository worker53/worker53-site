#!/usr/bin/env bash
# HTTPS for worker53 on 443 via existing xray → angie:4123 (direct VPS, no Cloudflare proxy).
# Backs up configs. Reloads angie ONLY.
# xray restart is MANUAL — see deploy/HTTPS_PLAN.md (restarts VPN / drops SSH).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ANGIE=/opt/xray-vps-setup/angie.conf
XRAY=/opt/xray-vps-setup/xray/config.json
HOST=worker53.lovebali.lol

if [[ "$(id -u)" -ne 0 ]]; then
  echo "Run with sudo: sudo bash $ROOT/scripts/apply-angie-worker53-https.sh" >&2
  exit 1
fi

TS="$(date +%Y%m%d%H%M%S)"
cp "$ANGIE" "${ANGIE}.bak-https-${TS}"
cp "$XRAY" "${XRAY}.bak-https-${TS}"

python3 <<'PY'
from pathlib import Path

host = "worker53.lovebali.lol"
angie = Path("/opt/xray-vps-setup/angie.conf")
text = angie.read_text()

# Port 80: redirect worker53 to HTTPS (not plain proxy)
old80 = """    server {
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
    }"""

new80 = """    server {
        listen 80;
        listen [::]:80;
        server_name worker53.lovebali.lol;
        return 301 https://$host$request_uri;
    }"""

if old80 in text:
    text = text.replace(old80, new80, 1)
elif f"server_name {host};" in text and "return 301 https://$host$request_uri" in text.split(host)[1][:200]:
    pass  # already redirect
elif f"server_name {host};" not in text:
    raise SystemExit("port 80 worker53 block missing — run apply-angie-worker53-http.sh first or patch manually")

if host not in text.split("listen                     127.0.0.1:4123")[0] or "acme worker53" not in text:
    if "acme_client worker53 " not in text:
        text = text.replace(
            "    acme_client vless https://acme-v02.api.letsencrypt.org/directory;",
            "    acme_client vless https://acme-v02.api.letsencrypt.org/directory;\n\n    acme_client worker53 https://acme-v02.api.letsencrypt.org/directory;",
            1,
        )
    block = """
    server {
        listen                     127.0.0.1:4123 ssl proxy_protocol;
        http2                      on;

        set_real_ip_from           127.0.0.1;
        real_ip_header             proxy_protocol;

        server_name                worker53.lovebali.lol;

        acme worker53;
        ssl_certificate $acme_cert_worker53;
        ssl_certificate_key $acme_cert_key_worker53;

        ssl_protocols              TLSv1.2 TLSv1.3;
        ssl_ciphers                TLS13_AES_128_GCM_SHA256:TLS13_AES_256_GCM_SHA384:TLS13_CHACHA20_POLY1305_SHA256:ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-ECDSA-CHACHA20-POLY1305;
        ssl_prefer_server_ciphers  on;

        ssl_stapling               on;
        ssl_stapling_verify        on;
        resolver                   1.1.1.1 valid=60s;
        resolver_timeout           2s;

        location / {
            proxy_pass http://127.0.0.1:8765;
            proxy_http_version 1.1;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto https;
        }
    }
"""
    # insert before final closing brace of http
    text = text.rstrip()
    if not text.endswith("}"):
        raise SystemExit("unexpected angie.conf end")
    text = text[:-1] + block + "\n}\n"

angie.write_text(text)
print("angie: patched HTTPS vhost")

import json
xray_path = Path("/opt/xray-vps-setup/xray/config.json")
cfg = json.loads(xray_path.read_text())
for ib in cfg.get("inbounds", []):
    if ib.get("protocol") != "vless":
        continue
    rs = ib.setdefault("streamSettings", {}).setdefault("realitySettings", {})
    names = rs.setdefault("serverNames", [])
    if host not in names:
        names.append(host)
xray_path.write_text(json.dumps(cfg, indent=2) + "\n")
print("xray: serverNames", rs.get("serverNames"))
PY

docker exec angie angie -t
docker exec angie angie -s reload

echo "SKIP: xray restart not run from this script."
echo "When ready (mobile SSH / maintenance): cd /opt/xray-vps-setup && sudo docker compose restart xray"

# TRUST_PROXY for angie headers
if [[ -f /home/worker/worker53/.env ]]; then
  if grep -q '^TRUST_PROXY=' /home/worker/worker53/.env; then
    sed -i 's/^TRUST_PROXY=.*/TRUST_PROXY=1/' /home/worker/worker53/.env
  else
    echo 'TRUST_PROXY=1' >> /home/worker/worker53/.env
  fi
  chown worker:worker /home/worker/worker53/.env
  chmod 600 /home/worker/worker53/.env
  systemctl restart worker53
fi

systemctl stop cloudflared-worker53 2>/dev/null || true
systemctl disable cloudflared-worker53 2>/dev/null || true

echo "Try: https://${HOST}/"
echo "DNS: A ${HOST} -> VPS IP, DNS only (grey)"