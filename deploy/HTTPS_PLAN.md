# HTTPS for worker53 — why xray disconnects you, and the plan

## The wall (not a bug)

On lovebali, **port 443 belongs to xray** (home VPN / REALITY).  
Normal browser **https://** also hits **443**.

So public HTTPS for the site must reuse the **same front door** as the VPN landing page:

```
browser → VPS:443 → xray (SNI) → angie:4123 TLS → http://127.0.0.1:8765
```

That needs:

1. **Angie** — TLS vhost for `worker53.lovebali.lol` on `127.0.0.1:4123` (proxy to the app).
2. **xray** — `worker53.lovebali.lol` in REALITY **serverNames** so browsers reach Angie.

Changing **(2)** only applies after **`docker compose restart xray`** (or equivalent).  
That **drops VPN for a few seconds** → your home link + SSH through VPN can die → **this chat session drops**.  
That is why the agent must **not** restart xray while you are connected the same way.

**Angie reload** (`angie -s reload`) is much safer: port 80 / 4123 only, VPN usually stays up.

---

## What works where

| Approach | HTTPS | Russia w/o VPN | Touches xray restart |
|----------|-------|----------------|----------------------|
| Cloudflare Tunnel (proxied) | Yes | Often **no** (CF blocked) | No |
| HTTP on port 80 (A record) | No | Yes | No (angie reload only) |
| **Direct HTTPS on 443** (A record, grey) | Yes | Yes (if VPS IP reachable) | **Once** when applying SNI |
| Separate port e.g. **:8443** | Yes (ugly URL) | Maybe | **No** |

---

## Recommended: direct HTTPS on 443 (one maintenance minute)

**DNS (Cloudflare):** `worker53` → **A** `2.27.120.173`, **DNS only** (grey). Not Tunnel, not proxied.

**On disk today (already largely done):**

- Angie: port 80 → redirect to HTTPS for `worker53`; 4123 TLS + proxy to app.
- xray config file lists `worker53.lovebali.lol` in `serverNames`.

**If HTTPS already works** from the VPS (`curl -I https://worker53.lovebali.lol` → 200):  
you may **not** need another xray restart — only fix DNS on your resolver / use mobile data to test.

**If HTTPS fails** from outside after DNS is correct: xray is still running **old** in-memory config → **you** run the restart once from a **backup path** (see below).

### Maintenance window (you, not the agent)

1. Use **mobile data** or another network (not dependent on VPN).
2. `ssh -p 2053 worker@lovebali.lol` (or provider console).
3. Optional sanity: `sudo docker exec angie angie -t`
4. **One restart:**  
   `cd /opt/xray-vps-setup && sudo docker compose restart xray`
5. Wait ~10s, reconnect VPN, test **https://worker53.lovebali.lol**

Backups live under `/opt/xray-vps-setup/*.bak-*`.

---

## Agent rules (so we do not kick you offline again)

| Action | Agent OK? |
|--------|-----------|
| Edit `my_website`, `deploy.sh`, worker53 systemd | Yes |
| `cloudflared` install/stop | Yes |
| Angie **reload** after `-t` | Yes, with care |
| Angie **new** port-80 vhost | Yes (reload only) |
| Write xray **json on disk** | Yes |
| **`docker compose restart xray`** | **No** — you run in maintenance window |

---

## Fallback: HTTPS without touching xray again

If you refuse any xray restart forever:

- Publish **https://worker53.lovebali.lol:8443** (or another free high port).
- Angie (or Caddy) listens on **8443** with Let’s Encrypt; **only angie reload**.
- Open **8443** in the firewall.
- DNS stays **A** → VPS.

Downside: port in the URL unless you later do the one xray maintenance.

---

## Summary

- **Not viable:** Cloudflare-only HTTPS for Russia.
- **Not viable:** restarting xray from Cursor while you ride VPN.
- **Viable:** **A record (grey)** + **443 path** (already configured; maybe one **manual** xray restart left).
- **Updates to the site:** always `bash scripts/deploy.sh` — no xray.