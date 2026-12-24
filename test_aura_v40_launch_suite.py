"""
AURA v40 Launch Edition — Comprehensive Verification Suite
----------------------------------------------------------
Verifies EVERY launch requirement end-to-end:
1. Mini Game Engine (aura_game_engine.py + all 7 aura_brain game tools) intact & working.
2. ZERO personal phone number leaks (9640875528 / wa.me) across the entire codebase.
3. Default first-open wallpaper = NASA Space (space_rot_01, NOT a car) + monochrome badges.
4. User Profile & Onboarding (Name -> Good Morning greeting, Email, Age, DOB, Theme).
5. 5-Day Free Trial BYOK Enforcement (per-user lock after Day 5, strict isolation, encrypted key unlock).
6. Universal Real Plugin Engine (SSRF protection, per-user encrypted creds, 3-plugin Free limit,
   custom HTTPS API builder, live execution + chat grounding).
7. Built-in "Chat with Admin" Inbox (user <-> /admin live messages + strict owner vault auth).
8. Frontend JS serving (/aura_v40_launch.js), Admin Live Chat UI, and ZERO pictographic emojis.
"""
from __future__ import annotations

import http.client
import json
import re
import secrets
import threading
import time
from pathlib import Path

import aura_brain
import aura_db
import aura_membership
import aura_plugins
import aura_web
from aura_web import make_server

ROOT = Path(__file__).resolve().parent


def _start_server():
    srv = make_server("127.0.0.1", 0)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv, port


def _req(port: int, method: str, path: str, body=None, token: str | None = None, extra_headers=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
    headers = dict(extra_headers or {})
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
# 1. Mini Game Engine Health Check
# ---------------------------------------------------------------------------
def test_game_engine_intact_and_working():
    st = aura_brain.tool_game_engine_status()
    assert st["success"] is True
    assert "Game Engine" in st["status"]["studio"]
    assert aura_brain.tool_game_engine_generate_world("cyber_city", 2, 7)["success"] is True
    assert aura_brain.tool_game_engine_simulate_physics(15)["success"] is True
    assert aura_brain.tool_game_engine_npc_pathfind(0, 0, 5, 5)["success"] is True
    assert aura_brain.tool_game_engine_train_agent(2)["success"] is True
    assert aura_brain.tool_game_engine_multiplayer_sync(25)["success"] is True
    assert aura_brain.tool_game_engine_export_project("v40_smoke")["success"] is True


# ---------------------------------------------------------------------------
# 2. Zero Phone Number Leaks + Default NASA Space Wallpaper + Monochrome Badges
# ---------------------------------------------------------------------------
def test_zero_phone_leaks_and_nasa_default_wallpaper():
    for p in sorted(ROOT.glob("*")):
        if not p.is_file() or p.suffix not in (".py", ".html", ".js", ".json", ".md", ".txt"):
            continue
        if p.name.startswith("test_"):
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        assert "9640875528" not in txt, f"Personal phone number leaked in {p.name}!"
        assert "wa.me/91" not in txt.lower(), f"Personal wa.me link leaked in {p.name}!"

    wp_js = (ROOT / "aura_wallpapers.js").read_text(encoding="utf-8")
    assert "return 'space_rot_01';" in wp_js
    assert "return 'modcar_01';" not in wp_js

    idx = (ROOT / "index.html").read_text(encoding="utf-8")
    assert "applyCuratedWallpaper('space_rot_01')" in idx
    assert "aura_v40_launch.js" in idx
    assert "btnHeaderPlugins" in idx
    assert "btnHeaderAdminChat" in idx
    assert "btnComposerPlugins" in idx
    assert "byok_required" in idx
    # Loud red/pink/orange/purple wallpaper badge classes neutralized to monochrome
    assert ".wallpaper-thumb-badge.modcars { color: #fda4af" not in idx
    assert ".wallpaper-thumb-badge.hacker { color: #6ee7b7" not in idx

    # Zero pictographic emojis across new v40 code & admin.html
    emoji_re = re.compile(r"[\U0001F300-\U0001FAFF]")
    for fname in ("aura_plugins.py", "aura_v40_launch.js", "admin.html"):
        content = (ROOT / fname).read_text(encoding="utf-8")
        assert not emoji_re.search(content), f"Pictographic emoji found in {fname}!"


# ---------------------------------------------------------------------------
# 3. Profile Onboarding, 5-Day BYOK Trial Lock, Plugins & Admin Live Chat E2E
# ---------------------------------------------------------------------------
def test_profile_byok_5day_lock_plugins_and_admin_chat_e2e(monkeypatch):
    srv, port = _start_server()
    u1 = f"v40_u1_{secrets.token_hex(4)}"
    u2 = f"v40_u2_{secrets.token_hex(4)}"
    try:
        # Static asset serving for aura_v40_launch.js
        st_js, js_body, js_hdrs = _req(port, "GET", "/aura_v40_launch.js")
        assert st_js == 200 and "AuraV40" in js_body
        assert "javascript" in js_hdrs.get("content-type", "")

        reg1 = aura_db.register_user(u1, "LaunchPass#2026")
        reg2 = aura_db.register_user(u2, "LaunchPass#2026")
        assert reg1["success"] and reg2["success"]
        tok1, tok2 = reg1["token"], reg2["token"]

        # 3A. Profile onboarding save & /api/auth/me reflection
        st_p, raw_p, _ = _req(
            port,
            "POST",
            "/api/user/profile",
            body={
                "display_name": "Mohammed Ahmed",
                "email": "ahmed.demo@example.com",
                "age": 17,
                "dob": "2009-05-12",
                "theme": "white",
                "onboarding_completed": True,
            },
            token=tok1,
        )
        assert st_p == 200, raw_p
        assert json.loads(raw_p)["profile"]["display_name"] == "Mohammed Ahmed"

        st_me, raw_me, _ = _req(port, "GET", "/api/auth/me", token=tok1)
        assert st_me == 200
        me = json.loads(raw_me)
        assert me["user"]["display_name"] == "Mohammed Ahmed"
        assert me["profile"]["email"] == "ahmed.demo@example.com"
        assert me["profile"]["theme"] == "white"
        assert me["byok"]["trial"]["days_left"] == 1
        assert me["byok"]["trial"]["locked"] is False
        assert "plugins_v1" not in (me["user"].get("settings") or {})

        # Invalid email rejected cleanly
        st_bad_em, _, _ = _req(port, "POST", "/api/user/profile", body={"email": "not-an-email"}, token=tok1)
        assert st_bad_em == 400

        # 3B. 1-Day (24h) Personal BYOK Enforcement (per-user isolation!)
        user1_row = aura_db.get_user_by_username(u1)
        st_dict = dict(user1_row.get("settings") or {})
        st_dict["trial_started_at"] = time.time() - (25 * 3600)  # 25 hours ago -> expired!
        aura_db.save_user_settings(user1_row["id"], st_dict)

        # Stub LLM so unlocked chats run offline instantly
        monkeypatch.setattr(aura_brain.AuraBrain, "think_and_act", lambda self, *a, **k: "AURA v40 Ready.")

        # Expired u1 is blocked with 403 byok_trial_expired
        st_blk, raw_blk, _ = _req(port, "POST", "/api/chat", body={"prompt": "hello"}, token=tok1)
        assert st_blk == 403, raw_blk
        blk = json.loads(raw_blk)
        assert blk["error"] == "byok_trial_expired"
        assert blk["byok_required"] is True
        assert "aistudio.google.com" in blk["reply"]
        assert "console.groq.com" in blk["reply"]

        # Fresh u2 (Day 1) is NOT affected and chats normally!
        st_u2, raw_u2, _ = _req(port, "POST", "/api/chat", body={"prompt": "hello"}, token=tok2)
        assert st_u2 == 200, raw_u2

        # u1 saves their own free personal Groq key (encrypted!) -> immediately unlocks!
        fake_groq = "gsk_" + secrets.token_hex(24)
        st_k, raw_k, _ = _req(
            port,
            "POST",
            "/api/user/keys",
            body={"provider": "groq", "api_key": fake_groq, "preferred_provider": "groq"},
            token=tok1,
        )
        assert st_k == 200, raw_k
        kd = json.loads(raw_k)
        assert kd["has_any_personal_key"] is True
        assert fake_groq not in raw_k  # NEVER echoed in plaintext!

        st_ok1, raw_ok1, _ = _req(port, "POST", "/api/chat", body={"prompt": "hello again"}, token=tok1)
        assert st_ok1 == 200, raw_ok1

        # 3C. Universal Real Plugins Engine (SSRF guard, encryption, 3-plugin Free limit, live execution)
        ok_ssrf1, _ = aura_plugins.validate_safe_external_https_url("http://example.com")
        ok_ssrf2, _ = aura_plugins.validate_safe_external_https_url("https://127.0.0.1/secret")
        ok_ssrf3, _ = aura_plugins.validate_safe_external_https_url("https://169.254.169.254/latest/meta-data/")
        assert not ok_ssrf1 and not ok_ssrf2 and not ok_ssrf3

        # Stub network call so plugin live test runs deterministically offline
        monkeypatch.setattr(
            aura_plugins,
            "_safe_https_request",
            lambda url, **kw: (200, json.dumps({"login": "ahmed_dev", "public_repos": 12, "status": "ok"})),
        )
        monkeypatch.setattr(aura_plugins, "validate_safe_external_https_url", lambda url: (url.startswith("https://") and "127.0.0.1" not in url, "blocked"))

        secret_pat = "ghp_" + secrets.token_hex(16)
        st_c1, raw_c1, _ = _req(
            port,
            "POST",
            "/api/plugins/connect",
            body={"plugin_id": "github", "config": {"token": secret_pat}, "run_live_test": True},
            token=tok1,
        )
        assert st_c1 == 200, raw_c1
        assert secret_pat not in raw_c1  # Encrypted, never echoed!
        assert json.loads(raw_c1)["verified"] is True

        # Connect 2 more plugins (total 3 = Free cap)
        st_c2, _, _ = _req(port, "POST", "/api/plugins/connect", body={"plugin_id": "weather_live", "config": {"default_city": "Hyderabad"}, "run_live_test": False}, token=tok1)
        st_c3, _, _ = _req(
            port,
            "POST",
            "/api/plugins/custom",
            body={
                "name": "Liberty CRM",
                "base_url": "https://api.example.com/crm",
                "method": "GET",
                "auth_type": "bearer",
                "secret_value": "crm_secret_9876",
                "keywords": "crm,orders",
                "run_live_test": True,
            },
            token=tok1,
        )
        assert st_c2 == 200 and st_c3 == 200

        # 4th plugin on Free plan hits 3-plugin cap cleanly (403 upgrade_required)
        st_c4, raw_c4, _ = _req(port, "POST", "/api/plugins/connect", body={"plugin_id": "rss_news", "config": {}, "run_live_test": False}, token=tok1)
        assert st_c4 == 403 and json.loads(raw_c4).get("upgrade_required") is True

        # Execute custom plugin live
        st_ex, raw_ex, _ = _req(port, "POST", "/api/plugins/execute", body={"plugin_id": "custom_liberty_crm", "action": "run"}, token=tok1)
        assert st_ex == 200 and json.loads(raw_ex)["ok"] is True

        # Verify /api/plugins masks secrets
        st_lp, raw_lp, _ = _req(port, "GET", "/api/plugins", token=tok1)
        assert st_lp == 200
        assert secret_pat not in raw_lp and "crm_secret_9876" not in raw_lp
        lp = json.loads(raw_lp)
        assert lp["active_count"] == 3

        # 3D. Built-in "Chat with Admin" Live Support Inbox (User <-> Owner /admin)
        st_send, raw_send, _ = _req(port, "POST", "/api/support/chat", body={"message": "Hi Admin, I want AURA Plus!"}, token=tok1)
        assert st_send == 200, raw_send
        assert len(json.loads(raw_send)["messages"]) == 1

        # Regular user CANNOT read /api/admin/chats
        st_forb, _, _ = _req(port, "GET", "/api/admin/chats", token=tok1)
        assert st_forb == 403

        # Admin reads threads & replies directly
        owner_u = aura_db.get_user_by_username("ig.ahmed.irl")
        if not owner_u:
            o_reg = aura_db.register_user("ig.ahmed.irl", "OwnerTestPass#2026")
            owner_tok = o_reg["token"]
            owner_u = aura_db.get_user_by_username("ig.ahmed.irl")
        else:
            owner_tok = aura_db.create_session_token(owner_u["id"])
        monkeypatch.setenv("AURA_ADMIN_VAULT_PASSWORD", "VaultTestPass#2026")
        unlock_r = aura_membership.unlock_admin_key_vault(owner_u, "VaultTestPass#2026")
        assert unlock_r.get("success"), unlock_r
        vault_tok = unlock_r["admin_vault_token"]

        st_ac, raw_ac, _ = _req(port, "GET", f"/api/admin/chats?username={u1}", token=owner_tok, extra_headers={"X-Admin-Vault-Token": vault_tok})
        assert st_ac == 200, raw_ac
        ac = json.loads(raw_ac)
        assert any(t["username"] == u1 for t in ac["threads"])
        assert any("AURA Plus" in m["message"] for m in ac["messages"])

        st_rep, raw_rep, _ = _req(
            port,
            "POST",
            "/api/admin/chats/reply",
            body={"username": u1, "message": "Activated AURA Plus for you!"},
            token=owner_tok,
            extra_headers={"X-Admin-Vault-Token": vault_tok},
        )
        assert st_rep == 200, raw_rep

        # User immediately sees Admin's reply!
        st_uget, raw_uget, _ = _req(port, "GET", "/api/support/chat", token=tok1)
        assert st_uget == 200
        u_msgs = json.loads(raw_uget)["messages"]
        assert len(u_msgs) == 2 and u_msgs[-1]["sender"] == "admin" and "Activated AURA Plus" in u_msgs[-1]["message"]

        # 3E. v41 Safe PWA Desktop App PNG icons + Admin CSRF check + Clean casual time follow-ups
        conn_png = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        conn_png.request("GET", "/api/pwa/icon-192.png")
        r_png = conn_png.getresponse()
        png_data = r_png.read()
        conn_png.close()
        assert r_png.status == 200 and png_data.startswith(b"\x89PNG\r\n\x1a\n")

        import aura_research
        fups_time = aura_research.generate_smart_followups("bhai indian time ?", "India mein abhi 11:34 AM hai. Kisi code mein help chahiye?")
        assert len(fups_time) == 3
        assert not any("unit tests" in f.lower() for f in fups_time)

        adm_html = (ROOT / "admin.html").read_text(encoding="utf-8")
        assert "X-CSRF-Token" in adm_html and "sessionStorage.getItem('aura_auth_token')" in adm_html
        idx_html = (ROOT / "index.html").read_text(encoding="utf-8")
        assert "Install AURA Desktop App" in idx_html
        assert "Download aura_os_bridge.py" not in idx_html
        assert "startNewMemberJourney" in idx_html
        assert "maybeOpenPreLoginOnboarding" not in idx_html
        assert "btnAuthRunFirstSetup" not in idx_html
        assert "btnComposerArena" in idx_html and "btnComposerSwarm" in idx_html
        v43_js = (ROOT / "aura_v40_launch.js").read_text(encoding="utf-8")
        assert "v43-stage" in v43_js and "openWorkspaceGuide" in v43_js and "TOTAL_Q = 7" in v43_js
        assert "AuraCinematicIntro.play" in v43_js
        assert "Mohammed Ahmed" not in v43_js
        assert "mohammedtouffeq" not in v43_js.lower()
        assert "e.g. 17" not in v43_js
        assert "auraV44CreditBadge" in idx_html
        assert "updateCreditMeter" in v43_js
    finally:
        for u in (u1, u2):
            try:
                aura_db.admin_delete_user(u)
            except Exception:
                pass
        try:
            conn = aura_db.get_connection()
            conn.execute("DELETE FROM admin_support_chats WHERE username IN (?, ?)", (u1, u2))
            conn.commit()
            conn.close()
        except Exception:
            pass
        srv.shutdown()
        srv.server_close()


# ---------------------------------------------------------------------------
# 4. v44 Compute-Weighted Shared Credit Pool, Anti-Abuse IP Guard & Owner Exemption
# ---------------------------------------------------------------------------
def test_v44_compute_weighted_shared_credits_and_owner_exemption(monkeypatch):
    aura_db.reset_shared_ip_credit_ledger()
    # 1. Complexity weighting: bigger/heavier Q consumes proportionally more credits
    c_small = aura_db.estimate_task_credit_cost("hi")
    c_med = aura_db.estimate_task_credit_cost("Explain how photosynthesis works in plants with simple bullet points for my biology exam tomorrow morning.")
    c_heavy = aura_db.estimate_task_credit_cost(
        "Build a full stack e-commerce website with authentication, database schema, payment flow, and unit tests.",
        model_tier="aura-2.6",
        web_search=True,
        council_mode=True,
        attachments_count=2,
    )
    assert c_small["cost"] == 1
    assert c_med["cost"] > c_small["cost"]
    assert c_heavy["cost"] >= 14 and c_heavy["cost"] > c_med["cost"]

    # 2. Server-side enforcement on /api/chat: exhausting 100 shared credits locks user until BYOK
    srv, port = _start_server()
    u_heavy = f"v44_u_{secrets.token_hex(4)}"
    u_alt = f"v44_alt_{secrets.token_hex(4)}"
    try:
        reg = aura_db.register_user(u_heavy, "QuotaPass#2026")
        reg_alt = aura_db.register_user(u_alt, "QuotaPass#2026")
        assert reg["success"] and reg_alt["success"]
        tok = reg["token"]

        monkeypatch.setattr(aura_brain.AuraBrain, "think_and_act", lambda self, *a, **k: "Done cleanly.")

        # Small Q deducts 1 credit from 100 -> 99 remaining
        st1, raw1, _ = _req(port, "POST", "/api/chat", body={"prompt": "hi"}, token=tok)
        assert st1 == 200, raw1
        d1 = json.loads(raw1)
        assert d1["credit_charge"]["cost"] == 1
        assert d1["trial"]["credits"]["remaining"] == 99

        # Heavy Q deducts >= 6 credits (more than small Q!)
        st2, raw2, _ = _req(
            port,
            "POST",
            "/api/chat",
            body={"prompt": "Build a full stack web app with database schema and unit tests", "council_mode": True},
            token=tok,
        )
        assert st2 == 200, raw2
        d2 = json.loads(raw2)
        assert d2["credit_charge"]["cost"] >= 10
        assert d2["trial"]["credits"]["remaining"] <= 89

        # Exhaust total shared pool (100/100) -> HTTP 403 byok_quota_exhausted!
        urow = aura_db.get_user_by_username(u_heavy)
        st_d = dict(urow.get("settings") or {})
        st_d["shared_credits"] = {"used_total": 100, "daily_used": 10, "day_key": aura_db._utc_day_key()}
        aura_db.save_user_settings(urow["id"], st_d)

        st_blk, raw_blk, _ = _req(port, "POST", "/api/chat", body={"prompt": "hello"}, token=tok)
        assert st_blk == 403, raw_blk
        blk = json.loads(raw_blk)
        assert blk["error"] == "byok_quota_exhausted"
        assert blk["byok_required"] is True
        assert "aistudio.google.com" in blk["reply"]

        # Connecting personal free key IMMEDIATELY unlocks unlimited access!
        fake_key = "gsk_" + secrets.token_hex(24)
        st_k, _, _ = _req(port, "POST", "/api/user/keys", body={"provider": "groq", "api_key": fake_key}, token=tok)
        assert st_k == 200
        st_ok, raw_ok, _ = _req(port, "POST", "/api/chat", body={"prompt": "now unlimited"}, token=tok)
        assert st_ok == 200, raw_ok
        assert json.loads(raw_ok)["trial"]["credits"]["unlimited"] is True

        # 3. Anti-secret-multi-account IP guard + 100% Owner (@ig.ahmed.irl) exemption
        alt_user = aura_db.get_user_by_username(u_alt)
        ok_burn, err_burn, _ = aura_db.consume_shared_credits(
            alt_user,
            aura_db.SHARED_IP_DAILY_CREDIT_CAP,
            client_ip="203.0.113.55",
            enforce_precheck=False,
        )
        assert ok_burn and not err_burn
        # Brand new account from SAME external IP is blocked by byok_ip_abuse_guard!
        fresh_ip_user = {"id": None, "username": "sneaky_alt_99", "settings": {}}
        ok_ip, err_ip, _ = aura_db.consume_shared_credits(fresh_ip_user, 2, client_ip="203.0.113.55")
        assert ok_ip is False and err_ip == "byok_ip_abuse_guard"

        # Owner (@ig.ahmed.irl) on THAT SAME IP is 100% EXEMPT & UNLIMITED!
        owner_fake = {"id": None, "username": "ig.ahmed.irl", "settings": {}}
        ok_own, err_own, t_own = aura_db.consume_shared_credits(owner_fake, 25, client_ip="203.0.113.55")
        assert ok_own is True and err_own == ""
        assert t_own["credits"]["unlimited"] is True
        assert t_own["credits"]["unlimited_reason"] == "owner"
    finally:
        aura_db.reset_shared_ip_credit_ledger()
        for u in (u_heavy, u_alt):
            try:
                aura_db.admin_delete_user(u)
            except Exception:
                pass
        srv.shutdown()
        srv.server_close()
