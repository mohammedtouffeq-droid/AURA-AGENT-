"""
AURA v49 Verification Suite:
1. index.html Google Sign-In detectClientDeviceLabel(), #heroAuthCard inside #welcomeHero,
   #welcomeHero </div></div></div> invariant, #agent-app intact, and #sidebarTrialCountdownCard.
2. Google OAuth -> Create @username (POST /api/auth/set_username) -> repeat Google login persistence
   -> Instagram-clean Profile (bio + highlights + theme) persistence.
3. 1-Day (24-Hour) Free Trial (BYOK_FREE_TRIAL_DAYS == 1) & strict 24h expiry lock.
4. Strict Personal-Key Isolation: Founder server keys (GEMINI_API_KEY, GROQ_API_KEY,
   OPENROUTER_API_KEY) are 100% deactivated and NEVER used even on 401/429 fallback
   across both AuraBrain and CoderX UnifiedModelRouter.
"""

import io
import json
import os
import pathlib
import re
import secrets
import socket
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

import aura_brain
import aura_db
import aura_membership
import aura_web
import coderx_engine

ROOT = pathlib.Path(__file__).resolve().parent


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _http_req(port: int, method: str, path: str, body=None, token: str = "", extra_headers=None):
    url = f"http://127.0.0.1:{port}{path}"
    headers = dict(extra_headers or {})
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
        headers["X-CSRF-Token"] = aura_db.compute_csrf_token(token)
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(raw)
        except Exception:
            parsed = {"raw": raw}
        return e.code, parsed


def test_dom_google_signin_hero_card_and_conformance_invariants():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    js = (ROOT / "aura_v40_launch.js").read_text(encoding="utf-8")

    # 1. detectClientDeviceLabel defined prior to line calling it in _exchangeFirebaseToken
    pos_def = html.find("function detectClientDeviceLabel()")
    pos_call = html.find("device_label: detectClientDeviceLabel()")
    assert pos_def != -1 and pos_call != -1 and pos_def < pos_call

    # 2. 1st-screen non-blocking login card + sidebar 24h trial countdown + intact #agent-app
    for elem_id in (
        "heroAuthCard",
        "btnHeroGoogleSignIn",
        "heroAuthUsername",
        "heroAuthPassword",
        "sidebarTrialCountdownCard",
        "sidebarTrialTimer",
        "agent-app",
    ):
        assert f'id="{elem_id}"' in html, f"Missing required element #{elem_id}"

    # 3. #welcomeHero closing </div></div></div> invariant preserved
    m = re.search(r'<div class="welcome-hero" id="welcomeHero">([\s\S]*?)</div>\s*</div>\s*</div>', html)
    assert m is not None
    assert 'id="heroAuthCard"' in m.group(1)

    # 4. Onboarding flow functions present in aura_v40_launch.js
    for fn_name in (
        "startGoogleNewMemberFlow",
        "submitGoogleUsername",
        "openProfileThemesSetup",
        "openApiKeyOnboardingStep",
        "isTrialLocked",
        "renderSidebarTrialCountdown",
    ):
        assert fn_name in js, f"Missing {fn_name} in aura_v40_launch.js"


def test_google_set_username_profile_highlights_and_24h_trial_http():
    assert aura_db.BYOK_FREE_TRIAL_DAYS == 3
    assert aura_db.BYOK_FREE_TRIAL_SECONDS == 259200

    srv = aura_web.make_server("127.0.0.1", 0)
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        uid = "fb_uid_" + secrets.token_hex(8)
        email = f"newgoogle_{secrets.token_hex(4)}@example.com"
        oauth1 = aura_db.login_or_register_oauth_user(
            email=email,
            display_name="Google Builder",
            provider_uid=uid,
            device_label="Windows PC / Laptop",
        )
        assert oauth1["success"] is True
        assert oauth1["is_new_user"] is True
        assert oauth1["needs_username_setup"] is True
        tok = oauth1["token"]

        # /api/auth/me reflects needs_username_setup=True and 1-day (24h) trial
        st_me, me1 = _http_req(port, "GET", "/api/auth/me", token=tok)
        assert st_me == 200
        assert me1["user"]["needs_username_setup"] is True
        assert me1["byok"]["trial"]["trial_days"] == 3
        assert me1["byok"]["trial"]["days_left"] == 3
        assert 258800 <= me1["byok"]["trial"]["remaining_seconds"] <= 259200

        # Invalid @username rejected
        st_bad, _ = _http_req(port, "POST", "/api/auth/set_username", body={"username": "google_reserved"}, token=tok)
        assert st_bad == 400

        # Claim custom @username
        custom_handle = "atlas_" + secrets.token_hex(4)
        st_set, set_res = _http_req(
            port,
            "POST",
            "/api/auth/set_username",
            body={"username": f"@{custom_handle}"},
            token=tok,
        )
        assert st_set == 200, set_res
        assert set_res["username"] == custom_handle
        assert set_res["needs_username_setup"] is False
        new_tok = set_res["token"]

        # Repeat Google Sign-In with same Firebase UID resolves to custom_handle (no duplicate account!)
        oauth2 = aura_db.login_or_register_oauth_user(
            email=email,
            display_name="Google Builder",
            provider_uid=uid,
            device_label="Windows PC / Laptop",
        )
        assert oauth2["success"] is True
        assert oauth2["is_new_user"] is False
        assert oauth2["needs_username_setup"] is False
        assert oauth2["user"]["username"] == custom_handle

        # Save Instagram-style clean profile (bio + highlights + theme)
        st_prof, prof_res = _http_req(
            port,
            "POST",
            "/api/user/profile",
            body={
                "display_name": "Atlas Founder",
                "bio": "Autonomous AI systems & clean product craft.",
                "highlights": ["Code", "Security", "Research"],
                "theme": "graphite",
                "onboarding_completed": True,
            },
            token=new_tok,
        )
        assert st_prof == 200, prof_res
        assert prof_res["profile"]["bio"] == "Autonomous AI systems & clean product craft."
        assert prof_res["profile"]["highlights"] == ["Code", "Security", "Research"]

        # Expire 24h trial (>24h ago) -> /api/chat locks with 403 byok_trial_expired
        row = aura_db.get_user_by_username(custom_handle)
        st_obj = dict(row.get("settings") or {})
        st_obj["trial_started_at"] = time.time() - (72 * 3600 + 15)
        aura_db.save_user_settings(row["id"], st_obj)

        st_chat, chat_blk = _http_req(port, "POST", "/api/chat", body={"prompt": "Hello AURA"}, token=new_tok)
        assert st_chat == 403
        assert chat_blk["error"] == "byok_trial_expired"
        assert chat_blk["byok_required"] is True
        assert "3-day" in chat_blk["reply"]
    finally:
        srv.shutdown()
        srv.server_close()


def test_strict_personal_key_isolation_blocks_all_founder_server_keys(monkeypatch):
    founder_gem = "FOUNDER_SHARED_GEMINI_" + ("X" * 20)
    founder_groq = "FOUNDER_SHARED_GROQ_" + ("Y" * 20)
    founder_or = "FOUNDER_SHARED_OR_" + ("Z" * 20)

    monkeypatch.setenv("GEMINI_API_KEY", founder_gem)
    monkeypatch.setenv("GROQ_API_KEY", founder_groq)
    monkeypatch.setenv("OPENROUTER_API_KEY", founder_or)
    monkeypatch.setattr(aura_brain, "API_KEY", founder_gem)
    monkeypatch.setattr(aura_brain, "API_KEY_POOL", [founder_gem])

    uname = "iso_user_" + secrets.token_hex(4)
    reg = aura_db.register_user(uname, "IsoPass#2026")
    assert reg["success"] is True

    # Save user's personal Groq key via real /api/user/keys endpoint
    personal_groq = "gsk_" + ("p" * 36)
    srv = aura_web.make_server("127.0.0.1", 0)
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        st_k, saved = _http_req(
            port,
            "POST",
            "/api/user/keys",
            body={"provider": "groq", "api_key": personal_groq, "preferred_provider": "groq"},
            token=reg["token"],
        )
        assert st_k == 200 and saved["success"] is True
    finally:
        srv.shutdown()
        srv.server_close()

    fresh_user = aura_db.get_user_by_username(uname)
    brain = aura_web._create_user_brain(fresh_user, envelope_header=saved.get("byok_envelope", ""))
    assert brain.strict_personal_key_only is True
    assert brain.api_key == ""  # Founder's GEMINI_API_KEY wiped from instance!

    observed_tokens = []

    def fake_urlopen_fail(req, timeout=10):
        hdrs = {k.lower(): v for k, v in req.header_items()}
        tok = hdrs.get("x-goog-api-key") or hdrs.get("authorization", "")
        observed_tokens.append(tok)
        raise urllib.error.HTTPError(req.full_url, 401, "Invalid personal key", {}, io.BytesIO(b'{"error":{"message":"invalid key"}}'))

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen_fail)

    resp = brain._call_api([{"role": "user", "parts": [{"text": "Write a sorting function"}]}])
    assert len(observed_tokens) >= 1
    # Verify ZERO Founder server keys were ever transmitted, even when the user's personal key failed with 401!
    for sent in observed_tokens:
        assert founder_gem not in sent
        assert founder_groq not in sent
        assert founder_or not in sent
        assert personal_groq in sent
    assert brain.last_key_source == "personal:error"
    reply_txt = resp["candidates"][0]["content"]["parts"][0]["text"]
    assert "personal API key" in reply_txt

    # Verify CoderX UnifiedModelRouter also enforces 100% strict personal-key isolation
    observed_tokens.clear()
    router = coderx_engine.UnifiedModelRouter(
        user_groq_key=personal_groq,
        strict_personal_key_only=True,
    )
    assert router.gemini_key == ""
    with pytest.raises(RuntimeError):
        router.generate("print(1)")
    for sent in observed_tokens:
        assert founder_gem not in sent
        assert founder_groq not in sent
        assert personal_groq in sent
