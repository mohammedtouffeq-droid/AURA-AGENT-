"""Unit tests for AURA Branded Email Bot (Welcome, 3-Day Trial Key, 3-Day Project Comeback & Update Broadcast)."""
import json
import secrets
import time
import aura_db
import aura_email_bot


def test_email_bot_templates_and_dedup(monkeypatch):
    sent_log = []

    def _fake_send(to_email, subject, html_body, text_body):
        sent_log.append({"to": to_email, "subject": subject, "html": html_body, "text": text_body})
        return {"sent": True, "provider": "resend", "id": f"msg_{len(sent_log)}"}

    monkeypatch.setenv("RESEND_API_KEY", "re_test_dummy_key")
    monkeypatch.setenv("AURA_EMAIL_FROM", "AURA by Liberty <hello@aura-agent.xyz>")
    monkeypatch.setattr(aura_email_bot, "send_transactional_email", _fake_send)

    uname = "embot_" + secrets.token_hex(4)
    res = aura_db.register_user(uname, "TestPass99!abc")
    assert res.get("success")
    uid = int(res["user"]["id"])
    try:
        # 1. Welcome email sends once and deduplicates on 2nd call
        r1 = aura_email_bot.maybe_send_welcome_email(uid, f"{uname}@example.com", "Test Builder")
        assert r1["sent"] is True
        assert "Welcome to AURA" in sent_log[-1]["subject"]
        assert "www.aura-agent.xyz" in sent_log[-1]["html"]
        r2 = aura_email_bot.maybe_send_welcome_email(uid, f"{uname}@example.com", "Test Builder")
        assert r2["sent"] is False and r2["reason"] == "already_sent"

        # 2. 3-day trial key reminder email
        u = aura_email_bot._get_user_record(uid)
        r3 = aura_email_bot.send_trial_key_reminder_email(uid, u["settings"], f"{uname}@example.com", "Test Builder", 0)
        assert r3["sent"] is True
        assert "3-Day AURA Free Trial" in sent_log[-1]["subject"]

        # 3. Every-3-day project comeback email
        u = aura_email_bot._get_user_record(uid)
        r4 = aura_email_bot.send_project_comeback_email(uid, u["settings"], f"{uname}@example.com", "Test Builder", "SaaS Analytics App")
        assert r4["sent"] is True
        assert "SaaS Analytics App" in sent_log[-1]["subject"]
        assert "Come Back" in sent_log[-1]["html"]

        # 4. Config never exposes secret key and uses branded from_address
        cfg = aura_email_bot.get_email_bot_config()
        assert cfg["configured"] is True
        assert cfg["from_address"] == "AURA by Liberty <hello@aura-agent.xyz>"
        assert "re_test_dummy_key" not in json.dumps(cfg)
    finally:
        aura_db.admin_delete_user_by_username(uname)
