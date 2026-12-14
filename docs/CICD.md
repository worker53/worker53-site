# CI/CD

## Branch model

| Branch | Purpose |
|--------|---------|
| `feature-*` | Development |
| `dev` | Integration |
| `prod` | Production deploy target |

## GitHub settings

Configured on **worker53/worker53-site** (update here if you fork or recreate the repo):

1. **Default branch:** `dev`
2. **Rulesets — `prod` and `dev`:** PR required, status checks **`lint-and-test`** and **`docker`** (workflow **CI**)
3. **Environment `production`:** required reviewer before deploy; deployment branches limited to **`prod`**
4. **Repository Actions secrets** — see table below

Manual deploy fallback (secrets missing or emergency):

```bash
DEPLOY_SKIP_LOCAL_ENV=1 bash scripts/deploy.sh
```

## Secrets (`Settings → Secrets and variables → Actions`)

| Secret | Example |
|--------|---------|
| `DEPLOY_SSH_KEY` | Private key for `worker@lovebali.lol` |
| `DEPLOY_HOST` | `lovebali.lol` |
| `DEPLOY_SSH_PORT` | `2053` |
| `DEPLOY_USER` | `worker` |
| `DEPLOY_DEST` | `/home/worker/worker53` |
| `DEPLOY_HEALTH_URL` | `https://worker53.lovebali.lol/health` |

Monitoring secrets (`.env.monitoring`) are **not** in GitHub — push with `scripts/push-monitoring-secrets.sh` after token/chat id changes.

## Workflows

| File | Trigger | Action |
|------|---------|--------|
| `ci.yml` | PR to `dev`/`prod`, push `dev` | Compile, Docker build, Compose smoke |
| `deploy-prod.yml` | Push `prod` | `scripts/deploy.sh` + HTTP health |
| `deploy-preview.yml` | Push `feature-*` | Documents preview constraints |

## Rollback

1. Revert merge commit on `prod` and push, **or**
2. SSH: re-run `DEPLOY_SKIP_LOCAL_ENV=1 bash scripts/deploy.sh` from a known-good tag/commit, or restore `/home/worker/worker53` from backup
3. Verify `DEPLOY_HEALTH_URL`

Today’s primary production path remains **systemd**; optional Docker migration: `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d` on the VPS after you accept a brief cutover.

## Feature previews (optional)

Requires Cloudflare **wildcard** DNS (`*.lovebali.lol`) or per-branch tunnel hostnames pointing to a ephemeral port. Cleanup: delete DNS / ingress when the branch is deleted (webhook not implemented — track in issue list).