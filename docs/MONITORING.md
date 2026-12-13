# Monitoring and alerting

## Docker profile

**Full stack (app in Docker):**

```bash
docker compose --profile monitoring up -d
```

**VPS — app on systemd, metrics in Docker:**

```bash
cd /home/worker/worker53
GRAFANA_ADMIN_PASSWORD='<strong>' bash scripts/deploy-vps-monitoring.sh
```

Uses `docker-compose.vps-monitoring.yml` so blackbox probes `host.docker.internal:8765`.

| Service | URL (localhost) |
|---------|-----------------|
| Grafana | http://127.0.0.1:3000 (admin / `GRAFANA_ADMIN_PASSWORD`) |
| Prometheus | http://127.0.0.1:9090 |
| Alertmanager | http://127.0.0.1:9093 |

## What is monitored

- **Node Exporter** — CPU, memory, disk, network
- **cAdvisor** — container CPU/memory
- **Blackbox** — HTTP GET `http://app:8765/health`

## Alerts (`monitoring/prometheus/alerts.yml`)

| Alert | Condition |
|-------|-----------|
| `Worker53Down` | Health probe fails 2m |
| `NodeHighCPU` | CPU > 90% for 10m |
| `NodeLowDisk` | Root FS < 10% free 15m |

Configure receivers in `monitoring/alertmanager/alertmanager.yml` (webhook, email, Telegram — add in production).

## Production recommendation

Run the monitoring profile on the VPS bound to **127.0.0.1** only and reach Grafana via SSH tunnel:

```bash
ssh -p 2053 -L 3000:127.0.0.1:3000 worker@lovebali.lol
```

Do not expose Prometheus/Grafana on the public Internet without authentication and TLS.