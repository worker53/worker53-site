# Phase 1 — Infrastructure audit (worker53 / `my_website`)

**Date:** 2026-12-13  
**VPS:** `lovebali.lol` (SSH port **2053**, user `worker`)  
**Public site:** https://worker53.lovebali.lol (verified HTTP **200**)

## Architecture overview

```mermaid
flowchart LR
  User[Browser]
  CF[Cloudflare edge]
  CFD[cloudflared on VPS]
  App[worker53 Python HTTP :8765]
  Angie[Angie :80 / :4123]
  Xray[xray :443 REALITY VPN]

  User --> CF --> CFD --> App
  User -.->|A record HTTP RU path| Angie --> App
  User -.->|VPN clients| Xray --> Angie
```

| Layer | Technology |
|-------|------------|
| Application | Single **Python 3.12** process — `http.server` SSR + JSON APIs |
| Frontend | Static HTML/CSS + optional `assets/js/live.js` (no bundler) |
| Backend | Same process (`server.py`); no separate API service |
| Data | JSON files under `data/` (chat, caches, projects metadata) |
| Peer integrations | GitHub API, optional `systemctl` status for `mp3bezrabot` / `kruzhok` |
| Public HTTPS (today) | **Cloudflare Tunnel** → `127.0.0.1:8765` |
| Alternate edge | Angie **port 80** snippet; **443** reserved for **xray** home VPN |

**Related services on VPS (same host, separate repos):** `kruzhok.service`, `mp3bezrabot.service`, Docker stacks under `/opt/xray-vps-setup` (Angie + xray).

## Repository state (before DevOps upgrade)

| Item | Status |
|------|--------|
| Git repository | **Missing** locally (deploy via `scripts/deploy.sh` tar+rsync) |
| Dockerfile / Compose | **Missing** |
| Nginx in repo | **Missing** (host uses Angie for optional HTTP) |
| GitHub Actions | **Missing** |
| Prometheus / Grafana / Loki | **Missing** |
| Ansible | **Missing** |
| Kubernetes manifests | **Missing** |
| Automated tests | **Missing** |
| `/health` endpoint | **Missing** (added in Phase 2) |
| systemd unit + cloudflared docs | **Implemented** |
| `.env.example` + deploy scripts | **Implemented** |
| VPN safety documentation | **Implemented** |

## Build and dependencies

- **Dependencies:** Python **stdlib only** (no `requirements.txt`; `install-venv.sh` creates empty venv via `uv` or `venv`).
- **Build:** None; run `python server.py` or systemd `ExecStart`.
- **Assets:** Large demo `.wav` files excluded from Docker context / git via `.gitignore`.

## Secrets and configuration

| Secret / config | Handling |
|-----------------|----------|
| `TUNNEL_TOKEN` / cloudflared cert | Server `.env` or `~/.cloudflared/` — **not in git** |
| Cloudflare credentials | External (dashboard / CLI login) |
| Chat `messages.json` | Preserved on deploy (excluded from tar sync) |

## CI/CD and branching (target)

| Item | Status |
|------|--------|
| `feature-*` → `dev` → `prod` | **Documented**; branches to be created on GitHub |
| PR CI | **Added** in `.github/workflows/ci.yml` |
| Deploy on `prod` merge | **Added** (uses existing `deploy.sh` + secrets) |
| Feature preview subdomains | **Partial** — requires Cloudflare wildcard / tunnel ingress (documented only) |

## Monitoring and logging (production host)

| Item | Status |
|------|--------|
| Host metrics | **Not deployed** (Docker monitoring profile added for lab/VPS optional) |
| Centralized logs | **journald** + container logs for xray/angie; **no Loki** on prod yet |
| Uptime check | External curl / manual |

## Problems and risks

1. **No version control for the site** — drift between laptop and `/home/worker/worker53`.
2. **Deploy is imperative** — tar over SSH, not declarative image digests.
3. **443 contention** — cannot add naive Nginx on 443 without coordinating **xray** maintenance (`deploy/VPN_STACK_DO_NOT_TOUCH.md`).
4. **No health URL** for monitors (fixed with `/health`).
5. **`gh` keyring token invalid** on dev machine — SSH git to GitHub still works.
6. **Russian users** — Cloudflare proxied tunnel often blocked; HTTP :80 path documented.

## External / manual access required

- Cloudflare DNS and tunnel administration
- One-time `sudo` for systemd / Angie snippets on VPS
- GitHub repository settings (branch protection, environments, secrets)
- Optional: Alertmanager webhook / email credentials

---

## Post-upgrade snapshot (2026-12-14)

Historical “before” tables above describe the pre-DevOps baseline. **Current state:**

| Item | Status |
|------|--------|
| Git | https://github.com/worker53/worker53-site (`dev` / `prod`) |
| Deploy | Actions on `prod` merge + manual `scripts/deploy.sh` |
| `/health` | Public via tunnel |
| Monitoring | Prometheus/Grafana/Loki on VPS (`--profile monitoring`, localhost) |
| Alerts | Telegram via Alertmanager + `.env.monitoring` |
| Branch rules | Rulesets on `prod` and `dev` |

Remaining gaps: feature preview subdomains, optional direct HTTPS on :443 (xray window), Ansible applied on host, off-site backups. See `docs/IMPLEMENTATION_STATUS.md`.