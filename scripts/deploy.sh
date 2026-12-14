#!/usr/bin/env bash
# Deploy from your dev machine to lovebali.lol → /home/worker/worker53
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REMOTE="${REMOTE:-worker@lovebali.lol}"
SSH_PORT="${SSH_PORT:-2053}"
DEST="${DEPLOY_DEST:-/home/worker/worker53}"

SSH=(ssh -p "$SSH_PORT" -o BatchMode=yes)
SCP=(scp -P "$SSH_PORT" -o BatchMode=yes)
if [[ -n "${DEPLOY_SSH_KEY:-}" ]]; then
  SSH=(ssh -i "$DEPLOY_SSH_KEY" -p "$SSH_PORT" -o BatchMode=yes)
  SCP=(scp -i "$DEPLOY_SSH_KEY" -P "$SSH_PORT" -o BatchMode=yes)
fi

"${SSH[@]}" "$REMOTE" "mkdir -p '$DEST'"

tar -C "$ROOT" -czf - \
  --exclude='.venv' \
  --exclude='__pycache__' \
  --exclude='.env' \
  --exclude='.env.monitoring' \
  --exclude='monitoring/alertmanager/alertmanager.runtime.yml' \
  --exclude='data/messages.json' \
  --exclude='data/started_at' \
  --exclude='data/stats_cache.json' \
  --exclude='data/project_status_cache.json' \
  . | "${SSH[@]}" "$REMOTE" "tar -C '$DEST' -xzf -"

if [[ -f "$ROOT/.env" ]] && [[ "${DEPLOY_SKIP_LOCAL_ENV:-0}" != "1" ]]; then
  "${SCP[@]}" "$ROOT/.env" "$REMOTE:$DEST/.env"
  "${SSH[@]}" "$REMOTE" "chmod 600 '$DEST/.env'"
elif [[ ! -f "$ROOT/.env" ]] || [[ "${DEPLOY_SKIP_LOCAL_ENV:-0}" == "1" ]]; then
  "${SSH[@]}" "$REMOTE" "test -f '$DEST/.env' || { echo 'missing server .env — copy .env.example on the server' >&2; exit 1; }"
  if [[ "${DEPLOY_SKIP_LOCAL_ENV:-0}" == "1" ]]; then
    echo "DEPLOY_SKIP_LOCAL_ENV=1 — kept existing $DEST/.env on server" >&2
  else
    echo "warning: no local .env — using server $DEST/.env" >&2
  fi
fi

# Production keys (do not rely on local TRUST_PROXY=0 overwriting tunnel settings)
"${SSH[@]}" "$REMOTE" "ENV='$DEST/.env'; test -f \"\$ENV\" || touch \"\$ENV\"; chmod 600 \"\$ENV\"
set_kv() {
  local k=\"\$1\" v=\"\$2\"
  if grep -q \"^\${k}=\" \"\$ENV\"; then
    sed -i \"s|^\${k}=.*|\${k}=\${v}|\" \"\$ENV\"
  else
    if [[ -s \"\$ENV\" ]] && [[ \"\$(tail -c1 \"\$ENV\")\" != \$'\\n' ]]; then
      echo >> \"\$ENV\"
    fi
    printf '%s=%s\\n' \"\$k\" \"\$v\" >> \"\$ENV\"
  fi
}
set_kv TRUST_PROXY 1
set_kv MUSIC_GEO_HIDE_RU 1
set_kv USAGE_STATS_MP3BEZRABOT /home/worker/mp3bezrabot/logs/usage.json
"

"${SSH[@]}" "$REMOTE" "chmod +x '$DEST'/scripts/*.sh && bash '$DEST/scripts/install-venv.sh'"

if "${SSH[@]}" "$REMOTE" "sudo -n systemctl restart worker53" 2>/dev/null; then
  "${SSH[@]}" "$REMOTE" "sudo -n systemctl --no-pager status worker53"
else
  echo
  echo "Deploy sync + venv complete. One-time on the server:"
  echo "  ssh -p $SSH_PORT $REMOTE 'sudo bash $DEST/scripts/setup-server.sh'"
  echo "  see deploy/VPN_STACK_DO_NOT_TOUCH.md (never touch Angie/xray VPN stack)"
fi