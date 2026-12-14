# DevOps implementation status

| Phase | Status | Notes |
|-------|--------|--------|
| 1 Audit | Done | `docs/AUDIT.md` |
| 2 Containerization | Done | `Dockerfile`, Compose profiles `stack` / `monitoring` |
| 3 Web / Nginx | Done | Docker Nginx for `stack`; prod edge = Cloudflare Tunnel + optional Angie :80 |
| 4 CI/CD | Done | `.github/workflows/*`, secrets documented in `docs/CICD.md` |
| 5 Monitoring | **Live on VPS** | `probe_success=1` for `http://127.0.0.1:8765/health`; UIs on localhost only |
| 6 Logging | Done on VPS | Loki + Promtail in monitoring profile |
| 7 Security | Documented | `docs/SECURITY.md`, dependency review in CI |
| 8 Ansible | Done | `ansible/playbooks/` — run from operator workstation |
| 9 Kubernetes lab | Done | `k8s/` — not production |
| 10 Documentation | Done | `README.md` + `docs/*` |

## Production (lovebali) live components

| Component | How |
|-----------|-----|
| Application | `worker53.service` → `127.0.0.1:8765` |
| Public HTTPS | `cloudflared-worker53.service` |
| Metrics/logs | Docker `--profile monitoring` (no public ports) |

## Operator actions still manual

- After each **prod** release, sync **dev** via PR `prod` → `dev` (rulesets block direct push to `dev`)
- Optional feature-branch preview DNS (`docs/CICD.md`)
- Optional: Ansible `site.yml` on next VPS rebuild
- Optional: off-site backups for chat log and server env files