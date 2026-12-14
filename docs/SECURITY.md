# Security

## SSH

- Use **key-based** auth; disable password login when policy allows (`PasswordAuthentication no`).
- Non-standard SSH port **2053** is already in use on lovebali — keep it in firewall rules.
- Prefer `AllowUsers worker` and `PermitRootLogin no` in `sshd_config` (change via maintenance window).

## Firewall

- Default **deny incoming**; allow **2053/tcp** (SSH), and only what you intentionally publish.
- **Do not** expose `8765` publicly — app binds `127.0.0.1` in production.
- Docker monitoring stack binds **127.0.0.1** only in `docker-compose.yml`.

## TLS

| Surface | Renewal |
|---------|---------|
| Cloudflare Tunnel | Managed by Cloudflare |
| Direct HTTPS via Angie/xray | Manual / cert files under VPN stack — maintenance window required |
| Docker Nginx lab | Place certs in `nginx/certs/` or use HTTP on `:8080` |

## Secrets

- Never commit `.env`, `.env.monitoring`, tunnel tokens, or `deploy/cloudflared/config.yml`.
- GitHub Actions deploy secrets listed in `docs/CICD.md` (repository settings only).
- File mode **600** for `.env` and `.env.monitoring` on server; `alertmanager.runtime.yml` is **644** (readable by container user, contains bot token — VPS-local only).

## Application

- CSP and rate limits are set in `server.py`.
- Containers run as UID **1000** (`Dockerfile`).
- CI: syntax check + Docker smoke tests (stdlib app — minimal dependency surface).

## Backups

| Data | Location | Restore |
|------|----------|---------|
| Chat log | `data/messages.json` on VPS | Copy from backup; excluded from deploy tar |
| Uptime stamp | `data/started_at` | Same |
| Site tree | `/home/worker/worker53` | `git checkout` + `scripts/deploy.sh` or Ansible sync |
| VPN stack | `/opt/xray-vps-setup` | **Off limits** — restore from `*.bak-*` only during your window |

Document backup schedule in your own ops notes; this repo does not automate off-site backups yet.