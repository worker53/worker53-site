# CI/CD

## Branch model

| Branch | Purpose |
|--------|---------|
| `feature-*` | Development |
| `dev` | Integration |
| `prod` | Production deploy target |

## GitHub settings (manual)

1. **Default branch:** `dev`
2. **Branch protection — `prod`:**
   - Require pull request before merge
   - Require status checks: **CI** (`lint-and-test`, `docker`)
   - Restrict who can push
3. **Branch protection — `dev`:** require PR + CI (recommended)
4. **Environment `production`:**
   - Required reviewers (optional)
   - Secrets below

## GitHub Actions deploy failures

If **Deploy production** fails immediately, the repository is missing the secrets below (expected until you configure them). Application deploy from your machine still works:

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
| `DEPLOY_HEALTH_URL` | `https://worker53.lovebali.lol/` |

## Workflows

| File | Trigger | Action |
|------|---------|--------|
| `ci.yml` | PR to `dev`/`prod`, push `dev` | Compile, Docker build, Compose smoke |
| `deploy-prod.yml` | Push `prod` | `scripts/deploy.sh` + HTTP health |
| `deploy-preview.yml` | Push `feature-*` | Documents preview constraints |

## Rollback

1. Revert merge commit on `prod` and push, **or**
2. SSH: `cd /home/worker/worker53 && git checkout <sha>` (after git deployed on server), `sudo systemctl restart worker53`
3. Verify `DEPLOY_HEALTH_URL`

Today’s primary production path remains **systemd**; optional Docker migration: `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d` on the VPS after you accept a brief cutover.

## Feature previews (optional)

Requires Cloudflare **wildcard** DNS (`*.lovebali.lol`) or per-branch tunnel hostnames pointing to a ephemeral port. Cleanup: delete DNS / ingress when the branch is deleted (webhook not implemented — track in issue list).