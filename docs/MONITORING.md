# Monitoring and alerting

## Docker profile

**Full stack (app in Docker):**

```bash
docker compose --profile monitoring up -d
```

**VPS — app on systemd, metrics in Docker:**

```bash
cd /home/worker/worker53
bash scripts/deploy-vps-monitoring.sh
```

Uses `docker-compose.vps-monitoring.yml`: Prometheus and blackbox on **host network** so probes can reach `http://127.0.0.1:8765/health` (systemd app).

| Service | URL (localhost) |
|---------|-----------------|
| Grafana | http://127.0.0.1:3000 (admin / `GRAFANA_ADMIN_PASSWORD`) |
| Prometheus | http://127.0.0.1:9090 |
| Alertmanager | http://127.0.0.1:9093 |

## What is monitored

- **Node Exporter** — CPU, memory, disk, network
- **cAdvisor** — container CPU/memory
- **Blackbox** — HTTP GET `/health` (target `127.0.0.1:8765` on VPS)

## Alerts (`monitoring/prometheus/alerts.yml`)

| Alert | Condition |
|-------|-----------|
| `Worker53Down` | Health probe fails 2m |
| `NodeHighCPU` | CPU > 90% for 10m |
| `NodeLowDisk` | Root FS < 10% free 15m |

**Telegram** (live): template `monitoring/alertmanager/alertmanager.yml.template` → `alertmanager.runtime.yml`, secrets in `.env.monitoring`. See below.

## Production recommendation

Run the monitoring profile on the VPS bound to **127.0.0.1** only and reach Grafana via SSH tunnel:

```bash
ssh -p 2053 -L 3000:127.0.0.1:3000 worker@lovebali.lol
```

Do not expose Prometheus/Grafana on the public Internet without authentication and TLS.

## Telegram alerts (Alertmanager)

On the VPS, create `.env.monitoring` (gitignored) with the monitor bot token and your numeric chat id:

```bash
# From Gentoo (repo root) — once, or when token/chat id changes
bash scripts/sync-monitoring-env.sh YOUR_NUMERIC_CHAT_ID
DEPLOY_SKIP_LOCAL_ENV=1 bash scripts/deploy.sh
bash scripts/push-monitoring-secrets.sh
ssh -p 2053 worker@lovebali.lol 'cd /home/worker/worker53 && bash scripts/deploy-vps-monitoring.sh'
```

`deploy-vps-monitoring.sh` renders `alertmanager.runtime.yml` from the template (secrets stay off git).