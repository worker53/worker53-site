# Deployment (VPS only)

All production runtime lives on **lovebali.lol**. The Gentoo workstation is for editing and `git push` only — **no Docker or app install required locally**.

## Application (systemd — production default)

From your dev machine (or CI):

```bash
cd my_website
DEPLOY_SKIP_LOCAL_ENV=1 bash scripts/deploy.sh
```

- Syncs the tree to `/home/worker/worker53` (preserves server `.env`, chat log, caches).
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

```bash
ssh -p 2053 worker@lovebali.lol
cd /home/worker/worker53
bash scripts/deploy-vps-monitoring.sh
```

On first run, the script writes a random admin password to `~/.worker53-grafana-admin` on the VPS (user **admin**).

Access Grafana via SSH tunnel — `docs/MONITORING.md`.

## Git branches

| Branch | Role |
|--------|------|
| `dev` | Integration |
| `prod` | Triggers GitHub Actions deploy when secrets are configured |

Manual deploy does not require merging to `prod`; CI does when secrets exist.