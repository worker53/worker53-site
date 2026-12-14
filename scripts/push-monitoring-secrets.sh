#!/usr/bin/env bash
# Copy .env.monitoring + rendered alertmanager config to VPS (secrets never in git).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REMOTE="${REMOTE:-worker@lovebali.lol}"
SSH_PORT="${SSH_PORT:-2053}"
DEST="${DEPLOY_DEST:-/home/worker/worker53}"

if [[ ! -f "$ROOT/.env.monitoring" ]]; then
  echo "Run: bash scripts/sync-monitoring-env.sh <TELEGRAM_CHAT_ID>" >&2
  exit 1
fi

# Render locally the same way as on-server script
set -a
# shellcheck disable=SC1090
source "$ROOT/.env.monitoring"
set +a
export TELEGRAM_BOT_TOKEN TELEGRAM_CHAT_ID
envsubst <"$ROOT/monitoring/alertmanager/alertmanager.yml.template" >"$ROOT/monitoring/alertmanager/alertmanager.runtime.yml"
chmod 600 "$ROOT/.env.monitoring"
chmod 644 "$ROOT/monitoring/alertmanager/alertmanager.runtime.yml"

SCP=(scp -P "$SSH_PORT" -o BatchMode=yes)
"${SCP[@]}" "$ROOT/.env.monitoring" "$REMOTE:$DEST/.env.monitoring"
"${SCP[@]}" "$ROOT/monitoring/alertmanager/alertmanager.runtime.yml" \
  "$REMOTE:$DEST/monitoring/alertmanager/alertmanager.runtime.yml"
ssh -p "$SSH_PORT" -o BatchMode=yes "$REMOTE" "chmod 600 '$DEST/.env.monitoring' && chmod 644 '$DEST/monitoring/alertmanager/alertmanager.runtime.yml'"
echo "Pushed monitoring secrets to $DEST"