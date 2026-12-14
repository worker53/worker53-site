# Deployment (VPS only)

All production runtime lives on **lovebali.lol**. The Gentoo workstation is for editing and `git push` only — **no Docker or app install required locally**.

## Application (systemd — production default)

**Normal path:** merge PR into **`prod`** → GitHub Actions **Deploy production** (uses `DEPLOY_SKIP_LOCAL_ENV=1` in CI).

**Manual path** from Gentoo:

```bash
cd my_website
DEPLOY_SKIP_LOCAL_ENV=1 bash scripts/deploy.sh
```

- Syncs the tree to `/home/worker/worker53` (preserves server `.env`, `.env.monitoring`, chat log, caches).
- Does **not** ship `.env` or `.env.monitoring` from the laptop unless you use `scripts/push-monitoring-secrets.sh`.
- Rebuilds `.venv` on the server and restarts `worker53`.

First-time on VPS:

```bash
ssh -p 2053 worker@lovebali.lol
sudo bash /home/worker/worker53/scripts/setup-server.sh
```

Public edge: **Cloudflare Tunnel** (`cloudflared-worker53.service`) — see `deploy/CLOUDFLARE_TUNNEL.md`.

Verify:

```bash
curl -sS -o /dev/null -w '%{http_code}\n' https://worker53.lovebali.lol/health
```

## Optional: Docker on VPS

Same host directory; does not replace tunnel unless you plan a cutover:

```bash
ssh -p 2053 worker@lovebali.lol
cd /home/worker/worker53
sudo docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

Stop systemd app first to avoid port conflict on `8765`.

## Monitoring stack (VPS, localhost only)

One-time / when secrets change (Gentoo):

```bash
bash scripts/sync-monitoring-env.sh YOUR_NUMERIC_CHAT_ID   # token from _active/monitor/.env
bash scripts/push-monitoring-secrets.sh
ssh -p 2053 worker@lovebali.lol 'cd /home/worker/worker53 && bash scripts/deploy-vps-monitoring.sh'
```

After a **code-only** `prod` deploy via Actions, monitoring usually needs **no** extra steps unless scripts under `monitoring/` changed.

Grafana admin password: `~/.worker53-grafana-admin` on the VPS. See **`docs/MONITORING.md`**.

## Git branches

| Branch | Role |
|--------|------|
| `dev` | Integration; PR required (ruleset) |
| `prod` | Production; merge triggers Actions deploy |

After each **prod** release, sync **`dev`** with a PR **prod → dev** (ruleset blocks pushing merged history directly to `dev`).