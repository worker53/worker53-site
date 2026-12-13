#!/usr/bin/env bash
# Install cloudflared binary (no Angie/xray changes).
set -euo pipefail

ARCH="$(uname -m)"
case "$ARCH" in
  x86_64) ASSET=cloudflared-linux-amd64 ;;
  aarch64 | arm64) ASSET=cloudflared-linux-arm64 ;;
  *)
    echo "unsupported arch: $ARCH" >&2
    exit 1
    ;;
esac

URL="https://github.com/cloudflare/cloudflared/releases/latest/download/${ASSET}"
TMP="$(mktemp)"
trap 'rm -f "$TMP"' EXIT

curl -fsSL "$URL" -o "$TMP"
chmod +x "$TMP"

if [[ "$(id -u)" -eq 0 ]]; then
  install -m 755 "$TMP" /usr/local/bin/cloudflared
else
  sudo install -m 755 "$TMP" /usr/local/bin/cloudflared
fi

echo "cloudflared: $(/usr/local/bin/cloudflared --version)"