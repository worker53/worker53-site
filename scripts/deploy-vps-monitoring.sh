#!/usr/bin/env bash
# Run ON lovebali (or via ssh) after application deploy. Binds metrics to 127.0.0.1 only.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

export GRAFANA_ADMIN_PASSWORD="${GRAFANA_ADMIN_PASSWORD:-changeme}"

chmod +x "$ROOT/scripts/deploy-vps-monitoring.sh" 2>/dev/null || true
sudo docker compose \
  -f docker-compose.yml \
  -f docker-compose.vps-monitoring.yml \
  --profile monitoring up -d

echo "Grafana:  ssh -p 2053 -L 3000:127.0.0.1:3000 worker@lovebali.lol  →  http://127.0.0.1:3000"
echo "Prometheus: ssh -L 9090:127.0.0.1:9090 ..."
sudo docker compose --profile monitoring ps