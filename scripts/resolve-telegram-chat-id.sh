#!/usr/bin/env bash
# Resolve TELEGRAM_CHAT_ID via getUpdates (send /start to the bot first, stop other bot pollers).
set -euo pipefail

MONITOR_ENV="${MONITOR_ENV:-$(cd "$(dirname "$0")/../../monitor" && pwd)/.env}"
if [[ ! -f "$MONITOR_ENV" ]]; then
  echo "Missing monitor .env at $MONITOR_ENV" >&2
  exit 1
fi
set -a
# shellcheck disable=SC1090
source "$MONITOR_ENV"
set +a
: "${TELEGRAM_BOT_TOKEN:?TELEGRAM_BOT_TOKEN not set in monitor .env}"

if [[ -n "${ALLOWED_TELEGRAM_ID:-}" ]]; then
  echo "${ALLOWED_TELEGRAM_ID%%,*}"
  exit 0
fi

echo "Send /start to your monitor bot in Telegram, then waiting for getUpdates…" >&2
for _ in $(seq 1 30); do
  id=$(curl -sS "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/getUpdates" | python3 -c "
import sys, json
d = json.load(sys.stdin)
for u in reversed(d.get('result') or []):
    m = u.get('message') or u.get('edited_message') or {}
    c = m.get('chat') or {}
    if c.get('id'):
        print(c['id'])
        break
" 2>/dev/null || true)
  if [[ -n "$id" ]]; then
    echo "$id"
    exit 0
  fi
  sleep 2
done
echo "Could not resolve chat id. Message @userinfobot, set TELEGRAM_CHAT_ID in .env.monitoring" >&2
exit 1