# Publish worker53 with Cloudflare Tunnel (no VPN changes)

**browser → Cloudflare → outbound `cloudflared` → `http://127.0.0.1:8765`**

Never edit Angie/xray **443 / xray** (`deploy/VPN_STACK_DO_NOT_TOUCH.md`).

### Russia / no VPN

Many Russian ISPs block **Cloudflare proxied** traffic. Use **direct DNS** + **HTTP on port 80**:

1. Cloudflare DNS: **`worker53` A → `2.27.120.173`**, **DNS only** (delete the **Tunnel** row).
2. On VPS once: `sudo bash /home/worker/worker53/scripts/apply-angie-worker53-http.sh` (port **80** Angie vhost only).

Public URL: **http://worker53.lovebali.lol** (works without VPN in RU).  
`https://` on this hostname without Cloudflare needs 443 changes (xray) — not enabled by default.

Optional: keep `cloudflared` stopped when using direct A-only.

## Prerequisites

- `lovebali.lol` **Active** on Cloudflare with apex **A** → VPS IP (**DNS only**, grey cloud).
- `worker53.service` on the VPS at `127.0.0.1:8765`.

---

## Recommended: CLI tunnel (no Zero Trust / no card)

### Step 1 — Authorize once (you, in a terminal)

```bash
ssh -p 2053 -t worker@lovebali.lol
cloudflared tunnel login
```

- A URL appears — open it in a browser **while the command is still running**.
- Log in with your normal Cloudflare account (same as `dash.cloudflare.com`).
- Pick zone **`lovebali.lol`** → **Authorize**.
- Terminal should say success; file `~/.cloudflared/cert.pem` exists.

### Step 2 — Finish on the VPS (or ask the agent to run)

```bash
sudo bash /home/worker/worker53/scripts/setup-cloudflared-cli.sh
```

This creates tunnel `worker53`, DNS `worker53.lovebali.lol`, writes `deploy/cloudflared/config.yml`, enables `cloudflared-worker53.service`.

### Step 3 — Check

```bash
curl -sS -o /dev/null -w "%{http_code}\n" https://worker53.lovebali.lol/
sudo systemctl status cloudflared-worker53
```

Set `TRUST_PROXY=1` in `/home/worker/worker53/.env` (the CLI setup script does this).

---

## Alternative: Zero Trust dashboard token

If you use Zero Trust → Tunnels → connector **token** instead:

1. Add `TUNNEL_TOKEN=...` to `.env` and `bash scripts/deploy.sh`
2. `sudo bash /home/worker/worker53/scripts/setup-cloudflared.sh`

---

## Site updates

```bash
bash scripts/deploy.sh
```

Only restart tunnel if you changed tunnel config:

```bash
ssh -p 2053 worker@lovebali.lol 'sudo systemctl restart cloudflared-worker53'
```

## Quick test (random URL, not production)

```bash
cloudflared tunnel --url http://127.0.0.1:8765
```