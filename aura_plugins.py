"""
AURA Universal Real Plugin Engine (v40 — Liberty)
-------------------------------------------------
Real, live-executing plugin platform where EVERY AURA user can plug external
services (Gmail/Email IMAP+SMTP, GitHub, Discord, Slack, Telegram, Notion,
Vercel, Supabase, Cloudflare, Linear, Google Workspace Webhook, RSS News,
Live Weather, Live Crypto Markets) PLUS build unlimited Custom Universal Plugins
for ANY HTTPS REST API, Webhook, or MCP HTTP endpoint in the world.

Security Architecture:
- All secret credentials encrypted per-user with aura_db.encrypt_user_secret
  (Encrypt-then-MAC, purpose='plugin_v1'). Plaintext secrets are NEVER stored
  in DB and NEVER echoed back to clients (only masked last-4 previews).
- Strict SSRF protection on all outbound URLs: HTTPS-only, DNS resolution check
  blocking loopback, private RFC1918, link-local, cloud metadata (169.254.169.254),
  and reserved IP ranges.
- Bounded response sizes & strict socket timeouts (<= 8s).
- Zero pictographic emojis anywhere.
"""
from __future__ import annotations

import base64
import email
import email.header
import email.message
import imaplib
import ipaddress
import json
import re
import secrets
import smtplib
import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET  # nosec B405
from typing import Any, Dict, List, Optional, Tuple

import aura_db


MAX_HTTP_BYTES = 160_000
DEFAULT_TIMEOUT_S = 7.5
FREE_PLAN_MAX_PLUGINS = 3


PLUGIN_CATALOG: List[Dict[str, Any]] = [
    {
        "id": "gmail_email",
        "name": "Gmail & Email (IMAP / SMTP)",
        "category": "Communication",
        "tagline": "Read live inbox messages and send real emails directly from AURA chat.",
        "auth_mode": "credentials",
        "docs_url": "https://myaccount.google.com/apppasswords",
        "docs_label": "Get Google App Password",
        "actions": ["list_inbox", "send_email"],
        "keywords": ["email", "emails", "gmail", "inbox", "mail", "send email"],
        "fields": [
            {"key": "email", "label": "Email Address", "type": "email", "placeholder": "you@gmail.com", "secret": False, "required": True},
            {"key": "app_password", "label": "App Password (16-char)", "type": "password", "placeholder": "xxxx xxxx xxxx xxxx", "secret": True, "required": True},
            {"key": "imap_host", "label": "IMAP Server", "type": "text", "placeholder": "imap.gmail.com", "default": "imap.gmail.com", "secret": False, "required": False},
            {"key": "smtp_host", "label": "SMTP Server", "type": "text", "placeholder": "smtp.gmail.com", "default": "smtp.gmail.com", "secret": False, "required": False},
        ],
    },
    {
        "id": "github",
        "name": "GitHub",
        "category": "Developer",
        "tagline": "List repositories, inspect issues, and create GitHub issues live.",
        "auth_mode": "token",
        "docs_url": "https://github.com/settings/tokens",
        "docs_label": "Create GitHub Token",
        "actions": ["list_repos", "list_issues", "create_issue"],
        "keywords": ["github", "repos", "repositories", "my repo", "github issue"],
        "fields": [
            {"key": "token", "label": "Personal Access Token (PAT)", "type": "password", "placeholder": "ghp_...", "secret": True, "required": True},
        ],
    },
    {
        "id": "discord",
        "name": "Discord",
        "category": "Communication",
        "tagline": "Post real-time updates, alerts, and summaries straight to any Discord channel.",
        "auth_mode": "webhook",
        "docs_url": "https://support.discord.com/hc/en-us/articles/228383668-Intro-to-Webhooks",
        "docs_label": "Discord Webhook Guide",
        "actions": ["send_message"],
        "keywords": ["discord", "post to discord", "send discord"],
        "fields": [
            {"key": "webhook_url", "label": "Discord Webhook URL", "type": "password", "placeholder": "https://discord.com/api/webhooks/...", "secret": True, "required": True},
        ],
    },
    {
        "id": "slack",
        "name": "Slack",
        "category": "Communication",
        "tagline": "Send live team updates and alerts into your Slack workspace channels.",
        "auth_mode": "webhook",
        "docs_url": "https://api.slack.com/messaging/webhooks",
        "docs_label": "Create Slack Webhook",
        "actions": ["send_message"],
        "keywords": ["slack", "post to slack", "send slack"],
        "fields": [
            {"key": "webhook_url", "label": "Slack Incoming Webhook URL", "type": "password", "placeholder": "https://hooks.slack.com/services/...", "secret": True, "required": True},
        ],
    },
    {
        "id": "telegram",
        "name": "Telegram Bot",
        "category": "Communication",
        "tagline": "Send instant Telegram notifications and alerts directly from AURA.",
        "auth_mode": "token",
        "docs_url": "https://core.telegram.org/bots#how-do-i-create-a-bot",
        "docs_label": "BotFather Setup",
        "actions": ["send_message"],
        "keywords": ["telegram", "send telegram"],
        "fields": [
            {"key": "bot_token", "label": "Telegram Bot Token", "type": "password", "placeholder": "123456:ABC-DEF...", "secret": True, "required": True},
            {"key": "chat_id", "label": "Target Chat ID", "type": "text", "placeholder": "e.g. 123456789", "secret": False, "required": True},
        ],
    },
    {
        "id": "notion",
        "name": "Notion",
        "category": "Productivity",
        "tagline": "Search pages, notes, and databases across your Notion workspace.",
        "auth_mode": "token",
        "docs_url": "https://www.notion.so/my-integrations",
        "docs_label": "Create Notion Integration",
        "actions": ["search"],
        "keywords": ["notion", "my notion", "notion pages", "notion notes"],
        "fields": [
            {"key": "api_key", "label": "Notion Internal Integration Secret", "type": "password", "placeholder": "ntn_... or secret_...", "secret": True, "required": True},
        ],
    },
    {
        "id": "vercel",
        "name": "Vercel",
        "category": "Cloud & Deploy",
        "tagline": "Inspect live Vercel projects and recent deployment statuses.",
        "auth_mode": "token",
        "docs_url": "https://vercel.com/account/tokens",
        "docs_label": "Create Vercel Token",
        "actions": ["list_projects"],
        "keywords": ["vercel projects", "vercel deployments", "my vercel"],
        "fields": [
            {"key": "token", "label": "Vercel Access Token", "type": "password", "placeholder": "vcp_...", "secret": True, "required": True},
        ],
    },
    {
        "id": "supabase",
        "name": "Supabase",
        "category": "Cloud & Deploy",
        "tagline": "Connect directly to your Supabase PostgREST API to inspect live tables.",
        "auth_mode": "token",
        "docs_url": "https://supabase.com/dashboard",
        "docs_label": "Supabase Dashboard",
        "actions": ["query_table"],
        "keywords": ["supabase", "query supabase"],
        "fields": [
            {"key": "project_url", "label": "Supabase Project URL", "type": "url", "placeholder": "https://xxxx.supabase.co", "secret": False, "required": True},
            {"key": "api_key", "label": "Anon or Service Key", "type": "password", "placeholder": "eyJ...", "secret": True, "required": True},
        ],
    },
    {
        "id": "cloudflare",
        "name": "Cloudflare",
        "category": "Cloud & Deploy",
        "tagline": "Verify tokens and list active DNS zones on your Cloudflare account.",
        "auth_mode": "token",
        "docs_url": "https://dash.cloudflare.com/profile/api-tokens",
        "docs_label": "Cloudflare API Tokens",
        "actions": ["list_zones"],
        "keywords": ["cloudflare", "dns zones"],
        "fields": [
            {"key": "api_token", "label": "Cloudflare API Token", "type": "password", "placeholder": "cf_...", "secret": True, "required": True},
        ],
    },
    {
        "id": "linear",
        "name": "Linear",
        "category": "Productivity",
        "tagline": "Read live Linear engineering issues and sprint status.",
        "auth_mode": "token",
        "docs_url": "https://linear.app/settings/api",
        "docs_label": "Linear Personal API Key",
        "actions": ["list_issues"],
        "keywords": ["linear issues", "my linear"],
        "fields": [
            {"key": "api_key", "label": "Linear API Key", "type": "password", "placeholder": "lin_api_...", "secret": True, "required": True},
        ],
    },
    {
        "id": "google_workspace_webhook",
        "name": "Google Sheets / Drive / Zapier / n8n Webhook",
        "category": "Automation",
        "tagline": "Trigger any Google Apps Script, Zapier, Make, or n8n workflow live.",
        "auth_mode": "webhook",
        "docs_url": "https://developers.google.com/apps-script/guides/web",
        "docs_label": "Apps Script Web App Guide",
        "actions": ["trigger"],
        "keywords": ["trigger webhook", "google sheet", "zapier", "n8n", "automation hook"],
        "fields": [
            {"key": "webhook_url", "label": "HTTPS Webhook URL", "type": "password", "placeholder": "https://script.google.com/macros/s/.../exec", "secret": True, "required": True},
            {"key": "auth_header", "label": "Optional Bearer / Secret Header", "type": "password", "placeholder": "Optional", "secret": True, "required": False},
        ],
    },
    {
        "id": "rss_news",
        "name": "Live RSS & Tech News Feed",
        "category": "Zero-Auth Live",
        "tagline": "1-click free live feed reader for Hacker News, TechCrunch, blogs, or any RSS URL.",
        "auth_mode": "none",
        "docs_url": "https://hnrss.org/",
        "docs_label": "RSS Feeds",
        "actions": ["fetch_feed"],
        "keywords": ["rss", "tech news", "hacker news feed", "latest feed"],
        "fields": [
            {"key": "feed_url", "label": "RSS / Atom Feed URL", "type": "url", "placeholder": "https://hnrss.org/frontpage", "default": "https://hnrss.org/frontpage", "secret": False, "required": False},
        ],
    },
    {
        "id": "weather_live",
        "name": "Live Global Weather (Open-Meteo)",
        "category": "Zero-Auth Live",
        "tagline": "1-click free real-time temperature, humidity, and wind for any city on Earth.",
        "auth_mode": "none",
        "docs_url": "https://open-meteo.com/",
        "docs_label": "Open-Meteo Docs",
        "actions": ["get_weather"],
        "keywords": ["weather", "temperature", "mausam", "forecast"],
        "fields": [
            {"key": "default_city", "label": "Default City", "type": "text", "placeholder": "Hyderabad", "default": "Hyderabad", "secret": False, "required": False},
        ],
    },
    {
        "id": "crypto_markets",
        "name": "Live Crypto & Market Prices",
        "category": "Zero-Auth Live",
        "tagline": "1-click free real-time USD & INR market quotes via CoinGecko.",
        "auth_mode": "none",
        "docs_url": "https://www.coingecko.com/",
        "docs_label": "CoinGecko",
        "actions": ["get_prices"],
        "keywords": ["bitcoin price", "crypto price", "btc price", "eth price", "solana price"],
        "fields": [
            {"key": "coins", "label": "Tracked Coins (comma-separated)", "type": "text", "placeholder": "bitcoin,ethereum,solana", "default": "bitcoin,ethereum,solana", "secret": False, "required": False},
        ],
    },
]

PLUGIN_CATALOG_MAP: Dict[str, Dict[str, Any]] = {p["id"]: p for p in PLUGIN_CATALOG}


def _mask_secret(val: str) -> str:
    s = str(val or "").strip()
    if not s:
        return ""
    if len(s) <= 4:
        return "••••"
    return f"••••{s[-4:]}"


def _is_forbidden_ip(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str)
        return bool(
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        )
    except ValueError:
        return True


def validate_safe_external_https_url(url: str) -> Tuple[bool, str]:
    """Strict SSRF defense: permits ONLY public HTTPS endpoints, blocking loopback/private/metadata IPs."""
    raw = str(url or "").strip()
    if not raw or len(raw) > 1000:
        return False, "URL is empty or too long."
    parsed = urllib.parse.urlparse(raw)
    if parsed.scheme.lower() != "https":
        return False, "Only https:// external URLs are permitted for security."
    host = (parsed.hostname or "").strip().lower()
    if not host or host in ("localhost", "127.0.0.1", "::1") or host.endswith((".local", ".internal")):
        return False, "Local or internal hostnames are blocked."
    try:
        # If host is already an IP literal, validate immediately
        ipaddress.ip_address(host)
        if _is_forbidden_ip(host):
            return False, "Private or reserved IP addresses are blocked."
        return True, ""
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(host, parsed.port or 443, type=socket.SOCK_STREAM)
        if not infos:
            return False, f"Could not resolve hostname {host}."
        for info in infos[:6]:
            addr = info[4][0]
            if _is_forbidden_ip(addr):
                return False, f"Blocked: hostname {host} resolves to a private or restricted IP."
    except socket.gaierror:
        return False, f"Hostname {host} could not be resolved."
    except Exception as exc:
        return False, f"URL validation failed: {str(exc)[:100]}"
    return True, ""


def _safe_https_request(
    url: str,
    method: str = "GET",
    headers: Optional[Dict[str, str]] = None,
    json_body: Optional[Dict[str, Any]] = None,
    timeout_s: float = DEFAULT_TIMEOUT_S,
) -> Tuple[int, str]:
    ok, err = validate_safe_external_https_url(url)
    if not ok:
        raise ValueError(err)
    req_headers = {"User-Agent": "AURA-Universal-Plugin-Engine/40.0"}
    if headers:
        req_headers.update({str(k): str(v) for k, v in headers.items() if k and v is not None})
    data = None
    if json_body is not None:
        data = json.dumps(json_body).encode("utf-8")
        req_headers.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method.upper())
    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=timeout_s, context=ctx) as resp:  # nosec B310
            raw = resp.read(MAX_HTTP_BYTES).decode("utf-8", errors="replace")
            return int(resp.status), raw
    except urllib.error.HTTPError as e:
        raw = e.read(MAX_HTTP_BYTES).decode("utf-8", errors="replace")
        return int(e.code), raw


def _validate_mail_host(host: str) -> bool:
    h = str(host or "").strip().lower()
    if not h or len(h) > 120 or not re.match(r"^[a-z0-9.-]+\.[a-z]{2,}$", h):
        return False
    if h in ("localhost",) or h.endswith((".local", ".internal")):
        return False
    try:
        infos = socket.getaddrinfo(h, 993, type=socket.SOCK_STREAM)
        return bool(infos) and all(not _is_forbidden_ip(i[4][0]) for i in infos[:4])
    except Exception:
        return False


def _decode_mime_header(val: Any) -> str:
    if not val:
        return ""
    parts = []
    for chunk, enc in email.header.decode_header(str(val)):
        if isinstance(chunk, bytes):
            parts.append(chunk.decode(enc or "utf-8", errors="replace"))
        else:
            parts.append(str(chunk))
    return "".join(parts).strip()


# ---------------------------------------------------------------------------
# Per-User Encrypted Plugin Storage (inside user.settings['plugins_v1'])
# ---------------------------------------------------------------------------
def _get_user_plugins_store(user: Dict[str, Any]) -> Dict[str, Any]:
    settings = user.get("settings") if isinstance(user.get("settings"), dict) else {}
    store = settings.get("plugins_v1")
    if isinstance(store, dict):
        return {
            "connected": dict(store.get("connected") or {}),
            "custom": dict(store.get("custom") or {}),
        }
    return {"connected": {}, "custom": {}}


def _save_user_plugins_store(user: Dict[str, Any], store: Dict[str, Any]) -> None:
    uid = user.get("id")
    settings = dict(user.get("settings") or {})
    settings["plugins_v1"] = store
    user["settings"] = settings
    if uid is not None:
        aura_db.save_user_settings(uid, settings)


def _encrypt_plugin_config(user_id: Any, plugin_spec: Dict[str, Any], raw_config: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    fields = plugin_spec.get("fields") or []
    field_map = {f["key"]: f for f in fields if isinstance(f, dict) and f.get("key")}
    for key, fdef in field_map.items():
        val = str(raw_config.get(key) if key in raw_config else fdef.get("default") or "").strip()
        if fdef.get("secret"):
            if val:
                out[key] = {
                    "enc": aura_db.encrypt_user_secret(user_id, val, purpose="plugin_v1"),
                    "mask": _mask_secret(val),
                }
        else:
            out[key] = val[:400]
    return out


def _decrypt_plugin_config(user_id: Any, username: str, stored_cfg: Dict[str, Any]) -> Dict[str, str]:
    plain: Dict[str, str] = {}
    if not isinstance(stored_cfg, dict):
        return plain
    for k, v in stored_cfg.items():
        if isinstance(v, dict) and v.get("enc"):
            dec = aura_db.decrypt_user_secret(user_id, str(v["enc"]), purpose="plugin_v1")
            if not dec and username:
                dec = aura_db.decrypt_user_secret(f"u:{username.lower()}", str(v["enc"]), purpose="plugin_v1")
            plain[k] = dec
        else:
            plain[k] = str(v or "")
    return plain


def _public_masked_config(stored_cfg: Dict[str, Any]) -> Dict[str, str]:
    masked: Dict[str, str] = {}
    if not isinstance(stored_cfg, dict):
        return masked
    for k, v in stored_cfg.items():
        if isinstance(v, dict) and "mask" in v:
            masked[k] = str(v["mask"])
        else:
            masked[k] = str(v or "")
    return masked


def list_user_plugins(user: Dict[str, Any], tier_rank: int = 0) -> Dict[str, Any]:
    store = _get_user_plugins_store(user)
    connected_map = store["connected"]
    custom_map = store["custom"]

    catalog_out = []
    active_count = 0
    for spec in PLUGIN_CATALOG:
        pid = spec["id"]
        rec = connected_map.get(pid)
        is_conn = bool(rec and rec.get("enabled", True))
        if is_conn:
            active_count += 1
        catalog_out.append({
            **spec,
            "connected": is_conn,
            "verified": bool(rec and rec.get("verified")),
            "status_note": (rec or {}).get("status_note", ""),
            "connected_at": (rec or {}).get("connected_at"),
            "masked_config": _public_masked_config((rec or {}).get("config") or {}),
        })

    custom_out = []
    for cid, crec in custom_map.items():
        is_conn = bool(crec.get("enabled", True))
        if is_conn:
            active_count += 1
        custom_out.append({
            "id": cid,
            "name": crec.get("name", cid),
            "category": "Custom API / Webhook",
            "tagline": crec.get("description") or "Universal Custom HTTPS Plugin",
            "base_url": crec.get("base_url", ""),
            "method": crec.get("method", "GET"),
            "auth_type": crec.get("auth_type", "none"),
            "auth_header_name": crec.get("auth_header_name", ""),
            "secret_mask": (crec.get("secret") or {}).get("mask", "") if isinstance(crec.get("secret"), dict) else "",
            "keywords": crec.get("keywords") or [],
            "connected": is_conn,
            "verified": bool(crec.get("verified")),
            "status_note": crec.get("status_note", ""),
            "connected_at": crec.get("connected_at"),
            "is_custom": True,
        })

    max_allowed = None if tier_rank >= 3 else FREE_PLAN_MAX_PLUGINS
    return {
        "ok": True,
        "active_count": active_count,
        "max_plugins": max_allowed,
        "custom_builder_unlocked": True,
        "plugins": catalog_out,
        "custom_plugins": custom_out,
    }


def connect_builtin_plugin(
    user: Dict[str, Any],
    plugin_id: str,
    config: Dict[str, Any],
    tier_rank: int = 0,
    run_live_test: bool = True,
) -> Dict[str, Any]:
    pid = str(plugin_id or "").strip().lower()
    spec = PLUGIN_CATALOG_MAP.get(pid)
    if not spec:
        return {"ok": False, "error": f"Unknown plugin '{pid}'."}

    store = _get_user_plugins_store(user)
    already_conn = pid in store["connected"] and store["connected"][pid].get("enabled", True)
    total_active = sum(1 for v in store["connected"].values() if v.get("enabled", True)) + sum(
        1 for v in store["custom"].values() if v.get("enabled", True)
    )
    if tier_rank < 3 and not already_conn and total_active >= FREE_PLAN_MAX_PLUGINS:
        return {
            "ok": False,
            "upgrade_required": True,
            "error": f"Free plan includes up to {FREE_PLAN_MAX_PLUGINS} active live plugins. Disconnect one or upgrade to AURA Plus/Pro/Ultra for unlimited connected plugins.",
        }

    # Merge existing secrets if user left secret input blank during update
    existing_cfg = (store["connected"].get(pid) or {}).get("config") or {}
    uid = user.get("id")
    uname = str(user.get("username") or "")
    existing_plain = _decrypt_plugin_config(uid, uname, existing_cfg)
    merged_plain: Dict[str, str] = {}
    for f in spec["fields"]:
        k = f["key"]
        incoming = str((config or {}).get(k) or "").strip()
        val = incoming or existing_plain.get(k) or str(f.get("default") or "")
        if f.get("required") and not val:
            return {"ok": False, "error": f"Field '{f['label']}' is required."}
        merged_plain[k] = val

    # Validate URLs before storing
    for url_key in ("webhook_url", "project_url", "feed_url"):
        if merged_plain.get(url_key):
            ok_u, err_u = validate_safe_external_https_url(merged_plain[url_key])
            if not ok_u:
                return {"ok": False, "error": err_u}
    if pid == "gmail_email":
        for mh in ("imap_host", "smtp_host"):
            if merged_plain.get(mh) and not _validate_mail_host(merged_plain[mh]):
                return {"ok": False, "error": f"Invalid or blocked mail server: {merged_plain[mh]}"}

    verified = False
    status_note = "Connected & saved encrypted"
    live_preview: Any = None
    if run_live_test:
        test_res = execute_builtin_plugin(pid, merged_plain, action="test", params={})
        if not test_res.get("ok"):
            return {"ok": False, "error": test_res.get("error") or "Live connection test failed.", "test_result": test_res}
        verified = True
        status_note = str(test_res.get("summary") or "Live connection verified")[:180]
        live_preview = test_res.get("data")

    enc_cfg = _encrypt_plugin_config(uid, spec, merged_plain)
    store["connected"][pid] = {
        "enabled": True,
        "verified": verified,
        "status_note": status_note,
        "connected_at": time.time(),
        "config": enc_cfg,
    }
    _save_user_plugins_store(user, store)
    return {
        "ok": True,
        "plugin_id": pid,
        "verified": verified,
        "status_note": status_note,
        "preview": live_preview,
        "masked_config": _public_masked_config(enc_cfg),
    }


def disconnect_plugin(user: Dict[str, Any], plugin_id: str) -> Dict[str, Any]:
    pid = str(plugin_id or "").strip()
    store = _get_user_plugins_store(user)
    removed = False
    if pid in store["connected"]:
        del store["connected"][pid]
        removed = True
    if pid in store["custom"]:
        del store["custom"][pid]
        removed = True
    if removed:
        _save_user_plugins_store(user, store)
    return {"ok": True, "removed": removed, "plugin_id": pid}


def save_custom_plugin(
    user: Dict[str, Any],
    payload: Dict[str, Any],
    tier_rank: int = 0,
    run_live_test: bool = True,
) -> Dict[str, Any]:
    name = str(payload.get("name") or "").strip()[:60]
    base_url = str(payload.get("base_url") or "").strip()
    method = str(payload.get("method") or "GET").strip().upper()
    if method not in ("GET", "POST"):
        method = "GET"
    auth_type = str(payload.get("auth_type") or "none").strip().lower()
    if auth_type not in ("none", "bearer", "header", "basic"):
        auth_type = "none"
    auth_header_name = str(payload.get("auth_header_name") or "X-API-Key").strip()[:60]
    secret_val = str(payload.get("secret_value") or "").strip()
    description = str(payload.get("description") or "").strip()[:200]
    kw_raw = payload.get("keywords") or ""
    if isinstance(kw_raw, str):
        keywords = [w.strip().lower() for w in kw_raw.split(",") if w.strip()][:10]
    elif isinstance(kw_raw, list):
        keywords = [str(w).strip().lower() for w in kw_raw if str(w).strip()][:10]
    else:
        keywords = []

    if not name:
        return {"ok": False, "error": "Custom plugin name is required."}
    ok_u, err_u = validate_safe_external_https_url(base_url)
    if not ok_u:
        return {"ok": False, "error": err_u}

    store = _get_user_plugins_store(user)
    total_active = sum(1 for v in store["connected"].values() if v.get("enabled", True)) + sum(
        1 for v in store["custom"].values() if v.get("enabled", True)
    )
    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")[:28] or secrets.token_hex(3)
    cid = str(payload.get("id") or f"custom_{slug}").strip()
    if tier_rank < 3 and cid not in store["custom"] and total_active >= FREE_PLAN_MAX_PLUGINS:
        return {
            "ok": False,
            "upgrade_required": True,
            "error": f"Free plan allows up to {FREE_PLAN_MAX_PLUGINS} active plugins. Upgrade to AURA Plus/Pro/Ultra for unlimited custom plugins.",
        }

    uid = user.get("id")
    verified = False
    status_note = "Saved encrypted"
    preview = None
    if run_live_test:
        test_res = _execute_custom_http(
            base_url=base_url,
            method=method,
            auth_type=auth_type,
            auth_header_name=auth_header_name,
            secret_plain=secret_val,
            payload_data=None,
        )
        if not test_res.get("ok"):
            return {"ok": False, "error": test_res.get("error") or "Live endpoint probe failed.", "test_result": test_res}
        verified = True
        status_note = test_res.get("summary") or "Live HTTPS endpoint verified"
        preview = test_res.get("data")

    secret_obj = {}
    if secret_val:
        secret_obj = {
            "enc": aura_db.encrypt_user_secret(uid, secret_val, purpose="plugin_v1"),
            "mask": _mask_secret(secret_val),
        }
    elif cid in store["custom"] and isinstance(store["custom"][cid].get("secret"), dict):
        secret_obj = store["custom"][cid]["secret"]

    store["custom"][cid] = {
        "name": name,
        "description": description or f"Custom HTTPS {method} connector",
        "base_url": base_url,
        "method": method,
        "auth_type": auth_type,
        "auth_header_name": auth_header_name,
        "secret": secret_obj,
        "keywords": keywords or [name.lower()],
        "enabled": True,
        "verified": verified,
        "status_note": status_note,
        "connected_at": time.time(),
    }
    _save_user_plugins_store(user, store)
    return {
        "ok": True,
        "plugin_id": cid,
        "verified": verified,
        "status_note": status_note,
        "preview": preview,
    }


def _execute_custom_http(
    base_url: str,
    method: str,
    auth_type: str,
    auth_header_name: str,
    secret_plain: str,
    payload_data: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    headers: Dict[str, str] = {"Accept": "application/json, text/plain, */*"}
    if secret_plain:
        if auth_type == "bearer":
            headers["Authorization"] = f"Bearer {secret_plain}"
        elif auth_type == "header" and auth_header_name:
            headers[auth_header_name] = secret_plain
        elif auth_type == "basic":
            b64 = base64.b64encode(secret_plain.encode("utf-8")).decode("ascii")
            headers["Authorization"] = f"Basic {b64}"
    try:
        st, raw = _safe_https_request(
            base_url,
            method=method,
            headers=headers,
            json_body=(payload_data if method == "POST" else None),
        )
        ok = 200 <= st < 400
        parsed: Any = raw[:1200]
        try:
            parsed = json.loads(raw)
        except Exception:
            pass
        return {
            "ok": ok,
            "status": st,
            "summary": f"HTTP {st} from {urllib.parse.urlparse(base_url).hostname}",
            "data": parsed,
            "error": "" if ok else f"Endpoint returned HTTP {st}: {raw[:180]}",
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:220]}


# ---------------------------------------------------------------------------
# REAL Live Connector Execution Engine (Zero Mock Fakes!)
# ---------------------------------------------------------------------------
def execute_builtin_plugin(
    plugin_id: str,
    cfg: Dict[str, str],
    action: str = "test",
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    p = params or {}
    act = str(action or "test").strip().lower()

    try:
        if plugin_id == "gmail_email":
            addr = cfg.get("email", "")
            pw = cfg.get("app_password", "").replace(" ", "")
            imap_h = cfg.get("imap_host") or "imap.gmail.com"
            smtp_h = cfg.get("smtp_host") or "smtp.gmail.com"
            if not _validate_mail_host(imap_h) or not _validate_mail_host(smtp_h):
                return {"ok": False, "error": "Invalid mail host."}
            if act == "send_email":
                to_addr = str(p.get("to") or "").strip()
                subj = str(p.get("subject") or "Message from AURA").strip()[:160]
                body = str(p.get("body") or "").strip()[:6000]
                if not to_addr or "@" not in to_addr or not body:
                    return {"ok": False, "error": "Recipient email ('to') and 'body' are required."}
                msg = email.message.EmailMessage()
                msg["From"] = addr
                msg["To"] = to_addr
                msg["Subject"] = subj
                msg.set_content(body)
                with smtplib.SMTP_SSL(smtp_h, 465, timeout=DEFAULT_TIMEOUT_S) as srv:
                    srv.login(addr, pw)
                    srv.send_message(msg)
                return {"ok": True, "summary": f"Sent real email to {to_addr}", "data": {"to": to_addr, "subject": subj}}
            # test or list_inbox
            with imaplib.IMAP4_SSL(imap_h, 993, timeout=DEFAULT_TIMEOUT_S) as box:
                box.login(addr, pw)
                typ, cnt = box.select("INBOX", readonly=True)
                if typ != "OK":
                    return {"ok": False, "error": "Could not open INBOX."}
                total = int((cnt[0] or b"0").decode("utf-8", errors="ignore") or 0)
                if act == "test":
                    return {"ok": True, "summary": f"Connected to {addr} ({total} messages in INBOX)", "data": {"email": addr, "inbox_total": total}}
                typ2, data2 = box.search(None, "ALL")
                ids = (data2[0] or b"").split()[-6:] if typ2 == "OK" else []
                items = []
                for mid in reversed(ids):
                    t_f, msg_d = box.fetch(mid, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])")
                    if t_f == "OK" and msg_d and isinstance(msg_d[0], tuple):
                        parsed_m = email.message_from_bytes(msg_d[0][1])
                        items.append({
                            "from": _decode_mime_header(parsed_m.get("From"))[:90],
                            "subject": _decode_mime_header(parsed_m.get("Subject"))[:130],
                            "date": _decode_mime_header(parsed_m.get("Date"))[:45],
                        })
                return {"ok": True, "summary": f"Read {len(items)} latest emails from {addr}", "data": {"inbox_total": total, "messages": items}}

        if plugin_id == "github":
            tok = cfg.get("token", "")
            hdrs = {"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"}
            if act == "test":
                st, raw = _safe_https_request("https://api.github.com/user", headers=hdrs)
                if st != 200:
                    return {"ok": False, "error": f"GitHub auth failed (HTTP {st})."}
                u = json.loads(raw)
                return {"ok": True, "summary": f"Connected as @{u.get('login')} ({u.get('public_repos', 0)} public repos)", "data": {"login": u.get("login"), "repos": u.get("public_repos")}}
            if act == "list_repos":
                st, raw = _safe_https_request("https://api.github.com/user/repos?sort=updated&per_page=8", headers=hdrs)
                if st != 200:
                    return {"ok": False, "error": f"GitHub list_repos failed (HTTP {st})."}
                repos = [{"name": r.get("full_name"), "url": r.get("html_url"), "stars": r.get("stargazers_count", 0), "private": r.get("private", False)} for r in json.loads(raw)[:8]]
                return {"ok": True, "summary": f"Fetched {len(repos)} GitHub repositories", "data": repos}
            if act == "create_issue":
                repo = str(p.get("repo") or "").strip()
                title = str(p.get("title") or "").strip()[:120]
                body = str(p.get("body") or "").strip()[:2000]
                if "/" not in repo or not title:
                    return {"ok": False, "error": "Provide 'repo' (owner/name) and 'title'."}
                st, raw = _safe_https_request(f"https://api.github.com/repos/{repo}/issues", method="POST", headers=hdrs, json_body={"title": title, "body": body})
                if st not in (200, 201):
                    return {"ok": False, "error": f"GitHub issue creation failed (HTTP {st})."}
                d = json.loads(raw)
                return {"ok": True, "summary": f"Created issue #{d.get('number')} in {repo}", "data": {"url": d.get("html_url"), "number": d.get("number")}}
            st, raw = _safe_https_request("https://api.github.com/issues?filter=assigned&per_page=8", headers=hdrs)
            if st != 200:
                return {"ok": False, "error": f"GitHub issues failed (HTTP {st})."}
            issues = [{"title": i.get("title"), "url": i.get("html_url"), "state": i.get("state")} for i in json.loads(raw)[:8]]
            return {"ok": True, "summary": f"Fetched {len(issues)} GitHub issues", "data": issues}

        if plugin_id == "discord":
            wh = cfg.get("webhook_url", "")
            if act == "test":
                st, raw = _safe_https_request(wh, method="GET")
                if st != 200:
                    return {"ok": False, "error": f"Discord webhook invalid (HTTP {st})."}
                d = json.loads(raw)
                return {"ok": True, "summary": f"Verified Discord webhook '{d.get('name', 'AURA')}'", "data": {"name": d.get("name")}}
            content = str(p.get("message") or p.get("text") or "Hello from AURA!").strip()[:1900]
            st, _ = _safe_https_request(wh, method="POST", json_body={"content": content})
            if st not in (200, 204):
                return {"ok": False, "error": f"Discord send failed (HTTP {st})."}
            return {"ok": True, "summary": "Posted message live to Discord channel", "data": {"sent": content[:120]}}

        if plugin_id == "slack":
            wh = cfg.get("webhook_url", "")
            if act == "test":
                if not wh.startswith("https://hooks.slack.com/"):
                    return {"ok": False, "error": "Slack webhook must start with https://hooks.slack.com/"}
                return {"ok": True, "summary": "Slack webhook format verified (ready to post)", "data": {"ready": True}}
            content = str(p.get("message") or p.get("text") or "Hello from AURA!").strip()[:2000]
            st, _ = _safe_https_request(wh, method="POST", json_body={"text": content})
            if st not in (200, 201):
                return {"ok": False, "error": f"Slack post failed (HTTP {st})."}
            return {"ok": True, "summary": "Posted message live to Slack", "data": {"sent": content[:120]}}

        if plugin_id == "telegram":
            bt = cfg.get("bot_token", "")
            cid = cfg.get("chat_id", "")
            if act == "test":
                st, raw = _safe_https_request(f"https://api.telegram.org/bot{bt}/getMe")
                if st != 200:
                    return {"ok": False, "error": f"Telegram bot token invalid (HTTP {st})."}
                d = json.loads(raw).get("result") or {}
                return {"ok": True, "summary": f"Connected Telegram bot @{d.get('username')}", "data": {"bot": d.get("username")}}
            text = str(p.get("message") or p.get("text") or "Hello from AURA!").strip()[:3000]
            st, _ = _safe_https_request(f"https://api.telegram.org/bot{bt}/sendMessage", method="POST", json_body={"chat_id": cid, "text": text})
            if st != 200:
                return {"ok": False, "error": f"Telegram send failed (HTTP {st})."}
            return {"ok": True, "summary": f"Sent Telegram message to chat {cid}", "data": {"chat_id": cid}}

        if plugin_id == "notion":
            key = cfg.get("api_key", "")
            hdrs = {"Authorization": f"Bearer {key}", "Notion-Version": "2022-06-28"}
            if act == "test":
                st, raw = _safe_https_request("https://api.notion.com/v1/users/me", headers=hdrs)
                if st != 200:
                    return {"ok": False, "error": f"Notion API key invalid (HTTP {st})."}
                d = json.loads(raw)
                return {"ok": True, "summary": f"Connected Notion integration ({d.get('name', 'workspace')})", "data": {"name": d.get("name")}}
            q = str(p.get("query") or "").strip()[:120]
            st, raw = _safe_https_request("https://api.notion.com/v1/search", method="POST", headers=hdrs, json_body={"query": q, "page_size": 8})
            if st != 200:
                return {"ok": False, "error": f"Notion search failed (HTTP {st})."}
            res = json.loads(raw).get("results") or []
            items = [{"id": r.get("id"), "object": r.get("object"), "url": r.get("url")} for r in res[:8]]
            return {"ok": True, "summary": f"Found {len(items)} Notion items", "data": items}

        if plugin_id == "vercel":
            tok = cfg.get("token", "")
            hdrs = {"Authorization": f"Bearer {tok}"}
            if act == "test":
                st, raw = _safe_https_request("https://api.vercel.com/v2/user", headers=hdrs)
                if st != 200:
                    return {"ok": False, "error": f"Vercel token invalid (HTTP {st})."}
                u = (json.loads(raw).get("user") or {})
                return {"ok": True, "summary": f"Connected Vercel account @{u.get('username')}", "data": {"username": u.get("username")}}
            st, raw = _safe_https_request("https://api.vercel.com/v9/projects?limit=8", headers=hdrs)
            if st != 200:
                return {"ok": False, "error": f"Vercel projects query failed (HTTP {st})."}
            projs = [{"name": pr.get("name"), "framework": pr.get("framework")} for pr in (json.loads(raw).get("projects") or [])[:8]]
            return {"ok": True, "summary": f"Loaded {len(projs)} Vercel projects", "data": projs}

        if plugin_id == "supabase":
            u = cfg.get("project_url", "").rstrip("/")
            k = cfg.get("api_key", "")
            hdrs = {"apikey": k, "Authorization": f"Bearer {k}"}
            if act == "test":
                st, _ = _safe_https_request(f"{u}/rest/v1/", headers=hdrs)
                if st not in (200, 204):
                    return {"ok": False, "error": f"Supabase REST rejected key (HTTP {st})."}
                return {"ok": True, "summary": f"Verified Supabase REST connection to {urllib.parse.urlparse(u).hostname}", "data": {"host": urllib.parse.urlparse(u).hostname}}
            tbl = re.sub(r"[^a-zA-Z0-9_]", "", str(p.get("table") or ""))
            if not tbl:
                return {"ok": False, "error": "Provide a valid table name."}
            st, raw = _safe_https_request(f"{u}/rest/v1/{tbl}?limit=10", headers=hdrs)
            if st != 200:
                return {"ok": False, "error": f"Supabase query failed (HTTP {st})."}
            return {"ok": True, "summary": f"Queried table '{tbl}'", "data": json.loads(raw)[:10]}

        if plugin_id == "cloudflare":
            tok = cfg.get("api_token", "")
            hdrs = {"Authorization": f"Bearer {tok}"}
            if act == "test":
                st, raw = _safe_https_request("https://api.cloudflare.com/client/v4/user/tokens/verify", headers=hdrs)
                if st != 200:
                    return {"ok": False, "error": f"Cloudflare token invalid (HTTP {st})."}
                return {"ok": True, "summary": "Cloudflare API token verified active", "data": json.loads(raw).get("result")}
            st, raw = _safe_https_request("https://api.cloudflare.com/client/v4/zones?per_page=8", headers=hdrs)
            if st != 200:
                return {"ok": False, "error": f"Cloudflare zones failed (HTTP {st})."}
            zones = [{"name": z.get("name"), "status": z.get("status")} for z in (json.loads(raw).get("result") or [])[:8]]
            return {"ok": True, "summary": f"Listed {len(zones)} Cloudflare zones", "data": zones}

        if plugin_id == "linear":
            key = cfg.get("api_key", "")
            hdrs = {"Authorization": key}
            if act == "test":
                st, raw = _safe_https_request("https://api.linear.app/graphql", method="POST", headers=hdrs, json_body={"query": "{ viewer { name email } }"})
                if st != 200:
                    return {"ok": False, "error": f"Linear key invalid (HTTP {st})."}
                v = ((json.loads(raw).get("data") or {}).get("viewer") or {})
                return {"ok": True, "summary": f"Connected Linear as {v.get('name', 'member')}", "data": v}
            st, raw = _safe_https_request("https://api.linear.app/graphql", method="POST", headers=hdrs, json_body={"query": "{ issues(first: 8) { nodes { identifier title state { name } } } }"})
            if st != 200:
                return {"ok": False, "error": f"Linear issues failed (HTTP {st})."}
            nodes = (((json.loads(raw).get("data") or {}).get("issues") or {}).get("nodes") or [])
            return {"ok": True, "summary": f"Fetched {len(nodes)} Linear issues", "data": nodes}

        if plugin_id == "google_workspace_webhook":
            wh = cfg.get("webhook_url", "")
            hdrs = {}
            if cfg.get("auth_header"):
                hdrs["Authorization"] = f"Bearer {cfg['auth_header']}"
            if act == "test":
                return {"ok": True, "summary": f"Webhook endpoint locked & ready ({urllib.parse.urlparse(wh).hostname})", "data": {"ready": True}}
            st, raw = _safe_https_request(wh, method="POST", headers=hdrs, json_body={"source": "AURA", "payload": p})
            if st >= 400:
                return {"ok": False, "error": f"Webhook returned HTTP {st}."}
            return {"ok": True, "summary": f"Triggered workflow webhook (HTTP {st})", "data": raw[:400]}

        if plugin_id == "rss_news":
            feed_u = cfg.get("feed_url") or "https://hnrss.org/frontpage"
            st, xml_txt = _safe_https_request(feed_u)
            if st != 200:
                return {"ok": False, "error": f"Feed returned HTTP {st}."}
            root = ET.fromstring(xml_txt.encode("utf-8", errors="ignore"))  # nosec B314
            items = []
            for item in root.findall(".//item")[:6]:
                t = (item.findtext("title") or "").strip()
                l = (item.findtext("link") or "").strip()
                if t:
                    items.append({"title": t[:130], "link": l})
            if not items:
                for entry in root.findall(".//{http://www.w3.org/2005/Atom}entry")[:6]:
                    t = (entry.findtext("{http://www.w3.org/2005/Atom}title") or "").strip()
                    if t:
                        items.append({"title": t[:130]})
            return {"ok": True, "summary": f"Live RSS verified ({len(items)} latest stories)", "data": items}

        if plugin_id == "weather_live":
            city = str(p.get("city") or cfg.get("default_city") or "Hyderabad").strip()[:80]
            q = urllib.parse.quote(city)
            st_g, raw_g = _safe_https_request(f"https://geocoding-api.open-meteo.com/v1/search?name={q}&count=1")
            if st_g != 200:
                return {"ok": False, "error": f"Geocoding failed (HTTP {st_g})."}
            res_g = (json.loads(raw_g).get("results") or [])
            if not res_g:
                return {"ok": False, "error": f"City '{city}' not found."}
            loc = res_g[0]
            lat, lon = loc["latitude"], loc["longitude"]
            st_w, raw_w = _safe_https_request(
                f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=temperature_2m,relative_humidity_2m,wind_speed_10m"
            )
            if st_w != 200:
                return {"ok": False, "error": f"Weather API failed (HTTP {st_w})."}
            cur = json.loads(raw_w).get("current") or {}
            out = {
                "city": f"{loc.get('name')}, {loc.get('country', '')}".strip(", "),
                "temp_c": cur.get("temperature_2m"),
                "humidity_pct": cur.get("relative_humidity_2m"),
                "wind_kmh": cur.get("wind_speed_10m"),
            }
            return {"ok": True, "summary": f"{out['city']}: {out['temp_c']} C, {out['humidity_pct']}% humidity, {out['wind_kmh']} km/h wind", "data": out}

        if plugin_id == "crypto_markets":
            coins = re.sub(r"[^a-z0-9,-]", "", str(p.get("coins") or cfg.get("coins") or "bitcoin,ethereum,solana").lower())
            st, raw = _safe_https_request(f"https://api.coingecko.com/api/v3/simple/price?ids={coins}&vs_currencies=usd,inr")
            if st != 200:
                return {"ok": False, "error": f"Market API failed (HTTP {st})."}
            prices = json.loads(raw)
            return {"ok": True, "summary": f"Live market quotes fetched for {len(prices)} asset(s)", "data": prices}

    except Exception as exc:
        return {"ok": False, "error": str(exc)[:220]}

    return {"ok": False, "error": f"Unsupported plugin '{plugin_id}'."}


def execute_user_plugin(
    user: Dict[str, Any],
    plugin_id: str,
    action: str = "test",
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    pid = str(plugin_id or "").strip()
    store = _get_user_plugins_store(user)
    uid = user.get("id")
    uname = str(user.get("username") or "")

    if pid in store["connected"]:
        cfg = _decrypt_plugin_config(uid, uname, store["connected"][pid].get("config") or {})
        return execute_builtin_plugin(pid, cfg, action=action, params=params)

    if pid in store["custom"]:
        crec = store["custom"][pid]
        sec_plain = ""
        if isinstance(crec.get("secret"), dict) and crec["secret"].get("enc"):
            sec_plain = aura_db.decrypt_user_secret(uid, str(crec["secret"]["enc"]), purpose="plugin_v1")
        return _execute_custom_http(
            base_url=crec.get("base_url", ""),
            method=crec.get("method", "GET"),
            auth_type=crec.get("auth_type", "none"),
            auth_header_name=crec.get("auth_header_name", ""),
            secret_plain=sec_plain,
            payload_data=params,
        )

    return {"ok": False, "error": f"Plugin '{pid}' is not connected on your account."}


def run_chat_connected_plugins(user: Optional[Dict[str, Any]], prompt: str) -> Tuple[List[Dict[str, Any]], str]:
    """
    Checks if the user's chat prompt explicitly triggers any of THEIR connected live plugins
    (via natural keywords or `@plugin_id`). Executes read/live connectors automatically and
    returns structured plugin outputs + brain grounding context.
    """
    if not isinstance(user, dict) or not prompt:
        return [], ""
    store = _get_user_plugins_store(user)
    if not store["connected"] and not store["custom"]:
        return [], ""

    low = str(prompt).lower()
    results: List[Dict[str, Any]] = []
    ctx_lines: List[str] = []

    # 1. Built-in connected plugins (safe auto-read / explicit send)
    for pid, rec in store["connected"].items():
        if not rec.get("enabled", True):
            continue
        spec = PLUGIN_CATALOG_MAP.get(pid)
        if not spec:
            continue
        matched = (f"@{pid}" in low) or any(kw in low for kw in spec.get("keywords", []))
        if not matched:
            continue

        act = "test"
        params: Dict[str, Any] = {}
        if pid == "gmail_email":
            if any(w in low for w in ("send email", "email bhej", "mail to")):
                continue  # require explicit UI confirm for sending email unless called via /api/plugins/execute
            act = "list_inbox"
        elif pid == "github":
            act = "list_issues" if "issue" in low else "list_repos"
        elif pid == "notion":
            act = "search"
            params = {"query": prompt[:80]}
        elif pid == "vercel":
            act = "list_projects"
        elif pid == "cloudflare":
            act = "list_zones"
        elif pid == "linear":
            act = "list_issues"
        elif pid == "rss_news":
            act = "fetch_feed"
        elif pid == "weather_live":
            act = "get_weather"
            m_city = re.search(r"(?:weather|temperature|forecast)\s+(?:in|of|at|for)\s+([a-zA-Z\s]{2,32})", prompt, re.I)
            if m_city:
                params = {"city": m_city.group(1).strip()}
        elif pid == "crypto_markets":
            act = "get_prices"
        elif pid in ("discord", "slack", "telegram"):
            m_msg = re.search(r"(?:send|post)\s+(?:to\s+)?(?:discord|slack|telegram)\s*[:\-]?\s*[\"']?(.{2,300})", prompt, re.I)
            if not m_msg:
                continue
            act = "send_message"
            params = {"message": m_msg.group(1).strip(" \"'")}
        else:
            continue

        res = execute_user_plugin(user, pid, action=act, params=params)
        results.append({"plugin_id": pid, "name": spec["name"], "action": act, **res})
        if res.get("ok"):
            ctx_lines.append(
                f"[LIVE PLUGIN EXECUTED: {spec['name']} ({act})]\n"
                f"Summary: {res.get('summary')}\n"
                f"Live Data: {json.dumps(res.get('data'), default=str)[:1400]}"
            )
        if len(results) >= 2:
            break

    # 2. Custom user-created plugins
    if len(results) < 2:
        for cid, crec in store["custom"].items():
            if not crec.get("enabled", True):
                continue
            kws = [str(k).lower() for k in (crec.get("keywords") or []) if k]
            if (f"@{cid.lower()}" in low) or any(k in low for k in kws):
                res = execute_user_plugin(user, cid, action="run", params={"prompt": prompt[:400]})
                results.append({"plugin_id": cid, "name": crec.get("name", cid), "action": "run", **res})
                if res.get("ok"):
                    ctx_lines.append(
                        f"[LIVE CUSTOM PLUGIN EXECUTED: {crec.get('name', cid)}]\n"
                        f"Summary: {res.get('summary')}\n"
                        f"Live Data: {json.dumps(res.get('data'), default=str)[:1400]}"
                    )
                break

    brain_ctx = ""
    if ctx_lines:
        brain_ctx = (
            "[CONNECTED LIVE PLUGINS OUTPUT — GROUND YOUR ANSWER DIRECTLY IN THIS REAL DATA]\n"
            + "\n\n".join(ctx_lines)
        )
    return results, brain_ctx
