#!/usr/bin/env bash
# Run ON lovebali (or via ssh) after application deploy. Binds metrics to 127.0.0.1 only.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

PW_FILE="${HOME}/.worker53-grafana-admin"
if [[ -z "${GRAFANA_ADMIN_PASSWORD:-}" ]]; then
  if [[ -f "$PW_FILE" ]]; then
    GRAFANA_ADMIN_PASSWORD="$(<"$PW_FILE")"
  else
    GRAFANA_ADMIN_PASSWORD="$(openssl rand -hex 16)"
    printf '%s\n' "$GRAFANA_ADMIN_PASSWORD" >"$PW_FILE"
    chmod 600 "$PW_FILE"
    echo "Grafana admin password saved to $PW_FILE (user: admin)" >&2
  fi
fi
export GRAFANA_ADMIN_PASSWORD

ENV_FILE="$ROOT/.env.monitoring"
if [[ ! -f "$ENV_FILE" ]]; then
  echo "Missing $ENV_FILE — copy .env.monitoring.example (TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID)" >&2
  exit 1
fi
set -a
# shellcheck disable=SC1090
source "$ENV_FILE"
set +a
: "${TELEGRAM_BOT_TOKEN:?}"
: "${TELEGRAM_CHAT_ID:?}"
export TELEGRAM_BOT_TOKEN TELEGRAM_CHAT_ID
envsubst <"$ROOT/monitoring/alertmanager/alertmanager.yml.template" >"$ROOT/monitoring/alertmanager/alertmanager.runtime.yml"
chmod 600 "$ROOT/.env.monitoring"
chmod 644 "$ROOT/monitoring/alertmanager/alertmanager.runtime.yml"

chmod +x "$ROOT/scripts/deploy-vps-monitoring.sh" 2>/dev/null || true
sudo docker compose \
  -f docker-compose.yml \
  -f docker-compose.vps-monitoring.yml \
  --profile monitoring up -d --remove-orphans

# Ensure legacy one-shot stack containers are not left running beside systemd
sudo docker compose -f docker-compose.yml --profile stack stop app nginx 2>/dev/null || true

echo "Grafana:  ssh -p 2053 -L 3000:127.0.0.1:3000 worker@lovebali.lol  →  http://127.0.0.1:3000"
echo "Prometheus: ssh -L 9090:127.0.0.1:9090 ..."
sudo docker compose --profile monitoring ps