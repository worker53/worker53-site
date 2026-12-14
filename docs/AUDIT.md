# Infrastructure audit (worker53 / `my_website`)

**Last updated:** 2026-12-14  
**VPS:** `lovebali.lol` (SSH **2053**, user `worker`)  
**Public site:** https://worker53.lovebali.lol · https://worker53.lovebali.lol/health  
**Source:** https://github.com/worker53/worker53-site

## Architecture overview

```mermaid
flowchart LR
  User[Browser]
  CF[Cloudflare edge]
  CFD[cloudflared on VPS]
  App[worker53 Python HTTP :8765]
  Angie[Angie :80 / :4123]
  Xray[xray :443 REALITY VPN]
  Mon[Docker monitoring profile]

  User --> CF --> CFD --> App
  User -.->|A record HTTP RU path| Angie --> App
  User -.->|VPN clients| Xray --> Angie
  Mon -.->|probe 127.0.0.1:8765| App
```

| Layer | Technology |
|-------|------------|
| Application | Single **Python 3.12** process — `http.server` SSR + JSON APIs |
| Frontend | Static HTML/CSS + optional `assets/js/live.js` (no bundler) |
| Data | JSON under `data/` (chat, caches, projects metadata) |
| Public HTTPS | **Cloudflare Tunnel** → `127.0.0.1:8765` |
| Alternate edge | Angie **:80** (optional); **:443** = **xray** home VPN — do not repurpose casually |
| Observability | Prometheus stack + Loki on VPS (localhost bindings); Telegram via Alertmanager |

**Co-located on VPS (other repos):** `kruzhok`, `mp3bezrabot`, `/opt/xray-vps-setup` (Angie + xray).

## Current state (as implemented)

| Area | Status |
|------|--------|
| Git / GitHub | **Live** — `dev` / `prod`, https://github.com/worker53/worker53-site |
| Dockerfile / Compose | **In repo** — profiles `stack` (app+Nginx) and `monitoring` |
| Production app runtime | **systemd** `worker53.service` on `127.0.0.1:8765` (not the Compose `app` container) |
| Nginx in repo | **Docker lab / `stack` profile**; production edge = tunnel + optional host Angie |
| `/health` | **Live** (public via tunnel) |
| CI | **Live** — `lint-and-test`, `docker` on PRs / `dev` push |
| CD | **Live** — merge to `prod` → Actions → `deploy.sh` + health check |
| Branch rules | **Live** — rulesets on `prod` and `dev`; `production` environment + reviewer |
| Monitoring on VPS | **Live** — Prometheus, Grafana, node-exporter, cAdvisor, blackbox |
| Logging on VPS | **Live** — Loki + Promtail (monitoring profile) |
| Alerting | **Live** — Telegram (monitor bot; `.env.monitoring` on VPS, not in git) |
| Ansible / k8s | **In repo** — playbooks and lab manifests; **not** applied to production migration |
| Automated tests | **CI smoke only** (compile, Docker/Compose); no pytest suite |
| systemd + cloudflared docs | **Live** (unchanged pattern) |
| VPN safety docs | **Live** — `deploy/VPN_STACK_DO_NOT_TOUCH.md` |

Day-to-day status checklist: **`docs/IMPLEMENTATION_STATUS.md`**.

## Build and dependencies

- **Dependencies:** Python **stdlib only** (no `requirements.txt`; `install-venv.sh` via `uv` or `venv`).
- **Build:** None for the app; Docker builds a slim runtime image for lab/CI.
- **Assets:** Large `.wav` files excluded from git / Docker context.

## Secrets and configuration

| Secret / config | Handling |
|-----------------|----------|
| `TUNNEL_TOKEN` / cloudflared cert | Server `.env` or `~/.cloudflared/` — **not in git** |
| Deploy / tunnel / app | `/home/worker/worker53/.env` — preserved on deploy (`DEPLOY_SKIP_LOCAL_ENV=1`) |
| Monitoring / Telegram | `/home/worker/worker53/.env.monitoring` — `scripts/push-monitoring-secrets.sh` |
| GitHub Actions | Repository secrets — `docs/CICD.md` |
| Chat `messages.json` | Preserved on deploy (excluded from tar sync) |

## Residual risks and open gaps

| Topic | Notes |
|-------|--------|
| **443 / direct browser HTTPS** | Still tied to xray REALITY; needs maintenance window to change — `deploy/HTTPS_PLAN.md` |
| **Russia / no VPN** | Cloudflare proxied tunnel often blocked; HTTP :80 Angie path documented |
| **Deploy model** | Tar over SSH + systemd restart (and CI wrapper), not immutable image digests on prod |
| **Feature preview envs** | Not automated — needs Cloudflare wildcard / tunnel ingress |
| **Host hardening** | Documented; Ansible `site.yml` not run as standard provision |
| **Backups** | Documented; no automated off-site backup job in this repo |
| **journald → Loki** | Container/Docker logs in Loki; not all host systemd units shipped to Loki |

**Resolved since baseline (2026-12-13):** no git for the site, no CI/CD, no `/health`, no centralized metrics/logs on VPS, no Telegram alerts, no branch protection.

## Baseline snapshot (2026-12-13, historical)

Before the DevOps upgrade, the site shipped only via `scripts/deploy.sh` to `/home/worker/worker53` with no GitHub repo, no Docker/CI/monitoring in tree, and no health endpoint. That baseline is superseded by the **Current state** table above; kept here only as a timeline reference.

## Operator actions outside this repo

- Cloudflare DNS and tunnel changes
- `sudo` on VPS for systemd, Angie snippets, Docker monitoring (already in use)
- Optional: off-site backups, Ansible provision on rebuild, kind/k8s lab exercises