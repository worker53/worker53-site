#!/usr/bin/env bash
# Build .env.monitoring from monitor bot token + chat id (never committed).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
MONITOR_ENV="${MONITOR_ENV:-$ROOT/../monitor/.env}"
OUT="$ROOT/.env.monitoring"
CHAT_ID="${TELEGRAM_CHAT_ID:-}"

if [[ -z "$CHAT_ID" && -n "${1:-}" ]]; then
  CHAT_ID="$1"
fi

if [[ ! -f "$MONITOR_ENV" ]]; then
  echo "Missing $MONITOR_ENV" >&2
  exit 1
fi

set -a
# shellcheck disable=SC1090
source "$MONITOR_ENV"
set +a
: "${TELEGRAM_BOT_TOKEN:?}"

if [[ -z "$CHAT_ID" ]]; then
  CHAT_ID="$(bash "$ROOT/scripts/resolve-telegram-chat-id.sh")"
fi

umask 077
printf 'TELEGRAM_BOT_TOKEN=%s\nTELEGRAM_CHAT_ID=%s\n' "$TELEGRAM_BOT_TOKEN" "$CHAT_ID" >"$OUT"
echo "Wrote $OUT (mode 600)"