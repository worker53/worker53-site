# Site updates

Every change to this website is logged here with date and time (local).

---

## 2026-12-13 15:20 MSK

**DevOps repo + production deploy**

- Open source: [github.com/worker53/worker53-site](https://github.com/worker53/worker53-site) (`dev` / `prod`)
- `GET /health` for uptime checks
- Docker Compose profiles: `stack` (full app) vs `monitoring` (Prometheus, Grafana, Loki on VPS localhost)
- Deploy: `DEPLOY_SKIP_LOCAL_ENV=1 bash scripts/deploy.sh` — Gentoo is edit/push only; runtime stays on lovebali

---

## 2026-12-11 13:30 MSK

**Live chat + live bot badges (progressive enhancement)**

- `GET /api/chat?since=N` and `POST /api/chat` (JSON) — guest chat updates without full page reload
- `GET /api/live-status` — refreshes **live** section online/offline badges (~45s)
- `assets/js/live.js` — chat poll ~4s, form submit via `fetch` (classic `POST /chat` still works without JS)
- CSP: `script-src 'self'`, `connect-src 'self'`; live project cards get `data-status-unit` for DOM updates

---

## 2026-11-28 20:05 MSK

**Cloudflare Tunnel (no VPN)**

- `install-cloudflared.sh`, `setup-cloudflared.sh`, `cloudflared-worker53.service`, `deploy/CLOUDFLARE_TUNNEL.md`
- `TUNNEL_TOKEN` + `TRUST_PROXY=1` in `.env`; `CF-Connecting-IP` for chat limits
- `cloudflared` installed on VPS; connector starts after dashboard token + `setup-cloudflared.sh`

---

## 2026-11-28 20:00 MSK

**VPN stack off limits**

- Reverted experimental Angie/xray edits on VPS; docs no longer route the site through VPN containers
- Removed `angie-worker53.snippet`; added `deploy/VPN_STACK_DO_NOT_TOUCH.md`
- lovebali deploy = systemd on `127.0.0.1:8765` only (SSH tunnel / future tunnel for public access)

---

## 2026-11-28 19:45 MSK

**worker53 brand + lovebali deploy path**

- Renamed **locus** → **worker53** (UI, cookies, titles, seed chat)
- `HOST` / `PORT` / `TRUST_PROXY` from environment; `Secure` cookies + `X-Forwarded-For` when proxied
- Added `scripts/deploy.sh`, `setup-server.sh`, `install-venv.sh`, `deploy/worker53.service`, `README.md`
- GitHub link in intro

---

## 2026-11-28 17:00 MSK

**Live vs archive**

- `projects.json` split into `live` (mp3bezrabot, kruzhok) and `archive` (everything else)
- Nav + mobile dock: `live` / `archive` / `stats`; section ledes explain uptime expectations
- No hostnames in copy; Telegram links show as `@handle`
- Live cards get a subtle accent rail; archive is visually quieter

---

## 2026-11-28 16:40 MSK

**Projects catalog — real builds**

- Replaced placeholder `data/projects.json` with all active `_active/` bots and tools
- Added SVG thumbs under `assets/projects/` for each entry
- Public Telegram links on every bot card
- Intro lede + meta description mention the bot lineup

---

## 2026-11-14 18:27:35 MSK

**Mobile layout**

- Phone shell: bottom dock (`main` / `chat` / `music` / `proj` / `stats`) — CSS `:target` panels, still no JS
- Chat slides in as a full panel on `#chat`; music bar expands on `#music`
- Touch-friendly controls, safe-area padding, 16px inputs (no iOS zoom), lighter CRT on small screens
- Desktop sticky chat + music bar unchanged

---

## 2026-11-14 17:25:00 MSK

**LAN debug notes**

- Confirmed: no host firewall blocking INPUT; server on `0.0.0.0:8765`; SSID `yellowtable`; IP `192.168.1.195`
- Added `lan-debug.txt` with phone/router checks (AP isolation is the likely remaining cause)

---

## 2026-11-14 17:02:58 MSK

**Restart helper**

- Added `restart.txt` with copy-paste commands to kill all site processes (pkill + fuser on 8765) and launch `server.py`

---

## 2026-11-14 16:52:22 MSK

**LAN bind**

- Server listens on `0.0.0.0:8765` (was `127.0.0.1` only) so other devices on the network can connect

---

## 2026-11-14 16:19:52 MSK

**Terminal single-page shell**

- Front page is the whole site: sticky vertical chat pane + sticky horizontal music bar
- Nav is only `projects` / `stats` — plain `#` anchors that scroll the main column
- Projects + stats render below the intro on the same page
- Guest identity: server assigns `adjective-noun` via HttpOnly cookie; `regen` form POSTs `/rename`
- Chat compose is message-only (no name field); still zero client JS
- Look: phosphor/terminal mono, CRT scan veil, blinking cursor on brand
- Old `/chat.html` etc. redirect into `/#…` anchors

---

## 2026-11-14 16:05:40 MSK

**Data-driven projects & music + chat rate limit**

- Projects rendered from `data/projects.json` via `{{PROJECTS}}` (picture, name, link, description)
- Added SVG thumbs: `assets/projects/{alpha,beta,gamma}.svg`
- Music page scans `assets/music/` for audio; titles/artists from `data/music.json` via `{{TRACKS}}`
- Chat: per-IP rate limit (min ~8s between posts, max 6/min); `?slow=1` shows a warning
- Server also SSR-fills `/projects.html` and `/music.html`

---

## 2026-11-14 16:01:46 MSK

**Working chat, cached API stats, demo audio**

- Added `server.py` (stdlib only): serves static files, SSR chat/stats, no client JS
- Chat: POST `/chat` → JSON store `data/messages.json` → 303 redirect → HTML log
- Stats: Open-Meteo (Moscow temp), Open Notify (people in space + ISS lat/lon), local uptime + chat count; cache ~10 min in `data/stats_cache.json`
- Music: generates original WAV demo tones (`assets/music/track-one.wav`, `track-two.wav`) — not ripped tracks; legality note kept
- Templates use `{{CHAT_LOG}}` / `{{STATS}}` markers filled by the server
- Smoke-tested: chat POST 303, stats live values, WAV 200 — run with `python3 server.py` → http://127.0.0.1:8765/

---

## 2026-11-14 15:57:09 MSK

**Post-scaffold check + small polish**

- Served locally; all pages and `css/site.css` return 200; zero `<script>` tags
- Confirmed CSS applies (ink background, display fonts); nav `aria-current` correct per page
- Mobile (390×844): no horizontal overflow on home/stats
- Chat form: `GET` → `chat.html` so static hosting does not 405 (POST later with a backend)
- CSS: added `rise` / `ink-in` entrance motions; respect `prefers-reduced-motion`
- Expected: placeholder MP3s 404 until files land in `assets/music/`

---

## 2026-11-14 15:52:35 MSK

**Foundation scaffold**

- Added static multipage shell (no JavaScript): `index.html`, `projects.html`, `chat.html`, `music.html`, `stats.html`
- Added shared stylesheet `css/site.css` (minimal ink/teal look, CSS-only hero motion, native form/audio)
- Placeholder content for projects, chat log/form, audio tracks, and stats
- Asset dirs: `assets/music/`, `assets/projects/`
- Brand placeholder: **locus** (rename anytime)
- Documented music hosting legality on `music.html` (personal downloads ≠ redistribution rights)
- Created this changelog (`updates.md`)
