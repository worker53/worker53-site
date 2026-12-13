#!/usr/bin/env python3
"""
worker53 — terminal shell site (SSR first, optional live.js).

Single-page terminal shell: sticky chat + music, scrollable projects/stats.
Guest names are assigned via cookie; regen is a plain form POST.
Works without JavaScript; live chat + live bot badges when live.js is enabled.
"""

from __future__ import annotations

import html
import json
import math
import mimetypes
import os
import random
import re
import shutil
import struct
import subprocess
import threading
import time
import wave
from collections import defaultdict, deque
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.error import URLError
from urllib.parse import parse_qs, quote, urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
MESSAGES_PATH = DATA / "messages.json"
STATS_CACHE_PATH = DATA / "stats_cache.json"
PROJECT_STATUS_CACHE_PATH = DATA / "project_status_cache.json"
STARTED_PATH = DATA / "started_at"
PROJECTS_PATH = DATA / "projects.json"
MUSIC_META_PATH = DATA / "music.json"
MUSIC_DIR = ROOT / "assets" / "music"
PROJECTS_DIR = ROOT / "assets" / "projects"

def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8765"))
TRUST_PROXY = _env_bool("TRUST_PROXY")
MUSIC_GEO_HIDE_RU = _env_bool("MUSIC_GEO_HIDE_RU", default=True)
GEO_IP_LOOKUP = _env_bool("GEO_IP_LOOKUP", default=True)
GEO_IP_CACHE_SEC = int(os.environ.get("GEO_IP_CACHE_SEC", "86400"))
GITHUB_USER = os.environ.get("GITHUB_USER", "worker53").strip("/") or "worker53"
STATS_TTL_SEC = 600
PROJECT_STATUS_TTL_SEC = int(os.environ.get("PROJECT_STATUS_TTL_SEC", "120"))
PROJECT_STATUS_ENABLED = _env_bool("PROJECT_STATUS_ENABLED", default=True)
_DEFAULT_STATUS_UNITS: dict[str, str] = {
    "mp3bezrabot": "mp3bezrabot.service",
    "kruzhok": "kruzhok.service",
}
_PROJECT_DIR_ALIASES: dict[str, str] = {
    "hot tickets": "hot_tickets",
    "vocal minority": "vocal_minority",
}
_CODE_SKIP_DIR_NAMES = frozenset(
    {".venv", "node_modules", "__pycache__", ".git", "dist", "build", ".mypy_cache", ".pytest_cache"}
)
_CODE_LINE_EXTS = frozenset(
    {".py", ".html", ".css", ".js", ".ts", ".tsx", ".sh", ".json", ".md", ".yml", ".yaml", ".toml"}
)
MAX_MESSAGES = 200
MAX_NAME = 40
MAX_MESSAGE = 500
CHAT_MIN_INTERVAL_SEC = 8.0
CHAT_MAX_PER_MINUTE = 6
RENAME_MIN_INTERVAL_SEC = 3.0
RENAME_MAX_PER_MINUTE = 12
GET_MAX_PER_MINUTE = 150
_STATIC_PUBLIC_ROOTS: tuple[Path, ...] = ()
_CSP_HTML = (
    "default-src 'none'; "
    "style-src 'self'; "
    "script-src 'self'; "
    "connect-src 'self'; "
    "img-src 'self' data:; "
    "media-src 'self'; "
    "frame-src https://w.soundcloud.com; "
    "form-action 'self'; "
    "base-uri 'none'; "
    "frame-ancestors 'none'"
)
COOKIE_NAME = "worker53_name"
COOKIE_MAX_AGE = 60 * 60 * 24 * 365
AUDIO_EXTS = {".wav", ".mp3", ".ogg", ".flac", ".m4a"}
NAME_RE = re.compile(r"^[a-z]+-[a-z]+$")

# Terminal-ish callsigns — adjective-noun, assigned and lived with.
_ADJ = (
    "ash", "dim", "raw", "odd", "keen", "null", "volt", "cold", "mute", "loud",
    "slim", "bold", "fast", "slow", "dark", "pale", "iron", "soft", "wild", "calm",
    "neon", "dust", "haze", "glitch", "quiet", "brisk", "faint", "sharp", "blunt",
    "hollow", "solid", "amber", "olive", "slate", "copper", "latent", "remote",
)
_NOUN = (
    "kite", "moss", "byte", "pipe", "node", "fox", "disk", "spark", "wave", "core",
    "latch", "relay", "signal", "ember", "frost", "glyph", "pixel", "cache", "ridge",
    "orbit", "prism", "vault", "drift", "pulse", "codec", "frame", "stack", "trace",
    "anchor", "beacon", "cipher", "mirror", "shadow", "vector", "quartz", "nexus",
)

_stats_lock = threading.Lock()
_status_lock = threading.Lock()
_msg_lock = threading.Lock()
_rate_lock = threading.Lock()
_geo_lock = threading.Lock()
_action_hits: dict[str, deque[float]] = defaultdict(deque)
_geo_cache: dict[str, tuple[str, float]] = {}


def _init_static_roots() -> None:
    global _STATIC_PUBLIC_ROOTS
    _STATIC_PUBLIC_ROOTS = (
        (ROOT / "css").resolve(),
        (ROOT / "assets").resolve(),
    )


def resolve_public_static(url_path: str) -> Path | None:
    """Whitelist files only under css/ and assets/ (no dotfiles, no dirs)."""
    if not url_path.startswith("/"):
        return None
    rel = url_path[1:].split("?", 1)[0].split("#", 1)[0]
    if not rel or rel.endswith("/"):
        return None
    if "\\" in rel or rel.startswith(".") or "//" in rel:
        return None
    parts = rel.split("/")
    if any(not p or p in (".", "..") or p.startswith(".") for p in parts):
        return None
    try:
        candidate = (ROOT / rel).resolve()
        root = ROOT.resolve()
        if not candidate.is_relative_to(root):
            return None
    except (OSError, ValueError):
        return None
    if not candidate.is_file():
        return None
    if not _STATIC_PUBLIC_ROOTS:
        _init_static_roots()
    if not any(candidate.is_relative_to(base) for base in _STATIC_PUBLIC_ROOTS):
        return None
    return candidate


def ensure_dirs() -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    MUSIC_DIR.mkdir(parents=True, exist_ok=True)
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    if not STARTED_PATH.exists():
        STARTED_PATH.write_text(str(time.time()), encoding="utf-8")
    if not MESSAGES_PATH.exists():
        seed = [
            {
                "name": "worker53",
                "message": "shell online. you get a generated name — regen anytime.",
                "ts": datetime.now().astimezone().strftime("%Y-%m-%d %H:%M"),
            }
        ]
        MESSAGES_PATH.write_text(json.dumps(seed, ensure_ascii=False, indent=2), encoding="utf-8")


def generate_name() -> str:
    return f"{random.choice(_ADJ)}-{random.choice(_NOUN)}"


def allow_rate(
    ip: str,
    action: str,
    *,
    max_per_minute: int,
    min_interval_sec: float = 0.0,
) -> bool:
    now = time.time()
    key = f"{ip}:{action}"
    with _rate_lock:
        q = _action_hits[key]
        while q and now - q[0] > 60.0:
            q.popleft()
        if min_interval_sec and q and now - q[-1] < min_interval_sec:
            return False
        if len(q) >= max_per_minute:
            return False
        q.append(now)
        return True


def allow_chat(ip: str) -> bool:
    return allow_rate(
        ip,
        "chat",
        max_per_minute=CHAT_MAX_PER_MINUTE,
        min_interval_sec=CHAT_MIN_INTERVAL_SEC,
    )


def load_messages() -> list[dict[str, str]]:
    with _msg_lock:
        try:
            raw = json.loads(MESSAGES_PATH.read_text(encoding="utf-8"))
            return raw if isinstance(raw, list) else []
        except (OSError, json.JSONDecodeError):
            return []


def append_message(name: str, message: str) -> None:
    name = " ".join(name.split())[:MAX_NAME] or "guest"
    message = " ".join(message.split())[:MAX_MESSAGE]
    if not message:
        return
    entry = {
        "name": name,
        "message": message,
        "ts": datetime.now().astimezone().strftime("%H:%M"),
    }
    with _msg_lock:
        msgs = []
        try:
            msgs = json.loads(MESSAGES_PATH.read_text(encoding="utf-8"))
            if not isinstance(msgs, list):
                msgs = []
        except (OSError, json.JSONDecodeError):
            msgs = []
        msgs.append(entry)
        msgs = msgs[-MAX_MESSAGES:]
        MESSAGES_PATH.write_text(json.dumps(msgs, ensure_ascii=False, indent=2), encoding="utf-8")


def uptime_days() -> str:
    try:
        started = float(STARTED_PATH.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        started = time.time()
    days = max(0.0, (time.time() - started) / 86400.0)
    if days < 1:
        return f"{(time.time() - started) / 3600.0:.1f}h"
    return f"{days:.1f}"


def _duration_short(seconds: float) -> str:
    seconds = max(0.0, seconds)
    if seconds < 60:
        return f"{seconds:.0f}s"
    if seconds < 3600:
        return f"{seconds / 60:.0f}m"
    if seconds < 86400:
        return f"{seconds / 3600:.1f}h"
    return f"{seconds / 86400:.1f}d"


_SYSTEMD_TZ: dict[str, ZoneInfo] = {
    "MSK": ZoneInfo("Europe/Moscow"),
    "UTC": ZoneInfo("UTC"),
    "GMT": ZoneInfo("UTC"),
    "EST": ZoneInfo("America/New_York"),
    "PST": ZoneInfo("America/Los_Angeles"),
    "CET": ZoneInfo("Europe/Berlin"),
}


def _parse_systemd_timestamp(raw: str) -> float | None:
    raw = raw.strip()
    if not raw or raw.lower() in ("n/a", "na"):
        return None
    parts = raw.split()
    if len(parts) >= 4 and parts[0][:1].isalpha():
        core = " ".join(parts[1:])
    else:
        core = raw
    tz_token: str | None = None
    tokens = core.split()
    if len(tokens) >= 3 and tokens[-1].isalpha() and len(tokens[-1]) <= 5:
        tz_token = tokens[-1].upper()
        core = " ".join(tokens[:-1])
    try:
        dt = datetime.strptime(core, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None
    if tz_token and tz_token in _SYSTEMD_TZ:
        dt = dt.replace(tzinfo=_SYSTEMD_TZ[tz_token])
    elif tz_token in (None, "UTC", "GMT"):
        dt = dt.replace(tzinfo=timezone.utc if tz_token else datetime.now().astimezone().tzinfo)
    else:
        local = datetime.now().astimezone().tzinfo or timezone.utc
        dt = dt.replace(tzinfo=local)
    return dt.timestamp()


def _systemd_active_since_ts(unit: str) -> float | None:
    try:
        out = subprocess.run(
            ["systemctl", "show", unit, "--property=ActiveEnterTimestamp", "--value"],
            capture_output=True,
            text=True,
            timeout=3.0,
        )
        return _parse_systemd_timestamp(out.stdout)
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return None


def _project_slug(name: str) -> str:
    key = name.strip().lower()
    return _PROJECT_DIR_ALIASES.get(key, key.replace(" ", "_"))


def _project_code_root(name: str) -> Path | None:
    slug = _project_slug(name)
    env_key = f"CODE_ROOT_{slug.upper()}"
    env = os.environ.get(env_key, "").strip()
    if env:
        p = Path(env)
        return p if p.is_dir() else None
    for candidate in (
        Path(f"/home/worker/{slug}"),
        ROOT.parent / slug,
        ROOT.parent.parent / slug,
    ):
        if candidate.is_dir():
            return candidate.resolve()
    return None


def _count_lines_under(root: Path) -> int:
    total = 0
    try:
        for path in root.rglob("*"):
            if not path.is_file():
                continue
            if _CODE_SKIP_DIR_NAMES.intersection(path.parts):
                continue
            if path.suffix.lower() not in _CODE_LINE_EXTS:
                continue
            try:
                with path.open("rb") as fh:
                    total += sum(1 for _ in fh)
            except OSError:
                continue
    except OSError:
        return 0
    return total


def _ip_is_private(ip: str) -> bool:
    ip = ip.strip()
    if not ip:
        return True
    if ip in ("127.0.0.1", "::1", "localhost"):
        return True
    if ip.startswith("10.") or ip.startswith("192.168.") or ip.startswith("169.254."):
        return True
    if ip.startswith("172."):
        parts = ip.split(".")
        if len(parts) >= 2:
            try:
                second = int(parts[1])
                if 16 <= second <= 31:
                    return True
            except ValueError:
                pass
    if ip.startswith("fc") or ip.startswith("fd") or ip.startswith("fe80:"):
        return True
    return False


def country_from_ip(ip: str) -> str:
    """Fallback when CF-IPCountry is missing (e.g. direct Angie :80 for RU users)."""
    ip = ip.strip()
    if _ip_is_private(ip):
        return ""
    now = time.time()
    with _geo_lock:
        cached = _geo_cache.get(ip)
        if cached and now - cached[1] < GEO_IP_CACHE_SEC:
            return cached[0]
    code = ""
    try:
        url = f"http://ip-api.com/json/{quote(ip, safe='')}?fields=status,countryCode"
        req = Request(url, headers={"User-Agent": "worker53-geo/1"})
        with urlopen(req, timeout=2.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if data.get("status") == "success":
            code = str(data.get("countryCode") or "").strip().upper()
    except (URLError, OSError, json.JSONDecodeError, TimeoutError, ValueError):
        code = ""
    with _geo_lock:
        _geo_cache[ip] = (code, now)
    return code


def resolve_viewer_country(cf_country: str, client_ip: str) -> str:
    code = cf_country.strip().upper()
    if code and code not in ("XX", "T1"):
        return code
    if TRUST_PROXY and GEO_IP_LOOKUP:
        return country_from_ip(client_ip)
    return ""


def music_visible_for_country(country: str) -> bool:
    """Hide music for RU visitors (licensing / geo)."""
    if not MUSIC_GEO_HIDE_RU or not TRUST_PROXY:
        return True
    code = country.strip().upper()
    if not code or code in ("XX", "T1"):
        return True
    return code != "RU"


def _usage_json_candidates(project_name: str) -> list[Path]:
    slug = _project_slug(project_name)
    env_key = f"USAGE_STATS_{slug.upper()}"
    override = os.environ.get(env_key, "").strip()
    seen: set[str] = set()
    out: list[Path] = []

    def add(p: Path) -> None:
        key = str(p)
        if key not in seen:
            seen.add(key)
            out.append(p)

    if override:
        add(Path(override))
    root = _project_code_root(project_name)
    if root is not None:
        add(root / "logs" / "usage.json")
    add(Path(f"/home/worker/{slug}") / "logs" / "usage.json")
    add(ROOT.parent / slug / "logs" / "usage.json")
    return out


def _parse_usage_file(raw: dict[str, Any]) -> dict[str, Any]:
    by_day = raw.get("by_day") if isinstance(raw.get("by_day"), dict) else {}
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    try:
        today_n = int(by_day.get(today, 0))
    except (TypeError, ValueError):
        today_n = 0
    recent_keys = sorted(str(k) for k in by_day.keys())[-7:]
    vals: list[int] = []
    for k in recent_keys:
        try:
            vals.append(int(by_day[k]))
        except (TypeError, ValueError):
            continue
    avg_7d = round(sum(vals) / len(vals), 1) if vals else 0.0
    try:
        total = int(raw.get("total") or 0)
    except (TypeError, ValueError):
        total = 0
    return {
        "total": total,
        "today": today_n,
        "avg_7d": avg_7d,
        "source": "mp3bezrabot usage.json",
    }


def _read_bot_usage(project_name: str) -> dict[str, Any]:
    candidates = _usage_json_candidates(project_name)
    for path in candidates:
        if not path.is_file():
            continue
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(raw, dict):
            data = _parse_usage_file(raw)
            data["source"] = f"@mp3bezrabot · {path.name}"
            return data
    source = "counter not on disk yet"
    if candidates:
        source = f"0 until {candidates[0]} exists"
    return {
        "total": 0,
        "today": 0,
        "avg_7d": 0.0,
        "source": source,
    }


def _host_disk_free_gb() -> str | None:
    root = os.environ.get("DISK_USAGE_PATH", "/").strip() or "/"
    try:
        usage = shutil.disk_usage(root)
    except OSError:
        return None
    free_gb = usage.free / (1024**3)
    if free_gb >= 100:
        return f"{free_gb:.0f} GB"
    return f"{free_gb:.1f} GB"


def _code_line_stats() -> dict[str, Any]:
    live, archive = load_project_sections()
    per: dict[str, int] = {}
    for p in live + archive:
        name = str(p.get("name") or "").strip()
        if not name:
            continue
        root = _project_code_root(name)
        if root is None:
            continue
        per[name] = _count_lines_under(root)
    total = sum(per.values())
    detail_parts = [f"{n} {per[n]:,}" for n in sorted(per)]
    return {
        "code_lines_total": f"{total:,}" if total else "—",
        "code_lines_detail": " · ".join(detail_parts) if detail_parts else "trees on this host only",
        "code_lines_per": per,
    }


def _live_status_from_projects(status: dict[str, Any]) -> tuple[str, dict[str, str]]:
    live, _ = load_project_sections()
    live_total = len(live)
    live_up = 0
    bot_uptimes: dict[str, str] = {}
    for p in live:
        name = str(p.get("name") or "bot")
        unit = _project_systemd_unit(p)
        if not unit:
            continue
        row = (status.get("units") or {}).get(unit)
        if row and row.get("ok"):
            live_up += 1
            since = _systemd_active_since_ts(unit)
            if since is not None:
                bot_uptimes[name] = _duration_short(max(0.0, time.time() - since))
            else:
                bot_uptimes[name] = "online"
        elif row and row.get("ok") is False:
            bot_uptimes[name] = "offline"
    ratio = f"{live_up}/{live_total}" if live_total else "0/0"
    return ratio, bot_uptimes


def fetch_stack_stats() -> dict[str, Any]:
    live, archive = load_project_sections()
    code = _code_line_stats()
    return {
        "live_total": str(len(live)),
        "archive_count": str(len(archive)),
        "project_total": str(len(live) + len(archive)),
        "catalog_detail": f"{len(live)} live · {len(archive)} archive",
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "ok": True,
        **code,
    }


def get_stats() -> dict[str, Any]:
    now = time.time()
    cached: dict[str, Any] | None = None
    with _stats_lock:
        if STATS_CACHE_PATH.exists():
            try:
                cached = json.loads(STATS_CACHE_PATH.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                cached = None

        age = now - float(cached.get("_cached_at", 0)) if cached else STATS_TTL_SEC + 1
        if cached and age < STATS_TTL_SEC:
            data = dict(cached)
        elif cached:
            data = dict(cached)
            threading.Thread(target=_refresh_stats_cache, daemon=True).start()
        else:
            data = fetch_stack_stats()
            data["_cached_at"] = now
            STATS_CACHE_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    stack = fetch_stack_stats()
    cached_at = data.get("_cached_at")
    data.update(stack)
    if cached_at is not None:
        data["_cached_at"] = cached_at

    proj_status = get_project_status()
    live_ratio, bot_uptimes = _live_status_from_projects(proj_status)
    data["live_ratio"] = live_ratio
    data["bot_uptimes"] = bot_uptimes
    data["chat_count"] = str(len(load_messages()))
    data["mp3_usage"] = _read_bot_usage("mp3bezrabot")
    disk_free = _host_disk_free_gb()
    if disk_free:
        data["disk_free"] = disk_free
    return data


def _refresh_stats_cache() -> None:
    fresh = fetch_stack_stats()
    fresh["_cached_at"] = time.time()
    with _stats_lock:
        STATS_CACHE_PATH.write_text(json.dumps(fresh, ensure_ascii=False, indent=2), encoding="utf-8")


def render_chat_log(messages: list[dict[str, str]]) -> str:
    if not messages:
        return '<li><p class="chat-meta">system</p><p class="chat-body">empty buffer</p></li>'
    parts: list[str] = []
    for m in messages:
        name = html.escape(m.get("name", "guest"))
        ts = html.escape(m.get("ts", ""))
        body = html.escape(m.get("message", ""))
        parts.append(
            f'<li><p class="chat-meta">{name} · {ts}</p>'
            f'<p class="chat-body">{body}</p></li>'
        )
    return "\n        ".join(parts)


def render_stats_grid(stats: dict[str, Any]) -> str:
    rows: list[tuple[str, str, str]] = []
    bot_uptimes = stats.get("bot_uptimes") or {}
    for name in sorted(bot_uptimes):
        rows.append((str(bot_uptimes[name]), f"{name} uptime", "live on host"))
    mp3 = stats.get("mp3_usage") or {}
    rows.append(
        (
            f"{int(mp3.get('total', 0)):,}",
            "mp3bezrabot total requests",
            str(mp3.get("source") or "@mp3bezrabot"),
        )
    )
    rows.append(
        (
            str(mp3.get("today", 0)),
            "mp3bezrabot requests today",
            "UTC calendar day",
        )
    )
    disk = stats.get("disk_free")
    if disk:
        rows.append((str(disk), "disk free on host", "root volume"))
    rows.append(
        (
            stats.get("code_lines_total", "—"),
            "lines of code",
            str(stats.get("code_lines_detail") or "python, shell, markup, …"),
        )
    )
    rows.append(
        (
            stats.get("project_total", "—"),
            "public projects",
            str(stats.get("catalog_detail") or ""),
        )
    )
    rows.append((stats.get("chat_count", "—"), "guest chat msgs", "this site"))

    fetched = html.escape(str(stats.get("fetched_at", "—")))
    blocks = []
    for value, label, source in rows:
        blocks.append(
            '<li class="stat">'
            f'<p class="stat-value">{html.escape(str(value))}</p>'
            f'<p class="stat-label">{html.escape(label)}</p>'
            f'<p class="stat-source">{html.escape(str(source))}</p>'
            "</li>"
        )
    note = (
        f'<p class="note">bot uptime per load · code scan ~{STATS_TTL_SEC // 60}m cache · {fetched}</p>'
    )
    return note + '\n        <ul class="stat-grid">\n          ' + "\n          ".join(blocks) + "\n        </ul>"


def load_project_sections() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    try:
        raw = json.loads(PROJECTS_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return [], []
    if isinstance(raw, dict):
        live = raw.get("live")
        archive = raw.get("archive")
        return (
            live if isinstance(live, list) else [],
            archive if isinstance(archive, list) else [],
        )
    if isinstance(raw, list):
        return raw, []
    return [], []


def _project_systemd_unit(project: dict[str, Any]) -> str | None:
    raw = project.get("status")
    if isinstance(raw, str):
        s = raw.strip()
        if not s or s.lower() in ("none", "off", "false", "0"):
            return None
        if s.lower().startswith("systemd:"):
            return s.split(":", 1)[1].strip() or None
        return s
    name = str(project.get("name") or "").strip().lower().replace(" ", "_")
    return _DEFAULT_STATUS_UNITS.get(name)


def _systemd_active(unit: str) -> tuple[bool | None, str]:
    try:
        quiet = subprocess.run(
            ["systemctl", "is-active", "--quiet", unit],
            capture_output=True,
            timeout=3.0,
        )
        if quiet.returncode == 0:
            return True, "active"
        out = subprocess.run(
            ["systemctl", "is-active", unit],
            capture_output=True,
            text=True,
            timeout=3.0,
        )
        detail = (out.stdout or out.stderr or "inactive").strip() or "inactive"
        return False, detail
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return None, "unavailable"


def fetch_project_status() -> dict[str, Any]:
    live, archive = load_project_sections()
    units: set[str] = set()
    for p in live + archive:
        unit = _project_systemd_unit(p)
        if unit:
            units.add(unit)
    rows: dict[str, dict[str, Any]] = {}
    for unit in sorted(units):
        ok, detail = _systemd_active(unit)
        rows[unit] = {"ok": ok, "detail": detail}
    return {
        "units": rows,
        "_cached_at": time.time(),
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    }


def get_project_status() -> dict[str, Any]:
    if not PROJECT_STATUS_ENABLED:
        return {"units": {}, "fetched_at": "", "_cached_at": 0.0}
    now = time.time()
    cached: dict[str, Any] | None = None
    with _status_lock:
        if PROJECT_STATUS_CACHE_PATH.exists():
            try:
                cached = json.loads(PROJECT_STATUS_CACHE_PATH.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                cached = None

        age = now - float(cached.get("_cached_at", 0)) if cached else PROJECT_STATUS_TTL_SEC + 1
        if cached and age < PROJECT_STATUS_TTL_SEC:
            return dict(cached)
        if cached:
            data = dict(cached)
            threading.Thread(target=_refresh_project_status_cache, daemon=True).start()
            return data
        data = fetch_project_status()
        PROJECT_STATUS_CACHE_PATH.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return data


def _refresh_project_status_cache() -> None:
    fresh = fetch_project_status()
    with _status_lock:
        PROJECT_STATUS_CACHE_PATH.write_text(
            json.dumps(fresh, ensure_ascii=False, indent=2), encoding="utf-8"
        )


def _project_host_status(project: dict[str, Any], status: dict[str, Any]) -> tuple[str, str]:
    if not PROJECT_STATUS_ENABLED:
        return "", ""
    unit = _project_systemd_unit(project)
    if not unit:
        return "", ""
    row = (status.get("units") or {}).get(unit)
    if not row or row.get("ok") is None:
        return "", ""
    detail = html.escape(str(row.get("detail") or ""))
    if row.get("ok"):
        return (
            f'<span class="host-status host-status-up" title="{detail}" role="status">'
            "online</span>",
            "",
        )
    return (
        f'<span class="host-status host-status-down" title="{detail}" role="status">'
        "offline</span>",
        "project-down",
    )


def _project_link_label(url: str) -> str:
    u = url.strip()
    if u.startswith("https://t.me/") or u.startswith("http://t.me/"):
        handle = u.rsplit("/", 1)[-1].split("?")[0]
        if handle:
            return f"@{handle}"
    return u


def _project_github_href(project: dict[str, Any]) -> str | None:
    raw = project.get("github") or project.get("github_repo")
    if not raw:
        return None
    s = str(raw).strip()
    if not s:
        return None
    if s.startswith("http://") or s.startswith("https://"):
        return s
    repo = s.removeprefix(f"{GITHUB_USER}/")
    return f"https://github.com/{GITHUB_USER}/{repo}"


def _render_project_meta(project: dict[str, Any]) -> str:
    chunks: list[str] = []
    link = str(project.get("link") or "").strip()
    if link:
        label = str(project.get("link_label") or "").strip() or _project_link_label(link)
        safe_href = html.escape(link, quote=True)
        shown = html.escape(label or link)
        chunks.append(f'<a href="{safe_href}" rel="noopener noreferrer">{shown}</a>')
    gh = _project_github_href(project)
    if gh:
        safe_gh = html.escape(gh, quote=True)
        chunks.append(
            f'<a class="meta-github" href="{safe_gh}" rel="noopener noreferrer">github</a>'
        )
    if not chunks:
        return '<p class="project-meta"><span class="project-tag">no public link</span></p>'
    inner = '<span class="meta-sep" aria-hidden="true">·</span>'.join(chunks)
    return f"<p class=\"project-meta\">{inner}</p>"


def render_project_list(
    projects: list[dict[str, Any]],
    *,
    extra_class: str = "",
    empty_hint: str = "",
    status: dict[str, Any] | None = None,
    status_hooks: bool = False,
) -> str:
    if not projects:
        hint = html.escape(empty_hint or "edit data/projects.json")
        return (
            f'<li class="project {extra_class} project-empty">'
            '<div class="project-thumb placeholder">—</div>'
            f"<div><h2>none</h2><p class=\"project-meta\">{hint}</p></div></li>"
        )
    parts: list[str] = []
    cls_base = f"project {extra_class}".strip()
    status = status or {}
    for p in projects:
        status_badge, down_cls = _project_host_status(p, status)
        cls = f"{cls_base} {down_cls}".strip()
        unit_attr = ""
        if status_hooks:
            unit = _project_systemd_unit(p)
            if unit:
                unit_attr = f' data-status-unit="{html.escape(unit, quote=True)}"'
        name = html.escape(str(p.get("name") or "untitled"))
        if status_badge:
            title_block = (
                f'<div class="project-head">'
                f'<h2 class="project-title"><span class="project-name">{name}</span></h2>'
                f"{status_badge}</div>"
            )
        else:
            title_block = f'<h2 class="project-title">{name}</h2>'
        desc = html.escape(str(p.get("description") or ""))
        image = str(p.get("image") or "").strip()
        meta = _render_project_meta(p)
        if image:
            img = (
                f'<img class="project-thumb" src="{html.escape(image, quote=True)}" '
                f'alt="" width="72" height="72" loading="lazy">'
            )
        else:
            img = '<div class="project-thumb placeholder">img</div>'
        parts.append(
            f'<li class="{cls}"{unit_attr}>{img}<div>{title_block}{meta}<p>{desc}</p></div></li>'
        )
    return "\n          ".join(parts)


def _chat_messages_payload(since: int) -> dict[str, Any]:
    msgs = load_messages()
    since = max(0, min(since, len(msgs)))
    return {"count": len(msgs), "messages": msgs[since:]}


def _live_status_api_payload() -> dict[str, Any]:
    live, _ = load_project_sections()
    status = get_project_status()
    bots: list[dict[str, Any]] = []
    for p in live:
        unit = _project_systemd_unit(p)
        if not unit:
            continue
        row = (status.get("units") or {}).get(unit) or {}
        bots.append(
            {
                "unit": unit,
                "name": str(p.get("name") or ""),
                "ok": row.get("ok"),
                "detail": str(row.get("detail") or ""),
            }
        )
    return {"fetched_at": str(status.get("fetched_at") or ""), "bots": bots}


def load_music_meta() -> dict[str, Any]:
    try:
        raw = json.loads(MUSIC_META_PATH.read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def list_audio_files() -> list[Path]:
    if not MUSIC_DIR.is_dir():
        return []
    files = [p for p in MUSIC_DIR.iterdir() if p.is_file() and p.suffix.lower() in AUDIO_EXTS]
    return sorted(files, key=lambda p: p.name.lower())


def soundcloud_player_src(track_id: int) -> str:
    track_url = f"https://api.soundcloud.com/tracks/{int(track_id)}"
    q = urlencode(
        {
            "url": track_url,
            "color": "#3dff8a",
            "auto_play": "false",
            "hide_related": "true",
            "show_comments": "false",
            "show_user": "true",
            "show_reposts": "false",
            "show_teaser": "false",
            "visual": "false",
        }
    )
    return f"https://w.soundcloud.com/player/?{q}"


def render_soundcloud_track(item: dict[str, Any]) -> str:
    raw_id = item.get("soundcloud_id")
    try:
        track_id = int(raw_id)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return ""
    if track_id <= 0:
        return ""
    title = html.escape(str(item.get("title") or "SoundCloud"))
    artist = html.escape(str(item.get("artist") or ""))
    page = str(item.get("url") or "")
    page_href = html.escape(page, quote=True) if page else ""
    iframe_src = html.escape(soundcloud_player_src(track_id), quote=True)
    artist_block = f'<p class="track-artist">{artist}</p>' if artist else ""
    open_link = (
        f'<a class="track-open" href="{page_href}" rel="noopener noreferrer" target="_blank">open</a>'
        if page_href
        else ""
    )
    return (
        f'<li class="track track-embed">'
        f'<div class="track-meta"><h2>{title}</h2>{artist_block}{open_link}</div>'
        f'<div class="track-player">'
        f'<iframe title="{title} — SoundCloud" loading="lazy" '
        f'allow="autoplay; encrypted-media" src="{iframe_src}"></iframe>'
        f"</div></li>"
    )


def render_tracks() -> str:
    meta = load_music_meta()
    catalog = meta.get("tracks")
    if isinstance(catalog, list) and catalog:
        parts = [render_soundcloud_track(t) for t in catalog if isinstance(t, dict)]
        parts = [p for p in parts if p]
        if parts:
            return "\n      ".join(parts)

    files = list_audio_files()
    if not files:
        return '<li class="track"><h2>no audio</h2></li>'
    parts = []
    for path in files:
        info = meta.get(path.name) or {}
        title = html.escape(str(info.get("title") or path.stem.replace("-", " ")))
        src = html.escape("assets/music/" + quote(path.name), quote=True)
        parts.append(
            f'<li class="track"><h2>{title}</h2>'
            f'<audio controls preload="metadata" src="{src}"></audio></li>'
        )
    return "\n      ".join(parts)


def render_music_block(show: bool) -> str:
    if not show:
        return ""
    return (
        '      <section id="music" class="block block-music">\n'
        '        <h2 class="block-title"><span class="prompt-inline">./</span>music</h2>\n'
        '        <p class="music-legal">Streams via SoundCloud · not hosted on this server.</p>\n'
        '        <ul class="track-list">\n'
        f"          {render_tracks()}\n"
        "        </ul>\n"
        "      </section>"
    )


def fill_home(raw: str, guest_name: str, slow: bool = False, *, show_music: bool = True) -> str:
    warn = ""
    if slow:
        warn = (
            '<p class="note note-warn">rate limited — wait a few seconds</p>'
        )
    live_projects, archive_projects = load_project_sections()
    proj_status = get_project_status()
    chat_messages = load_messages()
    return (
        raw.replace("{{GUEST_NAME}}", html.escape(guest_name))
        .replace("{{CHAT_WARN}}", warn)
        .replace("{{CHAT_LOG}}", render_chat_log(chat_messages))
        .replace("{{CHAT_MSG_COUNT}}", str(len(chat_messages)))
        .replace(
            "{{PROJECTS_LIVE}}",
            render_project_list(
                live_projects,
                extra_class="project-live",
                empty_hint="add live bots under projects.json → live",
                status=proj_status,
                status_hooks=True,
            ),
        )
        .replace(
            "{{PROJECTS_ARCHIVE}}",
            render_project_list(
                archive_projects,
                extra_class="project-archive",
                empty_hint="add older builds under projects.json → archive",
                status=proj_status,
            ),
        )
        .replace("{{STATS}}", render_stats_grid(get_stats()))
        .replace("{{MUSIC_BLOCK}}", render_music_block(show_music))
        .replace(
            "{{MUSIC_NAV_DESKTOP}}",
            '<a href="#music">music</a>' if show_music else "",
        )
        .replace(
            "{{MUSIC_NAV_DOCK}}",
            '<a href="#music">music</a>' if show_music else "",
        )
    )


def write_tone_wav(path: Path, freq_hz: float, seconds: float = 3.0, volume: float = 0.28) -> None:
    rate = 22050
    n = int(rate * seconds)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        frames = bytearray()
        for i in range(n):
            t = i / rate
            env = min(1.0, t * 8) * min(1.0, (seconds - t) * 3)
            sample = env * (
                math.sin(2 * math.pi * freq_hz * t) * 0.7
                + math.sin(2 * math.pi * freq_hz * 2 * t) * 0.2
            )
            frames += struct.pack("<h", int(sample * volume * 32767))
        w.writeframes(frames)


def ensure_demo_music() -> None:
    meta = load_music_meta()
    catalog = meta.get("tracks")
    if isinstance(catalog, list) and catalog:
        return
    if list_audio_files():
        return
    one = MUSIC_DIR / "track-one.wav"
    two = MUSIC_DIR / "track-two.wav"
    if not one.exists():
        write_tone_wav(one, 220.0, 4.0)
    if not two.exists():
        write_tone_wav(two, 329.63, 4.0)


class SiteHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def list_directory(self, path: str):  # noqa: ANN001, D102
        self.send_error(HTTPStatus.NOT_FOUND, "Not found")
        return None

    def log_message(self, fmt: str, *args: Any) -> None:
        print(f"[{self.log_date_time_string()}] {fmt % args}")

    def _append_security_headers(self, *, html_page: bool = False, static_asset: bool = False) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        if html_page:
            self.send_header("Content-Security-Policy", _CSP_HTML)
        if static_asset:
            self.send_header("Cache-Control", "public, max-age=86400")

    def _cookies(self) -> SimpleCookie:
        c = SimpleCookie()
        raw = self.headers.get("Cookie")
        if raw:
            c.load(raw)
        return c

    def _guest_name(self) -> tuple[str, bool]:
        """Return (name, needs_set_cookie)."""
        cookies = self._cookies()
        morsel = cookies.get(COOKIE_NAME)
        if morsel and NAME_RE.match(morsel.value):
            return morsel.value, False
        return generate_name(), True

    def _request_secure(self) -> bool:
        if not TRUST_PROXY:
            return False
        return self.headers.get("X-Forwarded-Proto", "").split(",")[0].strip().lower() == "https"

    def _client_ip(self) -> str:
        if TRUST_PROXY:
            cf = self.headers.get("CF-Connecting-IP", "").strip()
            if cf:
                return cf
            real = self.headers.get("X-Real-IP", "").strip()
            if real:
                return real
            fwd = self.headers.get("X-Forwarded-For", "")
            if fwd:
                return fwd.split(",")[0].strip()
        return self.client_address[0]

    def _set_name_cookie(self, name: str) -> None:
        secure = "; Secure" if self._request_secure() else ""
        self.send_header(
            "Set-Cookie",
            f"{COOKIE_NAME}={name}; Path=/; Max-Age={COOKIE_MAX_AGE}; SameSite=Lax; HttpOnly{secure}",
        )

    def _rate_limited(self, action: str, *, max_per_minute: int, min_interval_sec: float = 0.0) -> bool:
        ip = self._client_ip()
        if allow_rate(ip, action, max_per_minute=max_per_minute, min_interval_sec=min_interval_sec):
            return False
        self.send_error(HTTPStatus.TOO_MANY_REQUESTS, "Slow down")
        return True

    def _serve_static_file(self, url_path: str, *, head_only: bool = False) -> None:
        resolved = resolve_public_static(url_path)
        if resolved is None:
            self.send_error(HTTPStatus.NOT_FOUND, "Not found")
            return
        try:
            size = resolved.stat().st_size
            ctype, _ = mimetypes.guess_type(str(resolved))
        except OSError:
            self.send_error(HTTPStatus.NOT_FOUND, "Not found")
            return
        if not ctype:
            ctype = "application/octet-stream"
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(size))
        self._append_security_headers(static_asset=True)
        self.end_headers()
        if head_only:
            return
        try:
            with resolved.open("rb") as fh:
                shutil.copyfileobj(fh, self.wfile)
        except OSError:
            pass

    def do_HEAD(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self._append_security_headers(html_page=True)
            self.end_headers()
            return
        if self._rate_limited("get", max_per_minute=GET_MAX_PER_MINUTE):
            return
        self._serve_static_file(path, head_only=True)

    def do_GET(self) -> None:  # noqa: N802
        full = self.path
        path = full.split("?", 1)[0]
        query = full.split("?", 1)[1] if "?" in full else ""

        # Legacy multipage routes → anchors on the shell
        redirects = {
            "/chat": "/#chat",
            "/chat.html": "/#chat",
            "/projects": "/#live",
            "/projects.html": "/#live",
            "/stats": "/#stats",
            "/stats.html": "/#stats",
            "/music": "/#music",
            "/music.html": "/#music",
        }
        show_music = music_visible_for_country(
            resolve_viewer_country(
                self.headers.get("CF-IPCountry", ""),
                self._client_ip(),
            )
        )
        if path in redirects:
            if not show_music and path in ("/music", "/music.html"):
                target = "/#main"
            else:
                target = redirects[path]
            self.send_response(302)
            self.send_header("Location", target)
            self.end_headers()
            return

        if path in ("/health", "/healthz"):
            self._send_json({"status": "ok", "service": "worker53"})
            return

        if path in ("/", "/index.html"):
            if self._rate_limited("get", max_per_minute=GET_MAX_PER_MINUTE):
                return
            name, set_cookie = self._guest_name()
            slow = "slow=1" in query
            html_out = fill_home(
                (ROOT / "index.html").read_text(encoding="utf-8"),
                guest_name=name,
                slow=slow,
                show_music=show_music,
            )
            self._send_html(html_out, set_cookie_name=name if set_cookie else None)
            return

        if path == "/api/chat":
            if self._rate_limited("get", max_per_minute=GET_MAX_PER_MINUTE):
                return
            qs = parse_qs(query, keep_blank_values=True)
            raw_since = (qs.get("since") or ["0"])[0]
            try:
                since = max(0, int(raw_since))
            except ValueError:
                since = 0
            self._send_json(_chat_messages_payload(since))
            return

        if path == "/api/live-status":
            if self._rate_limited("get", max_per_minute=GET_MAX_PER_MINUTE):
                return
            self._send_json(_live_status_api_payload())
            return

        if self._rate_limited("get", max_per_minute=GET_MAX_PER_MINUTE):
            return
        self._serve_static_file(path)

    def do_POST(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length > 8192:
            self.send_error(413, "Payload too large")
            return
        body = self.rfile.read(length).decode("utf-8", errors="replace") if length else ""
        form = parse_qs(body, keep_blank_values=True)

        if path == "/rename":
            if self._rate_limited(
                "rename",
                max_per_minute=RENAME_MAX_PER_MINUTE,
                min_interval_sec=RENAME_MIN_INTERVAL_SEC,
            ):
                return
            name = generate_name()
            self.send_response(303)
            self.send_header("Location", "/#chat")
            self._set_name_cookie(name)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return

        if path == "/api/chat":
            name, set_cookie = self._guest_name()
            ctype = (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
            message = ""
            if ctype == "application/json":
                try:
                    parsed = json.loads(body) if body.strip() else {}
                except json.JSONDecodeError:
                    self._send_json({"ok": False, "error": "invalid_json"}, status=400)
                    return
                if isinstance(parsed, dict):
                    message = str(parsed.get("message") or "")
            else:
                message = (form.get("message") or [""])[0]
            ip = self._client_ip()
            if not allow_chat(ip):
                self._send_json(
                    {"ok": False, "error": "rate_limited"},
                    status=HTTPStatus.TOO_MANY_REQUESTS,
                    set_cookie_name=name if set_cookie else None,
                )
                return
            before = len(load_messages())
            append_message(name, message)
            after = load_messages()
            if len(after) <= before:
                self._send_json(
                    {"ok": False, "error": "empty"},
                    status=400,
                    set_cookie_name=name if set_cookie else None,
                )
                return
            entry = after[-1]
            self._send_json(
                {"ok": True, "count": len(after), "message": entry},
                status=201,
                set_cookie_name=name if set_cookie else None,
            )
            return

        if path in ("/chat", "/chat.html"):
            name, set_cookie = self._guest_name()
            if set_cookie:
                # brand-new visitor posting somehow — keep the generated name
                pass
            message = (form.get("message") or [""])[0]
            ip = self._client_ip()
            if not allow_chat(ip):
                self.send_response(303)
                self.send_header("Location", "/?slow=1#chat")
                if set_cookie:
                    self._set_name_cookie(name)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            append_message(name, message)
            self.send_response(303)
            self.send_header("Location", "/#chat")
            if set_cookie:
                self._set_name_cookie(name)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return

        self.send_error(404, "Nothing to POST here")

    def _send_json(
        self,
        payload: dict[str, Any],
        *,
        status: int | HTTPStatus = HTTPStatus.OK,
        set_cookie_name: str | None = None,
    ) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(int(status))
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self._append_security_headers(html_page=True)
        if set_cookie_name:
            self._set_name_cookie(set_cookie_name)
        self.end_headers()
        self.wfile.write(data)

    def _send_html(self, content: str, set_cookie_name: str | None = None) -> None:
        data = content.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self._append_security_headers(html_page=True)
        if set_cookie_name:
            self._set_name_cookie(set_cookie_name)
        self.end_headers()
        self.wfile.write(data)


def main() -> None:
    _init_static_roots()
    ensure_dirs()
    ensure_demo_music()
    threading.Thread(target=_refresh_stats_cache, daemon=True).start()
    bind = (HOST, PORT)
    server = ThreadingHTTPServer(bind, SiteHandler)
    where = "proxy localhost" if HOST in ("127.0.0.1", "::1") else "LAN + local"
    print(f"worker53 listening on http://{HOST}:{PORT}/ ({where})  Ctrl+C to stop", flush=True)
    if HOST != "127.0.0.1":
        print(f"  local:  http://127.0.0.1:{PORT}/", flush=True)
    if TRUST_PROXY:
        print("  TRUST_PROXY=1 — client IP + Secure cookies from X-Forwarded-*", flush=True)
    if TRUST_PROXY and MUSIC_GEO_HIDE_RU:
        print(
            "  MUSIC_GEO_HIDE_RU=1 — music hidden for RU (CF-IPCountry or IP geo)",
            flush=True,
        )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nbye")
        server.server_close()


if __name__ == "__main__":
    main()
