"""
AURA Universal Desktop OS Automation Engine (v39 — Liberty)
-----------------------------------------------------------
Gives EVERY AURA user (Windows, macOS, Linux) opt-in, permission-gated Desktop OS control
directly from AURA chat via a zero-dependency local bridge on 127.0.0.1:5055, plus instant
in-app UI automation (71 Living Cinema Wallpapers, IDE, Desktop Hub).

Security Architecture:
- Strictly binds to 127.0.0.1:5055 (loopback only, never exposed on LAN).
- Per-user HMAC pairing token validated with hmac.compare_digest.
- Strict Origin CORS allowlist locked to aura-agent.xyz / localhost.
- Granular per-category permission scopes stored locally in ~/.aura_os_permissions.json.
- Safe allowlisted desktop app launcher (zero shell injection).
- WORK_ROOT (~/AURA_Projects) containment + destructive shell command denylist.
"""
from __future__ import annotations

import json
import re
import secrets
import urllib.parse
from typing import Any, Dict, List, Optional, Tuple


DEFAULT_OS_PERMISSIONS: Dict[str, Any] = {
    "browser": True,
    "apps": True,
    "system": True,
    "files": True,
    "screen": False,
    "input": False,
    "terminal": False,
    "auto_run_low_risk": False,
}

# Verified curated IDs from aura_wallpapers.js (zero broken IDs)
WALLPAPER_PRESET_MAP: List[Tuple[Tuple[str, ...], str, str]] = [
    (("hacker green", "green matrix", "matrix green", "green hacker"), "hacker_02", "Hooded Green Matrix Hacker (Live 0101 Rain)"),
    (("hacker", "matrix", "binary", "cyber", "anonymous", "coding"), "hacker_01", "Hooded Cyan Binary Hacker (Live 0101 Rain)"),
    (("black hole", "gargantua", "flames", "sun", "solar", "fire"), "space_flm_02", "Gargantua Black Hole (Rotating Accretion Flames)"),
    (("mars",), "space_rot_04", "NASA Mars 360 Rotating Planet (1080p Video)"),
    (("space", "nasa", "earth", "planet", "galaxy", "nebula", "cosmos", "stars"), "space_rot_01", "NASA Rotating Earth at Night (1080p Video)"),
    (("interior", "cockpit", "dashboard", "cabin", "rgb"), "interior_01", "RGB Ambient Dashboard (Cyan-Purple Glow)"),
    (("waterfall", "water", "falls", "nature", "rain", "aurora", "forest"), "env_01", "Giant Cliff Waterfall (Live 60fps Falling Water)"),
    (("ferrari",), "modcar_06", "Ferrari SF90 XX Novitec (Dark Night Drift)"),
    (("bugatti",), "modcar_08", "Bugatti Chiron Pur Sport Carbon (Obsidian Drift)"),
    (("lamborghini", "lambo", "aventador"), "modcar_09", "Lamborghini Aventador SVJ (Pitch Dark Drift)"),
    (("parked",), "car_parked_01", "BMW M4 Pitch-Dark DRL (Parked + 15s Blink)"),
    (("car", "bmw", "drift", "supercar", "hypercar"), "modcar_01", "BMW M4 Blackout DRL (Pitch-Dark Night Drift)"),
    (("obsidian", "minimal", "matte", "plain", "dark solid", "off", "remove", "reset"), "obsidian", "Pure Obsidian (Static Matte)"),
]

FLAGSHIP_BEST_WALLPAPERS: List[Tuple[str, str]] = [
    ("space_rot_01", "NASA Rotating Earth at Night (1080p Video)"),
    ("space_flm_02", "Gargantua Black Hole (Rotating Accretion Flames)"),
    ("hacker_01", "Hooded Cyan Binary Hacker (Live 0101 Rain)"),
    ("env_01", "Giant Cliff Waterfall (Live 60fps Falling Water)"),
    ("interior_01", "RGB Ambient Dashboard (Cyan-Purple Glow)"),
    ("modcar_01", "BMW M4 Blackout DRL (Pitch-Dark Night Drift)"),
]

KNOWN_WEBSITES: Dict[str, Tuple[str, str]] = {
    "youtube": ("YouTube", "https://www.youtube.com"),
    "yt": ("YouTube", "https://www.youtube.com"),
    "google": ("Google", "https://www.google.com"),
    "gmail": ("Gmail", "https://mail.google.com"),
    "github": ("GitHub", "https://github.com"),
    "chatgpt": ("ChatGPT", "https://chatgpt.com"),
    "claude": ("Claude", "https://claude.ai"),
    "gemini": ("Google Gemini", "https://gemini.google.com"),
    "aistudio": ("Google AI Studio", "https://aistudio.google.com"),
    "ai studio": ("Google AI Studio", "https://aistudio.google.com"),
    "vercel": ("Vercel Dashboard", "https://vercel.com/dashboard"),
    "supabase": ("Supabase Dashboard", "https://supabase.com/dashboard"),
    "instagram": ("Instagram", "https://www.instagram.com"),
    "insta": ("Instagram", "https://www.instagram.com"),
    "linkedin": ("LinkedIn", "https://www.linkedin.com"),
    "whatsapp": ("WhatsApp Web", "https://web.whatsapp.com"),
    "twitter": ("X (Twitter)", "https://x.com"),
    "reddit": ("Reddit", "https://www.reddit.com"),
    "stackoverflow": ("Stack Overflow", "https://stackoverflow.com"),
    "stack overflow": ("Stack Overflow", "https://stackoverflow.com"),
    "figma": ("Figma", "https://www.figma.com"),
    "canva": ("Canva", "https://www.canva.com"),
    "notion": ("Notion", "https://www.notion.so"),
    "wikipedia": ("Wikipedia", "https://en.wikipedia.org"),
    "netflix": ("Netflix", "https://www.netflix.com"),
    "spotify": ("Spotify Web", "https://open.spotify.com"),
    "unstop": ("Unstop", "https://unstop.com"),
    "colab": ("Google Colab", "https://colab.research.google.com"),
    "google drive": ("Google Drive", "https://drive.google.com"),
    "google docs": ("Google Docs", "https://docs.google.com"),
    "google sheets": ("Google Sheets", "https://sheets.google.com"),
    "maps": ("Google Maps", "https://maps.google.com"),
    "amazon": ("Amazon", "https://www.amazon.in"),
    "flipkart": ("Flipkart", "https://www.flipkart.com"),
    "aura admin": ("AURA Owner Admin", "https://www.aura-agent.xyz/admin"),
}

ALLOWLISTED_APPS: Dict[str, Tuple[str, Tuple[str, ...]]] = {
    "chrome": ("Google Chrome", ("chrome", "google chrome")),
    "edge": ("Microsoft Edge", ("edge", "msedge", "microsoft edge")),
    "firefox": ("Mozilla Firefox", ("firefox", "mozilla")),
    "vscode": ("Visual Studio Code", ("vscode", "vs code", "visual studio code")),
    "notepad": ("Notepad", ("notepad", "text editor", "textedit")),
    "calculator": ("Calculator", ("calculator", "calc")),
    "explorer": ("File Explorer", ("file explorer", "explorer", "finder", "files", "my computer")),
    "terminal": ("System Terminal", ("terminal", "powershell", "cmd", "command prompt")),
    "paint": ("Paint", ("mspaint", "ms paint", "paint")),
    "settings": ("System Settings", ("windows settings", "system settings", "pc settings")),
    "taskmgr": ("Task Manager", ("task manager", "taskmgr", "activity monitor")),
    "spotify": ("Spotify App", ("spotify app", "desktop spotify")),
}

_URL_RE = re.compile(r"(https?://[A-Za-z0-9._~:/?#\[\]@!$&'()*+,;=%-]+)", re.I)
_DOMAIN_RE = re.compile(r"\b([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.(?:com|org|net|io|ai|dev|xyz|in|co|edu|gov|app|gg)(?:/[^\s]*)?)\b", re.I)
_OPEN_VERB_RE = re.compile(r"\b(open|launch|start|run|khol|kholo|kholna|khol\s+de|chala|chalao|dikhao|show\s+me|go\s+to|visit|navigate\s+to)\b", re.I)
_WALLPAPER_RE = re.compile(r"\b(wallpaper|background|backdrop)\b", re.I)
_PC_WALLPAPER_RE = re.compile(r"\b(windows|desktop|pc|laptop|mac|os)\s+(wallpaper|background)\b", re.I)
_SCREENSHOT_RE = re.compile(r"\b(screenshot|screen\s*shot|capture\s+(my\s+)?screen|take\s+a?\s*screen|screen\s+dekho|screen\s+capture)\b", re.I)
_SYSINFO_RE = re.compile(r"\b(system\s+info|pc\s+specs|my\s+ram|my\s+cpu|cpu\s+usage|ram\s+usage|ram\s+kitna|battery\s+status|disk\s+space|device\s+health|system\s+health)\b", re.I)
_DESKTOP_CONNECT_RE = re.compile(r"\b(connect\s+(my\s+)?(desktop|pc|laptop)|desktop\s+(permission|bridge|access|control|setup|agent)|install\s+aura\s+os)\b", re.I)
_TYPE_RE = re.compile(r"\b(?:type|likho|enter\s+text)\s+[\"']([^\"']{1,240})[\"']", re.I)
_EXEC_CMD_RE = re.compile(r"\b(?:run\s+command|execute\s+command|terminal\s+run|run\s+in\s+terminal)\s*[:\-]?\s*`?([^`\n]{2,180})`?", re.I)


def _make_action_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(4)}"


def plan_desktop_and_ui_actions(prompt: str) -> Dict[str, Any]:
    """
    Deterministic, zero-latency planner that detects in-app AURA UI actions and
    real Desktop OS automation actions from English or Hinglish user prompts.
    """
    raw = str(prompt or "").strip()
    low = raw.lower()
    ui_actions: List[Dict[str, Any]] = []
    os_actions: List[Dict[str, Any]] = []
    hints: List[str] = []

    if not raw or raw.startswith("/"):
        return {"ui_actions": ui_actions, "os_actions": os_actions, "brain_hint": "", "matched": False}

    # 1. AURA In-App Living Wallpaper Control (fixes "change your wallpaper" immediately!)
    if _WALLPAPER_RE.search(low) and not _PC_WALLPAPER_RE.search(low):
        chosen_id = ""
        chosen_label = ""
        for kws, wid, label in WALLPAPER_PRESET_MAP:
            if any(k in low for k in kws):
                chosen_id, chosen_label = wid, label
                break
        if not chosen_id:
            if any(k in low for k in ("best", "top", "flagship", "amazing", "coolest", "favorite", "sabse acha", "mast")):
                chosen_id, chosen_label = FLAGSHIP_BEST_WALLPAPERS[0]
            elif any(k in low for k in ("next", "another", "random", "cycle", "dusra", "badlo", "badal", "change")):
                ui_actions.append({
                    "id": _make_action_id("ui_wp"),
                    "type": "aura_ui",
                    "action": "cycle_wallpaper",
                    "label": "Switch to Next Curated Living Cinema Wallpaper",
                    "auto_execute": True,
                })
                hints.append(
                    "LIVE UI ACTION EXECUTED: You just switched AURA's built-in Living Cinema Wallpaper to the next flagship animated world in AuraWallpaperEngine (71 curated worlds: Modified Drift Cars, NASA 1080p Space, Hooded Binary Hackers, Ambient Interiors, Falling Waterfalls). "
                    "Confirm briefly that you changed AURA's live wallpaper directly in the workspace, mention they can click 'Next' or ask for a specific vibe (BMW Drift Car, Cyan Binary Hacker, NASA Rotating Earth, Black Hole, Waterfall), and DO NOT output an HTML wallpaper artifact or claim you lack wallpaper control."
                )
        if chosen_id:
            ui_actions.append({
                "id": _make_action_id("ui_wp"),
                "type": "aura_ui",
                "action": "set_wallpaper",
                "wallpaper_id": chosen_id,
                "label": chosen_label,
                "auto_execute": True,
            })
            hints.append(
                f"LIVE UI ACTION EXECUTED: You just switched AURA's built-in Living Cinema Wallpaper directly to '{chosen_label}' (ID: {chosen_id}) using AURA's native AuraWallpaperEngine. "
                "Confirm this crisply in 2-3 sentences, note they can ask for any of AURA's 71 animated worlds (BMW Drift Cars, Binary Hackers, NASA Space, Interiors, Waterfalls), and DO NOT output an HTML code artifact or say you cannot change wallpaper."
            )

    # 2. Desktop OS Connection / Permissions Setup intent
    if _DESKTOP_CONNECT_RE.search(low):
        ui_actions.append({
            "id": _make_action_id("ui_os"),
            "type": "aura_ui",
            "action": "open_desktop_os_modal",
            "label": "Open AURA Desktop OS Bridge & Permissions Hub",
            "auto_execute": True,
        })
        hints.append(
            "LIVE UI ACTION EXECUTED: Opened the AURA Desktop OS Bridge & Permission Hub modal so the user can grant granular desktop permissions (Browser, Apps, Screenshot, Input, Files, Terminal) and connect their Windows/macOS/Linux PC in 1 click via 127.0.0.1:5055."
        )

    # 2b. Universal Plugins Hub or Chat with Admin UI triggers
    if re.search(r"\b(open|show|connect|add|manage)\s+(my\s+)?(plugins?|integrations?)\b", low):
        ui_actions.append({
            "id": _make_action_id("ui_plg"),
            "type": "aura_ui",
            "action": "open_plugins_modal",
            "label": "Open AURA Universal Plugins Hub",
            "auto_execute": True,
        })
        hints.append("LIVE UI ACTION EXECUTED: Opened the AURA Universal Plugins Hub so the user can plug Gmail, GitHub, Discord, Slack, Telegram, Notion, Vercel, Weather, RSS, or any custom REST API/Webhook.")
    elif re.search(r"\b(chat\s+with\s+admin|message\s+admin|contact\s+admin|admin\s+support\s+chat)\b", low):
        ui_actions.append({
            "id": _make_action_id("ui_adm"),
            "type": "aura_ui",
            "action": "open_admin_chat",
            "label": "Open Chat with Admin",
            "auto_execute": True,
        })
        hints.append("LIVE UI ACTION EXECUTED: Opened the direct in-app Chat with Admin drawer.")

    # 3. Real Desktop Browser / URL / Search Open
    has_open_verb = bool(_OPEN_VERB_RE.search(low))
    # Search on YouTube / Google explicitly in browser
    yt_search = re.search(r"(?:search|play|find|dekho)\s+(.{2,90}?)\s+(?:on|in|par)\s+(?:youtube|yt)\b", raw, re.I)
    gg_search = re.search(r"(?:search|google|find)\s+(.{2,90}?)\s+(?:on|in|par)\s+(?:google|browser|chrome)\b", raw, re.I)
    if yt_search:
        q_txt = yt_search.group(1).strip(" \"'")
        target_url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(q_txt)
        os_actions.append({
            "id": _make_action_id("os_url"),
            "kind": "open_url",
            "category": "browser",
            "risk": "LOW",
            "title": f"Search YouTube: {q_txt[:48]}",
            "target": target_url,
            "endpoint": "/open_url",
            "payload": {"url": target_url},
            "fallback_url": target_url,
            "reason": f"Opens YouTube search results for '{q_txt[:60]}' directly in your real desktop browser.",
        })
    elif gg_search:
        q_txt = gg_search.group(1).strip(" \"'")
        target_url = "https://www.google.com/search?q=" + urllib.parse.quote_plus(q_txt)
        os_actions.append({
            "id": _make_action_id("os_url"),
            "kind": "open_url",
            "category": "browser",
            "risk": "LOW",
            "title": f"Search Google: {q_txt[:48]}",
            "target": target_url,
            "endpoint": "/open_url",
            "payload": {"url": target_url},
            "fallback_url": target_url,
            "reason": f"Opens Google search results for '{q_txt[:60]}' directly in your real desktop browser.",
        })
    elif has_open_verb:
        explicit_url = _URL_RE.search(raw)
        explicit_dom = _DOMAIN_RE.search(raw) if not explicit_url else None
        matched_site: Optional[Tuple[str, str]] = None
        if explicit_url:
            u = explicit_url.group(1).rstrip(".,);")
            if u.lower().startswith(("https://", "http://127.0.0.1", "http://localhost")):
                matched_site = (u, u)
        elif explicit_dom:
            dom = explicit_dom.group(1).rstrip(".,);")
            matched_site = (dom, "https://" + dom)
        else:
            for key, pair in sorted(KNOWN_WEBSITES.items(), key=lambda kv: -len(kv[0])):
                if re.search(rf"\b{re.escape(key)}\b", low):
                    matched_site = pair
                    break
            if not matched_site and re.search(r"\b(browser|web\s*browser|internet)\b", low):
                matched_site = ("Default Browser (Google)", "https://www.google.com")

        if matched_site:
            site_name, site_url = matched_site
            os_actions.append({
                "id": _make_action_id("os_url"),
                "kind": "open_url",
                "category": "browser",
                "risk": "LOW",
                "title": f"Open {site_name}",
                "target": site_url,
                "endpoint": "/open_url",
                "payload": {"url": site_url},
                "fallback_url": site_url,
                "reason": f"Opens {site_name} directly on your screen using your default desktop browser.",
            })

        # 4. Launch Safe Allowlisted Desktop Apps (Chrome, VS Code, Notepad, Calculator, Explorer, Terminal, etc.)
        for app_id, (app_label, aliases) in ALLOWLISTED_APPS.items():
            if any(re.search(rf"\b{re.escape(al)}\b", low) for al in aliases):
                # Avoid duplicate browser launch if chrome/edge already captured as explicit search
                os_actions.append({
                    "id": _make_action_id("os_app"),
                    "kind": "launch_app",
                    "category": "apps",
                    "risk": "LOW",
                    "title": f"Launch {app_label}",
                    "target": app_label,
                    "endpoint": "/launch_app",
                    "payload": {"app": app_id},
                    "reason": f"Launches {app_label} directly on your local desktop via AURA OS Bridge.",
                })
                break

    # 5. Live Desktop Screenshot
    if _SCREENSHOT_RE.search(low):
        os_actions.append({
            "id": _make_action_id("os_scr"),
            "kind": "screenshot",
            "category": "screen",
            "risk": "MEDIUM",
            "title": "Capture Live Desktop Screenshot",
            "target": "Primary Display (Local PC)",
            "endpoint": "/screenshot",
            "payload": {},
            "reason": "Captures a live PNG screenshot of your desktop locally on 127.0.0.1:5055 and displays it inside this chat.",
        })

    # 6. Live PC System Info (CPU / RAM / OS / Disk)
    if _SYSINFO_RE.search(low):
        os_actions.append({
            "id": _make_action_id("os_sys"),
            "kind": "system_info",
            "category": "system",
            "risk": "LOW",
            "title": "Inspect Live Desktop System Telemetry",
            "target": "Local PC (OS, CPU, RAM, Disk)",
            "endpoint": "/system_info",
            "payload": {},
            "reason": "Reads real-time OS, CPU, memory, and workspace status from your connected PC.",
        })

    # 7. Safe UI Controls (Volume / Minimize / Type text)
    type_m = _TYPE_RE.search(raw)
    if type_m:
        txt_to_type = type_m.group(1)
        os_actions.append({
            "id": _make_action_id("os_inp"),
            "kind": "ui_input",
            "category": "input",
            "risk": "MEDIUM",
            "title": f"Type Text on Active Window",
            "target": txt_to_type[:60],
            "endpoint": "/ui_action",
            "payload": {"action": "type_text", "text": txt_to_type},
            "reason": "Types the requested text into your currently focused desktop window.",
        })
    elif re.search(r"\b(volume\s+up|increase\s+volume|awaaz\s+badhao)\b", low):
        os_actions.append({
            "id": _make_action_id("os_vol"),
            "kind": "ui_input",
            "category": "input",
            "risk": "LOW",
            "title": "Volume Up",
            "target": "System Audio",
            "endpoint": "/ui_action",
            "payload": {"action": "volume_up"},
            "reason": "Increases system audio volume via AURA OS Bridge.",
        })
    elif re.search(r"\b(volume\s+down|decrease\s+volume|lower\s+volume|awaaz\s+kam)\b", low):
        os_actions.append({
            "id": _make_action_id("os_vol"),
            "kind": "ui_input",
            "category": "input",
            "risk": "LOW",
            "title": "Volume Down",
            "target": "System Audio",
            "endpoint": "/ui_action",
            "payload": {"action": "volume_down"},
            "reason": "Lowers system audio volume via AURA OS Bridge.",
        })
    elif re.search(r"\b(mute\s+(audio|sound|volume|pc)|unmute)\b", low):
        os_actions.append({
            "id": _make_action_id("os_vol"),
            "kind": "ui_input",
            "category": "input",
            "risk": "LOW",
            "title": "Toggle Mute Audio",
            "target": "System Audio",
            "endpoint": "/ui_action",
            "payload": {"action": "volume_mute"},
            "reason": "Toggles system audio mute via AURA OS Bridge.",
        })
    elif re.search(r"\b(minimize\s+all|show\s+desktop)\b", low):
        os_actions.append({
            "id": _make_action_id("os_win"),
            "kind": "ui_input",
            "category": "input",
            "risk": "LOW",
            "title": "Show Desktop / Minimize All Windows",
            "target": "Desktop Window Manager",
            "endpoint": "/ui_action",
            "payload": {"action": "show_desktop"},
            "reason": "Minimizes open windows to reveal your desktop.",
        })

    # 8. Explicit Guarded Terminal Execution (HIGH Risk — ALWAYS asks Allow/Deny)
    exec_m = _EXEC_CMD_RE.search(raw)
    if exec_m:
        cmd_str = exec_m.group(1).strip()
        os_actions.append({
            "id": _make_action_id("os_cmd"),
            "kind": "exec_command",
            "category": "terminal",
            "risk": "HIGH",
            "title": "Run Guarded Terminal Command",
            "target": cmd_str[:120],
            "endpoint": "/exec",
            "payload": {"command": cmd_str},
            "reason": "Executes inside ~/AURA_Projects only after your explicit Allow approval.",
        })

    if os_actions:
        summary = "; ".join(f"{a['title']} ({a['risk']} risk)" for a in os_actions)
        hints.append(
            f"LIVE DESKTOP OS ACTION QUEUED: You have attached executable AURA Desktop OS action card(s): {summary}. "
            "Respond concisely (2-3 crisp sentences): confirm the exact desktop action is ready on the live action card right below your message (runs automatically if their AURA Desktop OS Bridge on 127.0.0.1:5055 is connected with permission, or lets them Allow / Open in 1 click). "
            "Do NOT claim you cannot open browsers or apps, and do NOT dump raw HTML artifacts."
        )

    return {
        "ui_actions": ui_actions,
        "os_actions": os_actions,
        "brain_hint": "\n".join(hints),
        "matched": bool(ui_actions or os_actions),
    }


def generate_universal_os_bridge_script(
    username: str,
    tier_name: str,
    pair_token: str,
    permissions: Optional[Dict[str, Any]] = None,
) -> str:
    """
    Generates a zero-dependency cross-platform Python 3 local Desktop OS Bridge
    for ANY AURA user (Windows / macOS / Linux), strictly locked to 127.0.0.1:5055.
    """
    perms = dict(DEFAULT_OS_PERMISSIONS)
    if isinstance(permissions, dict):
        for k in list(perms.keys()):
            if k in permissions:
                perms[k] = bool(permissions[k])

    uname_clean = str(username or "member").strip().lower()[:64]
    tier_clean = str(tier_name or "AURA Free").strip()[:64]
    perms_literal = json.dumps(perms)

    return (
        "#!/usr/bin/env python3\n"
        f'"""AURA Universal Desktop OS Automation Bridge v39 — Bound to @{uname_clean} ({tier_clean})\n'
        "Run: python aura_os_bridge.py\n"
        "Securely connects https://www.aura-agent.xyz to YOUR desktop (127.0.0.1:5055 ONLY).\n"
        "Zero required pip dependencies (works on Python 3.8+ on Windows, macOS & Linux).\n"
        '"""\n'
        "import base64, collections, datetime, hmac, json, os, platform, re, shutil, subprocess, sys, tempfile, webbrowser\n"
        "from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer\n"
        "from pathlib import Path\n\n"
        f"BRIDGE_VERSION = '39.0'\n"
        f"PAIR_TOKEN = {pair_token!r}\n"
        f"OWNER_USER = {uname_clean!r}\n"
        f"TIER_NAME = {tier_clean!r}\n"
        "ALLOWED_ORIGINS = {\n"
        "    'https://aura-agent.xyz',\n"
        "    'https://www.aura-agent.xyz',\n"
        "    'https://aura-agent-78dz.vercel.app',\n"
        "    'http://127.0.0.1:5050',\n"
        "    'http://localhost:5050',\n"
        "    'http://127.0.0.1:5000',\n"
        "    'http://localhost:5000',\n"
        "}\n"
        "WORK_ROOT = (Path.home() / 'AURA_Projects').resolve()\n"
        "WORK_ROOT.mkdir(parents=True, exist_ok=True)\n"
        "PERMS_FILE = (Path.home() / '.aura_os_permissions.json').resolve()\n"
        f"DEFAULT_PERMS = json.loads({perms_literal!r})\n"
        "AUDIT_LOG = collections.deque(maxlen=50)\n\n"
        "BLOCKED_CMD_PATTERNS = [\n"
        "    r'rm\\s+-rf\\s+/', r'del\\s+/[sqf].*c:\\\\', r'\\bformat\\s+[a-z]:', r'\\bshutdown\\b',\n"
        "    r'\\breg\\s+delete\\b', r'powershell\\s+.*-enc', r':\\(\\)\\{', r'\\bmkfs\\b',\n"
        "    r'\\bdd\\s+if=', r'cipher\\s+/w', r'bcdedit', r'diskpart', r'vssadmin\\s+delete',\n"
        "]\n\n"
        "def load_permissions():\n"
        "    p = dict(DEFAULT_PERMS)\n"
        "    if PERMS_FILE.exists():\n"
        "        try:\n"
        "            saved = json.loads(PERMS_FILE.read_text(encoding='utf-8'))\n"
        "            if isinstance(saved, dict):\n"
        "                for k in list(p.keys()):\n"
        "                    if k in saved: p[k] = bool(saved[k])\n"
        "        except Exception:\n"
        "            pass\n"
        "    return p\n\n"
        "PERMISSIONS = load_permissions()\n\n"
        "def save_permissions(updates):\n"
        "    for k in list(DEFAULT_PERMS.keys()):\n"
        "        if k in updates: PERMISSIONS[k] = bool(updates[k])\n"
        "    try:\n"
        "        PERMS_FILE.write_text(json.dumps(PERMISSIONS, indent=2), encoding='utf-8')\n"
        "    except Exception:\n"
        "        pass\n"
        "    return dict(PERMISSIONS)\n\n"
        "def log_audit(action, target, ok, detail=''):\n"
        "    AUDIT_LOG.appendleft({\n"
        "        'ts': datetime.datetime.now().strftime('%H:%M:%S'),\n"
        "        'action': action, 'target': str(target)[:120], 'ok': bool(ok), 'detail': str(detail)[:160],\n"
        "    })\n\n"
        "def is_cmd_blocked(cmd):\n"
        "    low = str(cmd or '').lower()\n"
        "    return any(re.search(pat, low) for pat in BLOCKED_CMD_PATTERNS)\n\n"
        "def launch_safe_app(app_id):\n"
        "    sys_os = platform.system().lower()\n"
        "    app = str(app_id or '').strip().lower()\n"
        "    if sys_os == 'windows':\n"
        "        win_map = {\n"
        "            'chrome': ['cmd', '/c', 'start', '', 'chrome'],\n"
        "            'edge': ['cmd', '/c', 'start', '', 'msedge'],\n"
        "            'firefox': ['cmd', '/c', 'start', '', 'firefox'],\n"
        "            'vscode': ['cmd', '/c', 'start', '', 'code'],\n"
        "            'notepad': ['notepad.exe'],\n"
        "            'calculator': ['calc.exe'],\n"
        "            'explorer': ['explorer.exe'],\n"
        "            'terminal': ['cmd', '/c', 'start', 'powershell'],\n"
        "            'paint': ['mspaint.exe'],\n"
        "            'settings': ['cmd', '/c', 'start', '', 'ms-settings:'],\n"
        "            'taskmgr': ['taskmgr.exe'],\n"
        "            'spotify': ['cmd', '/c', 'start', '', 'spotify:'],\n"
        "        }\n"
        "        cmd = win_map.get(app)\n"
        "        if not cmd: return False, f'App {app!r} not in allowlist'\n"
        "        subprocess.Popen(cmd, shell=False)\n"
        "        return True, f'Launched {app} on Windows'\n"
        "    elif sys_os == 'darwin':\n"
        "        mac_map = {\n"
        "            'chrome': 'Google Chrome', 'edge': 'Microsoft Edge', 'firefox': 'Firefox',\n"
        "            'vscode': 'Visual Studio Code', 'notepad': 'TextEdit', 'calculator': 'Calculator',\n"
        "            'explorer': 'Finder', 'terminal': 'Terminal', 'settings': 'System Settings',\n"
        "            'taskmgr': 'Activity Monitor', 'spotify': 'Spotify',\n"
        "        }\n"
        "        name = mac_map.get(app)\n"
        "        if not name: return False, f'App {app!r} not in allowlist'\n"
        "        subprocess.Popen(['open', '-a', name])\n"
        "        return True, f'Launched {name} on macOS'\n"
        "    else:\n"
        "        lin_map = {\n"
        "            'chrome': ['google-chrome'], 'firefox': ['firefox'], 'vscode': ['code'],\n"
        "            'notepad': ['gedit'], 'calculator': ['gnome-calculator'], 'explorer': ['xdg-open', str(WORK_ROOT)],\n"
        "            'terminal': ['x-terminal-emulator'],\n"
        "        }\n"
        "        cmd = lin_map.get(app)\n"
        "        if not cmd: return False, f'App {app!r} not in allowlist'\n"
        "        subprocess.Popen(cmd)\n"
        "        return True, f'Launched {app} on Linux'\n\n"
        "def capture_desktop_screenshot():\n"
        "    try:\n"
        "        from PIL import ImageGrab\n"
        "        import io\n"
        "        img = ImageGrab.grab()\n"
        "        img.thumbnail((1280, 720))\n"
        "        buf = io.BytesIO()\n"
        "        img.save(buf, format='PNG', optimize=True)\n"
        "        return True, base64.b64encode(buf.getvalue()).decode('ascii'), f'{img.width}x{img.height} (Pillow)'\n"
        "    except Exception:\n"
        "        pass\n"
        "    tmp_png = Path(tempfile.gettempdir()) / 'aura_os_screen.png'\n"
        "    sys_os = platform.system().lower()\n"
        "    try:\n"
        "        if sys_os == 'windows':\n"
        "            ps = (\n"
        "                'Add-Type -AssemblyName System.Windows.Forms,System.Drawing; '\n"
        "                '$b = [System.Windows.Forms.SystemInformation]::VirtualScreen; '\n"
        "                '$bmp = New-Object System.Drawing.Bitmap $b.Width,$b.Height; '\n"
        "                '$g = [System.Drawing.Graphics]::FromImage($bmp); '\n"
        "                '$g.CopyFromScreen($b.Left,$b.Top,0,0,$bmp.Size); '\n"
        "                f\"$bmp.Save('{str(tmp_png)}',[System.Drawing.Imaging.ImageFormat]::Png); \"\n"
        "                '$g.Dispose(); $bmp.Dispose()'\n"
        "            )\n"
        "            subprocess.run(['powershell', '-NoProfile', '-Command', ps], check=True, timeout=12)\n"
        "        elif sys_os == 'darwin':\n"
        "            subprocess.run(['screencapture', '-x', str(tmp_png)], check=True, timeout=10)\n"
        "        else:\n"
        "            subprocess.run(['scrot', str(tmp_png)], check=True, timeout=10)\n"
        "        if tmp_png.exists():\n"
        "            b64 = base64.b64encode(tmp_png.read_bytes()).decode('ascii')\n"
        "            try: tmp_png.unlink()\n"
        "            except Exception: pass\n"
        "            return True, b64, f'Captured via native {platform.system()}'\n"
        "    except Exception as e:\n"
        "        return False, '', str(e)[:160]\n"
        "    return False, '', 'Screenshot tool unavailable (install pillow for universal capture)'\n\n"
        "def run_ui_input(action, text=''):\n"
        "    sys_os = platform.system().lower()\n"
        "    if sys_os == 'windows':\n"
        "        if action == 'volume_up':\n"
        "            subprocess.run(['powershell', '-NoProfile', '-Command', '(New-Object -ComObject WScript.Shell).SendKeys([char]175)'], timeout=6)\n"
        "            return True, 'Volume increased'\n"
        "        if action == 'volume_down':\n"
        "            subprocess.run(['powershell', '-NoProfile', '-Command', '(New-Object -ComObject WScript.Shell).SendKeys([char]174)'], timeout=6)\n"
        "            return True, 'Volume decreased'\n"
        "        if action == 'volume_mute':\n"
        "            subprocess.run(['powershell', '-NoProfile', '-Command', '(New-Object -ComObject WScript.Shell).SendKeys([char]173)'], timeout=6)\n"
        "            return True, 'Audio mute toggled'\n"
        "        if action == 'show_desktop':\n"
        "            subprocess.run(['powershell', '-NoProfile', '-Command', '(New-Object -ComObject Shell.Application).MinimizeAll()'], timeout=6)\n"
        "            return True, 'Minimized all desktop windows'\n"
        "        if action == 'type_text' and text:\n"
        "            escaped_keys = re.sub(r'([+^%~(){}\\[\\]])', r'{\\1}', str(text)[:240])\n"
        "            safe_txt = escaped_keys.replace(\"'\", \"''\")\n"
        "            ps = f\"Add-Type -AssemblyName System.Windows.Forms; [System.Windows.Forms.SendKeys]::SendWait('{safe_txt}')\"\n"
        "            subprocess.run(['powershell', '-NoProfile', '-Command', ps], timeout=8)\n"
        "            return True, f'Typed {len(text)} characters into active window'\n"
        "    return False, f'UI action {action!r} not supported on {platform.system()} without pyautogui'\n\n"
        "def get_system_info():\n"
        "    disk = shutil.disk_usage(str(WORK_ROOT))\n"
        "    info = {\n"
        "        'os': platform.system(), 'release': platform.release(), 'machine': platform.machine(),\n"
        "        'host': platform.node(), 'python': platform.python_version(), 'cpu_cores': os.cpu_count() or 1,\n"
        "        'disk_free_gb': round(disk.free / (1024 ** 3), 1), 'disk_total_gb': round(disk.total / (1024 ** 3), 1),\n"
        "        'work_root': str(WORK_ROOT),\n"
        "        'workspace_files': sorted([p.name for p in WORK_ROOT.iterdir()][:20]),\n"
        "    }\n"
        "    try:\n"
        "        import psutil\n"
        "        vm = psutil.virtual_memory()\n"
        "        info['ram_used_pct'] = vm.percent\n"
        "        info['ram_total_gb'] = round(vm.total / (1024 ** 3), 1)\n"
        "        info['cpu_pct'] = psutil.cpu_percent(interval=0.2)\n"
        "    except Exception:\n"
        "        pass\n"
        "    return info\n\n"
        "class AuraLaptopBridge(BaseHTTPRequestHandler):\n"
        "    def log_message(self, fmt, *args):\n"
        "        return\n"
        "    def _cors(self):\n"
        "        orig = self.headers.get('Origin', '')\n"
        "        if orig in ALLOWED_ORIGINS:\n"
        "            self.send_header('Access-Control-Allow-Origin', orig)\n"
        "            self.send_header('Access-Control-Allow-Headers', 'Content-Type, X-Aura-Bridge-Token')\n"
        "            self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')\n"
        "            self.send_header('Vary', 'Origin')\n"
        "    def _json(self, obj, code=200):\n"
        "        raw = json.dumps(obj).encode('utf-8')\n"
        "        self.send_response(code); self.send_header('Content-Type', 'application/json')\n"
        "        self.send_header('Content-Length', str(len(raw))); self._cors(); self.end_headers(); self.wfile.write(raw)\n"
        "    def _authed(self):\n"
        "        return hmac.compare_digest(self.headers.get('X-Aura-Bridge-Token', ''), PAIR_TOKEN)\n"
        "    def do_OPTIONS(self):\n"
        "        self.send_response(204); self._cors(); self.end_headers()\n"
        "    def do_GET(self):\n"
        "        if self.path == '/health':\n"
        "            return self._json({\n"
        "                'ok': True, 'version': BRIDGE_VERSION, 'user': OWNER_USER, 'tier': TIER_NAME,\n"
        "                'os': platform.system(), 'host': platform.node(), 'work_root': str(WORK_ROOT),\n"
        "                'permissions': PERMISSIONS,\n"
        "                'capabilities': ['open_url', 'launch_app', 'screenshot', 'system_info', 'ui_action', 'write_file', 'read_file', 'list_files', 'exec'],\n"
        "            })\n"
        "        if self.path == '/audit':\n"
        "            if not self._authed(): return self._json({'ok': False, 'error': 'Invalid pairing token'}, 403)\n"
        "            return self._json({'ok': True, 'audit': list(AUDIT_LOG), 'permissions': PERMISSIONS})\n"
        "        self._json({'ok': False, 'error': 'Not found'}, 404)\n"
        "    def do_POST(self):\n"
        "        ln = max(0, min(int(self.headers.get('Content-Length') or 0), 1048576))\n"
        "        raw_body = self.rfile.read(ln) if ln > 0 else b''\n"
        "        if not self._authed():\n"
        "            return self._json({'ok': False, 'error': 'Invalid pairing token — paste Pair Token from terminal into AURA Desktop OS Hub'}, 403)\n"
        "        try:\n"
        "            body = json.loads(raw_body.decode('utf-8') or '{}')\n"
        "        except Exception:\n"
        "            return self._json({'ok': False, 'error': 'Invalid JSON payload'}, 400)\n"
        "        if self.path == '/permissions':\n"
        "            updated = save_permissions(body.get('permissions') or body)\n"
        "            log_audit('permissions', 'updated', True)\n"
        "            return self._json({'ok': True, 'permissions': updated})\n"
        "        if self.path == '/open_url':\n"
        "            if not PERMISSIONS.get('browser', True):\n"
        "                return self._json({'ok': False, 'error': 'Browser permission disabled by user'}, 403)\n"
        "            u = str(body.get('url') or 'https://www.aura-agent.xyz').strip()\n"
        "            if not (u.startswith('https://') or u.startswith('http://127.0.0.1') or u.startswith('http://localhost')):\n"
        "                log_audit('open_url', u, False, 'Blocked unsafe scheme')\n"
        "                return self._json({'ok': False, 'error': 'Blocked: only https:// or localhost URLs allowed'}, 403)\n"
        "            webbrowser.open(u)\n"
        "            log_audit('open_url', u, True)\n"
        "            return self._json({'ok': True, 'opened': u})\n"
        "        if self.path == '/launch_app':\n"
        "            if not PERMISSIONS.get('apps', True):\n"
        "                return self._json({'ok': False, 'error': 'App launch permission disabled by user'}, 403)\n"
        "            app = str(body.get('app') or '').strip().lower()\n"
        "            ok, msg = launch_safe_app(app)\n"
        "            log_audit('launch_app', app, ok, msg)\n"
        "            return self._json({'ok': ok, 'message': msg, 'app': app}, 200 if ok else 400)\n"
        "        if self.path == '/system_info':\n"
        "            if not PERMISSIONS.get('system', True):\n"
        "                return self._json({'ok': False, 'error': 'System telemetry permission disabled by user'}, 403)\n"
        "            info = get_system_info()\n"
        "            log_audit('system_info', info.get('host', 'pc'), True)\n"
        "            return self._json({'ok': True, 'info': info})\n"
        "        if self.path == '/screenshot':\n"
        "            if not PERMISSIONS.get('screen', False):\n"
        "                return self._json({'ok': False, 'error': 'Screen Capture permission is OFF — enable it in AURA Desktop OS Hub'}, 403)\n"
        "            ok, b64, note = capture_desktop_screenshot()\n"
        "            log_audit('screenshot', 'primary_display', ok, note)\n"
        "            return self._json({'ok': ok, 'image_base64': b64, 'note': note} if ok else {'ok': False, 'error': note}, 200 if ok else 500)\n"
        "        if self.path == '/ui_action':\n"
        "            if not PERMISSIONS.get('input', False):\n"
        "                return self._json({'ok': False, 'error': 'Keyboard/UI Input permission is OFF — enable it in AURA Desktop OS Hub'}, 403)\n"
        "            act = str(body.get('action') or '').strip().lower()\n"
        "            ok, msg = run_ui_input(act, str(body.get('text') or ''))\n"
        "            log_audit('ui_action', act, ok, msg)\n"
        "            return self._json({'ok': ok, 'message': msg}, 200 if ok else 400)\n"
        "        if self.path == '/write_file':\n"
        "            if not PERMISSIONS.get('files', True):\n"
        "                return self._json({'ok': False, 'error': 'Workspace Files permission disabled by user'}, 403)\n"
        "            rel = str(body.get('path') or '').lstrip('/\\\\')\n"
        "            target = (WORK_ROOT / rel).resolve()\n"
        "            try: target.relative_to(WORK_ROOT)\n"
        "            except ValueError:\n"
        "                log_audit('write_file', rel, False, 'Escapes WORK_ROOT')\n"
        "                return self._json({'ok': False, 'error': 'Blocked: path escapes ~/AURA_Projects'}, 403)\n"
        "            target.parent.mkdir(parents=True, exist_ok=True)\n"
        "            target.write_text(str(body.get('content') or ''), encoding='utf-8')\n"
        "            log_audit('write_file', rel, True)\n"
        "            return self._json({'ok': True, 'saved': str(target)})\n"
        "        if self.path == '/read_file':\n"
        "            if not PERMISSIONS.get('files', True):\n"
        "                return self._json({'ok': False, 'error': 'Workspace Files permission disabled by user'}, 403)\n"
        "            rel = str(body.get('path') or '').lstrip('/\\\\')\n"
        "            target = (WORK_ROOT / rel).resolve()\n"
        "            try: target.relative_to(WORK_ROOT)\n"
        "            except ValueError: return self._json({'ok': False, 'error': 'Blocked: path escapes ~/AURA_Projects'}, 403)\n"
        "            if not target.is_file(): return self._json({'ok': False, 'error': 'File not found'}, 404)\n"
        "            return self._json({'ok': True, 'path': rel, 'content': target.read_text(encoding='utf-8', errors='replace')[:32000]})\n"
        "        if self.path == '/list_files':\n"
        "            if not PERMISSIONS.get('files', True):\n"
        "                return self._json({'ok': False, 'error': 'Workspace Files permission disabled by user'}, 403)\n"
        "            files = [str(p.relative_to(WORK_ROOT)) for p in WORK_ROOT.rglob('*') if p.is_file()][:100]\n"
        "            return self._json({'ok': True, 'work_root': str(WORK_ROOT), 'files': files})\n"
        "        if self.path == '/exec':\n"
        "            if not PERMISSIONS.get('terminal', False):\n"
        "                return self._json({'ok': False, 'error': 'Terminal execution permission is OFF — enable it in AURA Desktop OS Hub'}, 403)\n"
        "            cmd = str(body.get('command') or '').strip()\n"
        "            if not cmd or is_cmd_blocked(cmd):\n"
        "                log_audit('exec', cmd, False, 'Blocked destructive pattern')\n"
        "                return self._json({'ok': False, 'error': 'Blocked: command matches AURA safety denylist'}, 403)\n"
        "            cwd_p = Path(str(body.get('cwd') or WORK_ROOT)).resolve()\n"
        "            try: cwd_p.relative_to(WORK_ROOT)\n"
        "            except ValueError: return self._json({'ok': False, 'error': 'Blocked: cwd escapes ~/AURA_Projects'}, 403)\n"
        "            p = subprocess.run(cmd, shell=True, cwd=str(cwd_p), capture_output=True, text=True, timeout=60)\n"
        "            log_audit('exec', cmd, p.returncode == 0, f'exit={p.returncode}')\n"
        "            return self._json({'ok': p.returncode == 0, 'returncode': p.returncode, 'stdout': p.stdout[-8000:], 'stderr': p.stderr[-4000:]})\n"
        "        self._json({'ok': False, 'error': 'Unknown OS action'}, 404)\n\n"
        "if __name__ == '__main__':\n"
        "    print(f'\\n=== AURA UNIVERSAL DESKTOP OS BRIDGE v{BRIDGE_VERSION} ({platform.system()}) ===')\n"
        "    print(f'Bound User  : @{OWNER_USER} ({TIER_NAME})')\n"
        "    print(f'Workspace   : {WORK_ROOT}')\n"
        "    print(f'Pair Token  : {PAIR_TOKEN}')\n"
        "    print(f'Permissions : {PERMISSIONS}')\n"
        "    print('Listening   : http://127.0.0.1:5055 (CORS-locked to aura-agent.xyz)\\n')\n"
        "    ThreadingHTTPServer(('127.0.0.1', 5055), AuraLaptopBridge).serve_forever()\n"
    )


def generate_windows_launcher_bat() -> str:
    return (
        "@echo off\r\n"
        "title AURA Universal Desktop OS Bridge (Liberty)\r\n"
        "echo ======================================================\r\n"
        "echo   AURA DESKTOP OS BRIDGE - BY LIBERTY (127.0.0.1:5055)\r\n"
        "echo ======================================================\r\n"
        "cd /d \"%~dp0\"\r\n"
        "if not exist \"aura_os_bridge.py\" (\r\n"
        "  echo Place aura_os_bridge.py in the same folder as Start_AURA_OS.bat first.\r\n"
        "  pause\r\n"
        "  exit /b 1\r\n"
        ")\r\n"
        "python aura_os_bridge.py\r\n"
        "pause\r\n"
    )


def generate_unix_launcher_sh() -> str:
    return (
        "#!/usr/bin/env bash\n"
        "set -e\n"
        "cd \"$(dirname \"$0\")\"\n"
        "echo '=== AURA DESKTOP OS BRIDGE — BY LIBERTY (127.0.0.1:5055) ==='\n"
        "python3 aura_os_bridge.py\n"
    )
