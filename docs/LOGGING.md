# Logging (Grafana Loki)

Enabled with the **monitoring** Compose profile:

```bash
docker compose --profile monitoring up -d loki promtail
```

## Sources

| Source | Collector |
|--------|-----------|
| Docker container logs | Promtail `docker_sd` |
| Nginx access/error | Promtail tail under shared `nginx_logs` volume |

## Retention

`logging/loki/loki.yml` sets **168h** (7 days) retention via compactor.

## Production host logs (today)

- `worker53`: `journalctl -u worker53 -f`
- `cloudflared-worker53`: `journalctl -u cloudflared-worker53 -f`
- Angie/xray: `docker logs` in `/opt/xray-vps-setup` — read-only for operators

Rotate journald per distro defaults (`/etc/systemd/journald.conf`).