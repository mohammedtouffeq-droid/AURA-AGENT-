"""
AURA v39 Universal Desktop OS Automation & Chat Bug-Fix Verification Suite
--------------------------------------------------------------------------
Verifies:
1. Natural-language planner (English + Hinglish) for Wallpapers, Browser, Apps,
   Screenshots, System Telemetry, UI Input, and Guarded Terminal commands.
2. Web-search intent gating (blocks irrelevant citations on greetings, wallpapers,
   and local OS actions) + context-aware smart follow-ups.
3. Free-for-all-users API endpoints (/api/desktop/os_bridge.py, .bat, .sh, /plan)
   while keeping legacy /api/desktop/companion.py rank gate intact.
4. Live end-to-end execution of the GENERATED aura_os_bridge.py server on an
   ephemeral loopback port (auth, CORS, permissions, path containment, URL scheme
   enforcement, destructive shell denylist, system_info, audit trail).
5. Frontend index.html & sw.js integration + zero pictographic emoji audit.
"""
from __future__ import annotations

import http.client
import json
import os
import re
import secrets
import tempfile
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

import aura_db
import aura_desktop_os
import aura_research
import aura_web
from aura_web import make_server


REPO_ROOT = Path(__file__).resolve().parent


def _start_test_web_server():
    server = make_server("127.0.0.1", 0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    uname = f"freeos_{secrets.token_hex(4)}"
    reg = aura_db.register_user(uname, f"Pass_{secrets.token_hex(6)}!9")
    assert reg.get("success"), reg
    return server, port, uname, reg["token"]


def _http_call(port: int, method: str, path: str, body=None, token: str | None = None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    raw_body = None
    if body is not None:
        raw_body = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    conn.request(method, path, body=raw_body, headers=headers)
    resp = conn.getresponse()
    raw = resp.read().decode("utf-8", errors="replace")
    hdrs = {k.lower(): v for k, v in resp.getheaders()}
    conn.close()
    return resp.status, raw, hdrs


# ---------------------------------------------------------------------------
# 1. Deterministic Planner Tests (English + Hinglish)
# ---------------------------------------------------------------------------
def test_planner_wallpaper_and_hinglish_desktop_commands():
    # Exact live user prompt that previously failed in v38!
    wp = aura_desktop_os.plan_desktop_and_ui_actions(
        "bro change your wallpaper broo and please keep the best one right now"
    )
    assert wp["matched"] is True
    assert len(wp["ui_actions"]) == 1
    assert wp["ui_actions"][0]["action"] == "set_wallpaper"
    assert wp["ui_actions"][0]["wallpaper_id"] == "space_rot_01"
    assert wp["os_actions"] == []
    assert "DO NOT output an HTML" in wp["brain_hint"]

    wp_hack = aura_desktop_os.plan_desktop_and_ui_actions("switch wallpaper to cyan binary hacker")
    assert wp_hack["ui_actions"][0]["wallpaper_id"] == "hacker_01"

    wp_next = aura_desktop_os.plan_desktop_and_ui_actions("change wallpaper to next")
    assert wp_next["ui_actions"][0]["action"] == "cycle_wallpaper"

    # Hinglish browser open ("browser kholo")
    br = aura_desktop_os.plan_desktop_and_ui_actions("browser kholo")
    assert br["matched"] is True
    assert br["os_actions"][0]["kind"] == "open_url"
    assert br["os_actions"][0]["endpoint"] == "/open_url"
    assert br["os_actions"][0]["payload"]["url"] == "https://www.google.com"
    assert br["os_actions"][0]["fallback_url"] == "https://www.google.com"

    # Hinglish YouTube open
    yt = aura_desktop_os.plan_desktop_and_ui_actions("bhai youtube khol de")
    assert yt["os_actions"][0]["payload"]["url"] == "https://www.youtube.com"

    # YouTube search
    yts = aura_desktop_os.plan_desktop_and_ui_actions("search AURA AI demo on youtube")
    assert "youtube.com/results?search_query=AURA+AI+demo" in yts["os_actions"][0]["payload"]["url"]

    # Desktop app launch
    vsc = aura_desktop_os.plan_desktop_and_ui_actions("open vs code")
    assert vsc["os_actions"][0]["kind"] == "launch_app"
    assert vsc["os_actions"][0]["payload"]["app"] == "vscode"

    # Screenshot (MEDIUM risk)
    scr = aura_desktop_os.plan_desktop_and_ui_actions("take a screenshot of my desktop")
    assert scr["os_actions"][0]["kind"] == "screenshot"
    assert scr["os_actions"][0]["risk"] == "MEDIUM"

    # System telemetry
    sysi = aura_desktop_os.plan_desktop_and_ui_actions("check my cpu and ram usage")
    assert sysi["os_actions"][0]["kind"] == "system_info"
    assert sysi["os_actions"][0]["endpoint"] == "/system_info"

    # Volume control
    vol = aura_desktop_os.plan_desktop_and_ui_actions("volume up")
    assert vol["os_actions"][0]["endpoint"] == "/ui_action"
    assert vol["os_actions"][0]["payload"]["action"] == "volume_up"

    # Guarded terminal command (HIGH risk)
    cmd = aura_desktop_os.plan_desktop_and_ui_actions("run command: pytest -q")
    assert cmd["os_actions"][0]["kind"] == "exec_command"
    assert cmd["os_actions"][0]["risk"] == "HIGH"
    assert cmd["os_actions"][0]["payload"]["command"] == "pytest -q"

    # Desktop permission hub trigger
    hub = aura_desktop_os.plan_desktop_and_ui_actions("connect my desktop permissions")
    assert any(a["action"] == "open_desktop_os_modal" for a in hub["ui_actions"])


# ---------------------------------------------------------------------------
# 2. Web Search Intent Gating & Smart Context-Aware Follow-Ups
# ---------------------------------------------------------------------------
def test_web_search_gating_and_smart_followups():
    assert aura_research.should_run_web_search("yoo") is False
    assert aura_research.should_run_web_search("hello bhai") is False
    assert aura_research.should_run_web_search("bro change your wallpaper broo and please keep the best one right now") is False
    assert aura_research.should_run_web_search("browser kholo") is False
    assert aura_research.should_run_web_search("open youtube") is False
    assert aura_research.should_run_web_search("open vs code") is False
    assert aura_research.should_run_web_search("take a screenshot") is False
    assert aura_research.should_run_web_search("latest Next.js 16 server actions caching benchmark 2026") is True

    f_greet = aura_research.generate_smart_followups("yoo", "Hello! What are we building today?")
    f_wp = aura_research.generate_smart_followups("change your wallpaper", "Switched live wallpaper.")
    f_os = aura_research.generate_smart_followups("browser kholo", "Ready to open your browser.")
    assert len(f_greet) == 3 and len(f_wp) == 3 and len(f_os) == 3
    assert f_greet != f_wp != f_os
    assert not any("unit tests" in x.lower() for x in f_greet)
    assert not any("unit tests" in x.lower() for x in f_wp)
    assert not any("unit tests" in x.lower() for x in f_os)


# ---------------------------------------------------------------------------
# 3. Free-For-All-Users Desktop OS API Endpoints + Chat Action Streaming
# ---------------------------------------------------------------------------
def test_free_user_desktop_os_endpoints_and_legacy_gate():
    server, port, uname, token = _start_test_web_server()
    try:
        st_anon, _, _ = _http_call(port, "GET", "/api/desktop/os_bridge.py", token=None)
        assert st_anon == 401

        # Universal v39 Desktop OS Bridge is FREE for EVERY authenticated user!
        st_py, script, hdrs = _http_call(port, "GET", "/api/desktop/os_bridge.py", token=token)
        assert st_py == 200
        tok = hdrs.get("x-aura-bridge-token") or ""
        assert tok.startswith("aura_pc_")
        assert "AuraLaptopBridge" in script
        assert "127.0.0.1" in script
        assert "hmac.compare_digest" in script
        assert "BLOCKED_CMD_PATTERNS" in script
        assert "WORK_ROOT" in script
        assert f"OWNER_USER = {uname!r}" in script
        # Must compile cleanly as valid Python 3!
        compile(script, "aura_os_bridge.py", "exec")

        st_bat, bat_txt, _ = _http_call(port, "GET", "/api/desktop/os_launcher.bat", token=token)
        assert st_bat == 200 and "aura_os_bridge.py" in bat_txt

        st_sh, sh_txt, _ = _http_call(port, "GET", "/api/desktop/os_launcher.sh", token=token)
        assert st_sh == 200 and "aura_os_bridge.py" in sh_txt

        st_plan, plan_raw, _ = _http_call(port, "POST", "/api/desktop/plan", body={"prompt": "bhai youtube khol de"}, token=token)
        assert st_plan == 200
        plan_data = json.loads(plan_raw)
        assert plan_data["ok"] is True
        assert plan_data["os_actions"][0]["payload"]["url"] == "https://www.youtube.com"

        # Legacy paid endpoint still respects rank >= 3 (no regression on existing suite)
        st_legacy, _, _ = _http_call(port, "GET", "/api/desktop/companion.py", token=token)
        assert st_legacy == 403
    finally:
        try:
            aura_db.admin_delete_user(uname)
        except Exception:
            pass
        server.shutdown()
        server.server_close()


def test_chat_endpoint_returns_ui_and_os_actions_without_noisy_citations(monkeypatch):
    server, port, uname, token = _start_test_web_server()
    try:
        # Stub cloud brain so test runs deterministically offline in < 0.2s
        monkeypatch.setattr(
            aura_web,
            "run_cloud_chat",
            lambda *a, **kw: ("Done! Executed cleanly.", "test-stub", "stub"),
            raising=False,
        )
        # Ensure live_web_search is NEVER invoked for wallpaper or browser commands!
        called = {"web": 0}
        def _boom_search(*a, **kw):
            called["web"] += 1
            return [{"id": 1, "title": "Noise", "url": "https://example.com", "domain": "example.com", "snippet": "noise"}]
        monkeypatch.setattr(aura_research, "live_web_search", _boom_search)

        st1, raw1, _ = _http_call(
            port,
            "POST",
            "/api/chat",
            body={
                "prompt": "bro change your wallpaper broo and please keep the best one right now",
                "web_search": True,
            },
            token=token,
        )
        assert st1 == 200, raw1
        d1 = json.loads(raw1)
        assert d1.get("ui_actions") and d1["ui_actions"][0]["wallpaper_id"] == "space_rot_01"
        assert d1.get("citations") == []

        st2, raw2, _ = _http_call(
            port,
            "POST",
            "/api/chat",
            body={"prompt": "browser kholo", "web_search": True},
            token=token,
        )
        assert st2 == 200, raw2
        d2 = json.loads(raw2)
        assert d2.get("os_actions") and d2["os_actions"][0]["endpoint"] == "/open_url"
        assert d2.get("citations") == []
        assert called["web"] == 0, "live_web_search should NEVER fire on wallpaper or browser OS commands!"
    finally:
        try:
            aura_db.admin_delete_user(uname)
        except Exception:
            pass
        server.shutdown()
        server.server_close()


# ---------------------------------------------------------------------------
# 4. Live E2E Execution of the Generated aura_os_bridge.py HTTP Server
# ---------------------------------------------------------------------------
def test_generated_bridge_live_http_security_and_actions():
    pair_tok = f"aura_pc_test_{secrets.token_hex(8)}"
    script = aura_desktop_os.generate_universal_os_bridge_script(
        username="e2etester",
        tier_name="AURA Free",
        pair_token=pair_tok,
    )
    ns: dict = {}
    exec(compile(script, "aura_os_bridge.py", "exec"), ns)

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir).resolve()
        ns["WORK_ROOT"] = (tmp_path / "AURA_Projects").resolve()
        ns["WORK_ROOT"].mkdir(parents=True, exist_ok=True)
        ns["PERMS_FILE"] = (tmp_path / ".aura_os_permissions.json").resolve()
        ns["PERMISSIONS"] = dict(ns["DEFAULT_PERMS"])

        server = ThreadingHTTPServer(("127.0.0.1", 0), ns["AuraLaptopBridge"])
        port = server.server_address[1]
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()

        def _req(method: str, path: str, body=None, token: str = pair_tok, origin: str = "https://www.aura-agent.xyz"):
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            headers = {"Origin": origin}
            if token is not None:
                headers["X-Aura-Bridge-Token"] = token
            payload = ""
            if body is not None:
                payload = json.dumps(body)
                headers["Content-Type"] = "application/json"
            conn.request(method, path, body=payload if body is not None else None, headers=headers)
            resp = conn.getresponse()
            raw = resp.read().decode("utf-8")
            hdrs = dict(resp.getheaders())
            conn.close()
            return resp.status, json.loads(raw) if raw else {}, hdrs

        try:
            # 1. Health + CORS allowlist check
            st, data, hdrs = _req("GET", "/health", token=None)
            assert st == 200 and data["ok"] is True and data["version"] == "39.0"
            assert hdrs.get("Access-Control-Allow-Origin") == "https://www.aura-agent.xyz"

            # Disallowed origin gets NO ACAO header
            st_bad, _, hdrs_bad = _req("GET", "/health", token=None, origin="https://evil.example.com")
            assert st_bad == 200
            assert "Access-Control-Allow-Origin" not in hdrs_bad

            # 2. Wrong pairing token rejected
            st, data, _ = _req("POST", "/system_info", body={}, token="wrong_token")
            assert st == 403 and data["ok"] is False

            # 3. Valid system telemetry
            st, data, _ = _req("POST", "/system_info", body={})
            assert st == 200 and data["ok"] is True
            assert data["info"]["cpu_cores"] >= 1
            assert data["info"]["work_root"] == str(ns["WORK_ROOT"])

            # 4. Unsafe URL scheme blocked
            st, data, _ = _req("POST", "/open_url", body={"url": "javascript:alert(1)"})
            assert st == 403 and data["ok"] is False

            # 5. Path traversal blocked
            st, data, _ = _req("POST", "/write_file", body={"path": "../../escape.txt", "content": "x"})
            assert st == 403 and data["ok"] is False

            # 6. Sandboxed workspace write & read roundtrip
            st, data, _ = _req("POST", "/write_file", body={"path": "demo/hello.txt", "content": "AURA v39 OK"})
            assert st == 200 and data["ok"] is True
            st, data, _ = _req("POST", "/read_file", body={"path": "demo/hello.txt"})
            assert st == 200 and data["content"] == "AURA v39 OK"

            # 7. Terminal disabled by default
            st, data, _ = _req("POST", "/exec", body={"command": "echo hi"})
            assert st == 403 and data["ok"] is False

            # 8. Enable terminal permission, verify destructive denylist STILL blocks!
            st, data, _ = _req("POST", "/permissions", body={"permissions": {"terminal": True}})
            assert st == 200 and data["permissions"]["terminal"] is True
            assert ns["PERMS_FILE"].exists()

            st, data, _ = _req("POST", "/exec", body={"command": "rm -rf /"})
            assert st == 403 and "denylist" in data["error"].lower()

            # 9. Audit trail records actions
            st, data, _ = _req("GET", "/audit")
            assert st == 200 and data["ok"] is True and len(data["audit"]) >= 4
        finally:
            server.shutdown()
            server.server_close()


# ---------------------------------------------------------------------------
# 5. Frontend Integration & Zero-Pictographic-Emoji Check
# ---------------------------------------------------------------------------
def test_frontend_v39_wiring_and_zero_pictographic_emojis():
    idx = (REPO_ROOT / "index.html").read_text(encoding="utf-8")
    sw = (REPO_ROOT / "sw.js").read_text(encoding="utf-8")
    dos_py = (REPO_ROOT / "aura_desktop_os.py").read_text(encoding="utf-8")

    for marker in (
        "auraDesktopOsModal",
        "btnComposerDesktopOS",
        "handleAuraTurnActions",
        "downloadAuraOsBridge",
        "aura-desktop-os-card",
        "aura-math",
        "/api/desktop/os_bridge.py",
    ):
        assert marker in idx, f"Missing v39 marker in index.html: {marker}"

    assert "aura-core-shell-v40" in sw

    emoji_re = re.compile(r"[\U0001F300-\U0001FAFF]")
    assert not emoji_re.search(dos_py), "Pictographic emoji found in aura_desktop_os.py!"
    # Check our newly added v39 Desktop OS modal section in index.html
    m_start = idx.find('id="auraDesktopOsModal"')
    m_end = idx.find("<!-- Cursor-Draggable Right Artifact Studio Resizer -->")
    assert m_start > 0 and m_end > m_start
    assert not emoji_re.search(idx[m_start:m_end]), "Pictographic emoji found in Desktop OS Modal HTML!"
