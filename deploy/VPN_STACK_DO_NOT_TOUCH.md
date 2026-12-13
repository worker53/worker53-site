# Do not modify Angie / xray for this site

On lovebali.lol, `/opt/xray-vps-setup` (Angie + xray Docker containers) is the **home VPN**. Internet for the household depends on it.

**Never** for worker53:

- edit `angie.conf` or reload/restart the `angie` container
- edit `xray/config.json` or reload/restart the `xray` container

The worker53 app is a separate **systemd** service on `127.0.0.1:8765` only.

Public HTTPS via the same 443/REALITY path would require touching that stack — we intentionally do **not** do that.

Reach the deployed site without VPN changes:

- **Public HTTPS:** **Cloudflare Tunnel** — see `deploy/CLOUDFLARE_TUNNEL.md` (recommended)
- **SSH tunnel:** `ssh -p 2053 -L 8765:127.0.0.1:8765 worker@lovebali.lol` then open http://127.0.0.1:8765/
- **Home LAN:** run locally with `python3 server.py` as before

If config files were ever changed for a website experiment, restore from backups under `/opt/xray-vps-setup/*.bak-*` and let Angie/xray pick up changes only when **you** choose to reload them during a maintenance window.