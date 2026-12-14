# worker53 — personal site & DevOps reference

Terminal-style personal site: live Telegram bots, archive, guest chat, music, cached stats. **SSR-first** — works without JavaScript; optional `assets/js/live.js` for live chat and bot badges.

| | |
|---|---|
| **Live** | https://worker53.lovebali.lol |
| **GitHub** | https://github.com/worker53/worker53-site |
| **Status** | `docs/IMPLEMENTATION_STATUS.md` |
| **More bots** | https://github.com/worker53 |

## Architecture

```mermaid
flowchart TB
  subgraph client [Clients]
    B[Browser]
  end
  subgraph edge [Edge - production]
    T[Cloudflare Tunnel]
    A[Angie :80 optional]
  end
  subgraph app [Application]
    W[worker53 server.py :8765]
    D[(data/*.json)]
  end
  B --> T --> W
  B -.-> A --> W
  W --> D
```

**Stack:** Python 3.12 stdlib HTTP server, static HTML/CSS/JS, JSON file storage. No separate frontend build.

See **`docs/AUDIT.md`** for the full infrastructure audit.

## Repository structure

| Path | Purpose |
|------|---------|
| `server.py` | Application |
| `deploy/` | systemd units, Cloudflare, VPN safety docs |
| `scripts/` | Deploy and server setup |
| `docker-compose.yml` | App + Nginx (+ monitoring profile) |
| `nginx/` | Reverse proxy for Docker |
| `monitoring/` | Prometheus, Grafana, Alertmanager, blackbox |
| `logging/` | Loki + Promtail |
| `ansible/` | VPS provisioning playbooks |
| `k8s/` | Local kind/k3d lab only |
| `docs/` | Index in `docs/README.md` |

## Local development

Optional — **production runs only on the VPS**. On a dev machine you may use Python or Docker; nothing needs to be installed on Gentoo for deploy.

```bash
cd my_website
cp .env.example .env   # adjust for local; PROJECT_STATUS_ENABLED=0 if no systemd
python3 server.py
# or
bash restart.txt
```

Health: http://127.0.0.1:8765/health

## Production workflow

1. Change on **`dev`** (or `feature-*`) → PR into **`dev`** → PR **`dev` → `prod`**
2. Approve **production** deployment in GitHub Actions if prompted
3. Verify https://worker53.lovebali.lol/health

Emergency / manual sync: `DEPLOY_SKIP_LOCAL_ENV=1 bash scripts/deploy.sh` — **`docs/DEPLOYMENT.md`**

## Docker

```bash
cp .env.example .env
docker compose --profile stack up -d --build
curl -sS http://127.0.0.1:8080/health
```

Monitoring + logging:

```bash
GRAFANA_ADMIN_PASSWORD=changeme docker compose --profile monitoring up -d
```

Production overlay (localhost bind):

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

## First-time VPS setup

VPN stack (`/opt/xray-vps-setup`) is **off limits** — see `deploy/VPN_STACK_DO_NOT_TOUCH.md`.

```bash
ssh -p 2053 worker@lovebali.lol
sudo bash /home/worker/worker53/scripts/setup-server.sh
sudo bash /home/worker/worker53/scripts/setup-cloudflared-cli.sh
```

Server `.env` from `.env.example` (never commit). Public HTTPS: **`deploy/CLOUDFLARE_TUNNEL.md`**.

## CI/CD

Branch flow: `feature-*` → `dev` → `prod`.  
Details: **`docs/CICD.md`**, workflows under `.github/workflows/`.

## Monitoring, logging, security

- **`docs/MONITORING.md`** — Prometheus, Grafana, alerts
- **`docs/LOGGING.md`** — Loki/Promtail
- **`docs/SECURITY.md`** — SSH, firewall, TLS, backups

## Ansible

```bash
cd ansible
ansible-galaxy collection install -r requirements.yml
ansible-playbook playbooks/site.yml   # provision
ansible-playbook playbooks/deploy.yml # sync tree + restart
```

## Kubernetes lab

Not used in production. See **`k8s/README.md`**.

## Configuration

| Variable | Purpose |
|----------|---------|
| `HOST` / `PORT` | Bind address (default `127.0.0.1:8765`) |
| `TRUST_PROXY` | `1` behind Cloudflare Tunnel / proxy |
| `TUNNEL_TOKEN` | Cloudflare connector (server only) |
| `USAGE_STATS_MP3BEZRABOT` | Path to bot usage JSON on VPS |
| `PROJECT_STATUS_ENABLED` | `systemctl` status dots (off in Docker) |
| `GITHUB_USER` | GitHub links on project cards |

## Troubleshooting

| Symptom | Check |
|---------|-------|
| 502 from Cloudflare | `sudo systemctl status worker53 cloudflared-worker53` |
| Site OK on VPS, bad outside | DNS (tunnel vs A record), RU HTTP path in `deploy/CLOUDFLARE_TUNNEL.md` |
| Deploy OK, old content | `sudo systemctl restart worker53` |
| Docker health fails | `docker compose logs app`, `curl localhost:8765/health` |

For VPN or 443 issues, read `deploy/HTTPS_PLAN.md` before restarting **xray**.