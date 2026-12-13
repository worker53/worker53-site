# Nginx (Docker edge)

Used by `docker compose` on ports **8080** (HTTP) and **8443** (HTTPS).

## TLS in local / lab

Place a self-signed or dev cert in `certs/`:

- `fullchain.pem`
- `privkey.pem`

Without certs, HTTP on port 80 inside the container serves the app directly (mapped to host `8080`).

## Production on lovebali.lol

The VPS **does not** use this Nginx container for the public site by default:

| Path | Edge |
|------|------|
| **Current** | `cloudflared` → `127.0.0.1:8765` |
| **Russia / A record** | Host **Angie** on port 80 only (`scripts/apply-angie-worker53-http.sh`) |
| **443** | **xray REALITY** (home VPN) — do not repurpose without maintenance window |

See `deploy/VPN_STACK_DO_NOT_TOUCH.md` and `deploy/CLOUDFLARE_TUNNEL.md`.

Optional: enable compose profile `edge` with `docker-compose.prod.yml` for an extra localhost-only proxy.