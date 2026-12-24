"""
AURA v36 Fortress Security, Encrypted Multi-Provider BYOK Vault,
Dedicated /admin Command Center, Daily Notifications & Zero-Emoji Verification Suite.
"""
import json
import re
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import aura_db
import aura_membership
from aura_brain import AuraBrain
from aura_web import _create_user_brain, _scrub_output_secrets, make_server

ROOT = Path(__file__).resolve().parent


class TestAuraV36FortressByokAdmin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.port = 5066
        cls.server = make_server("127.0.0.1", cls.port)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        time.sleep(0.35)

        cls.user_a = f"v36_user_{int(time.time())}"
        reg = aura_db.register_user(cls.user_a, "FortressPass#2026")
        assert reg.get("success"), reg
        cls.token_a = reg["token"]
        cls.uid_a = reg["user"]["id"]

    @classmethod
    def tearDownClass(cls):
        try:
            aura_db.admin_delete_user(cls.user_a)
        except Exception:
            pass
        try:
            cls.server.shutdown()
            cls.server.server_close()
        except Exception:
            pass

    def _req(self, method: str, path: str, body=None, headers=None):
        url = f"http://127.0.0.1:{self.port}{path}"
        hdrs = dict(headers or {})
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            hdrs.setdefault("Content-Type", "application/json")
        req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
        try:
            with urllib.request.urlopen(req, timeout=8) as r:
                raw = r.read().decode("utf-8", errors="replace")
                return r.status, dict(r.headers.items()), raw
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", errors="replace")
            return e.code, dict(e.headers.items()), raw

    def test_01_encrypt_decrypt_user_secret_and_tamper_rejection(self):
        secret = "AIza" + "SyTestSecretKeyForEncryption1234567890"
        ct = aura_db.encrypt_user_secret(self.uid_a, secret)
        self.assertTrue(ct.startswith("encv1:"))
        self.assertNotIn(secret, ct)
        self.assertEqual(aura_db.decrypt_user_secret(self.uid_a, ct), secret)
        # Cross-user decryption MUST fail
        self.assertEqual(aura_db.decrypt_user_secret(self.uid_a + 999, ct), "")
        # Tampered MAC MUST fail
        tampered = ct[:-4] + ("AAAA" if not ct.endswith("AAAA") else "BBBB")
        self.assertEqual(aura_db.decrypt_user_secret(self.uid_a, tampered), "")

    def test_02_byok_envelope_cross_user_isolation(self):
        env = aura_db.encrypt_byok_envelope(
            self.uid_a,
            self.user_a,
            {"gemini": "AIza" + "SyEnvKey1234567890123456789012345", "groq": "gsk_EnvKey1234567890123456789012345"},
            preferred_provider="groq",
        )
        self.assertTrue(env.startswith("encv1:"))
        parsed = aura_db.decrypt_byok_envelope(self.user_a, env)
        self.assertEqual(parsed["preferred_provider"], "groq")
        self.assertEqual(parsed["keys"]["groq"], "gsk_EnvKey1234567890123456789012345")
        # Another user cannot decrypt this envelope
        self.assertEqual(aura_db.decrypt_byok_envelope("other_attacker_user", env), {})

    def test_03_byok_api_saves_encrypted_masks_and_attaches_to_brain(self):
        auth_h = {"Authorization": f"Bearer {self.token_a}"}
        gem_key = "AIza" + "SyPersonalDemoKey1234567890123456789"
        groq_key = "gsk_PersonalGroqKey123456789012345678901234"
        st, _, raw = self._req(
            "POST",
            "/api/user/keys",
            body={"gemini_api_key": gem_key, "groq_api_key": groq_key, "preferred_provider": "groq", "verify": False},
            headers=auth_h,
        )
        self.assertEqual(st, 200, raw)
        data = json.loads(raw)
        self.assertTrue(data["success"])
        self.assertTrue(data["connected"]["gemini"])
        self.assertTrue(data["connected"]["groq"])
        # Plaintext keys MUST NEVER appear anywhere in API response
        self.assertNotIn(gem_key, raw)
        self.assertNotIn(groq_key, raw)
        self.assertTrue(data["masked"]["gemini"].startswith("AIza..."))
        self.assertTrue(data["byok_envelope"].startswith("encv1:"))

        # Verify /api/auth/me NEVER exposes byok_encrypted or plaintext keys
        st_me, _, raw_me = self._req("GET", "/api/auth/me", headers=auth_h)
        self.assertEqual(st_me, 200)
        self.assertNotIn(gem_key, raw_me)
        self.assertNotIn("byok_encrypted", raw_me)

        # Verify brain attachment directly decrypts both keys into AuraBrain
        user_obj = aura_db.authenticate_token(self.token_a)
        brain = _create_user_brain(user_obj)
        self.assertEqual(brain.user_api_key, gem_key)
        self.assertEqual(brain.user_groq_key, groq_key)
        self.assertEqual(brain.user_preferred_provider, "groq")

        # Verify POST /api/settings preserves encrypted BYOK vault
        st_set, _, _ = self._req(
            "POST",
            "/api/settings",
            body={"active_provider": "gemini", "active_model": "gemini-3-flash-preview"},
            headers=auth_h,
        )
        self.assertEqual(st_set, 200)
        user_after = aura_db.authenticate_token(self.token_a)
        brain_after = _create_user_brain(user_after)
        self.assertEqual(brain_after.user_api_key, gem_key)

        # Delete Groq key cleanly
        st_del, _, raw_del = self._req("DELETE", "/api/user/keys?provider=groq", headers=auth_h)
        self.assertEqual(st_del, 200)
        del_data = json.loads(raw_del)
        self.assertFalse(del_data["connected"]["groq"])
        self.assertTrue(del_data["connected"]["gemini"])

    def test_04_output_secret_scrubber_blocks_exfiltration(self):
        b = AuraBrain()
        b.user_api_key = "AIza" + "SySuperSecretUserKey987654321098765"
        b.user_groq_key = "gsk_" + "SuperSecretGroqKey987654321098765432"
        leaked = f"Here is your key: {b.user_api_key} and {b.user_groq_key}"
        scrubbed = _scrub_output_secrets(leaked, brain=b, ip="127.0.0.1", username=self.user_a)
        self.assertNotIn(b.user_api_key, scrubbed)
        self.assertNotIn(b.user_groq_key, scrubbed)
        self.assertIn("[REDACTED_SECRET]", scrubbed)
        evts = aura_db.list_security_events(limit=20)
        self.assertTrue(any(e.get("event_type") == "secret_exfil_blocked" for e in evts))

    def test_05_dedicated_admin_page_and_security_headers(self):
        st, hdrs, html = self._req("GET", "/admin")
        self.assertEqual(st, 200)
        self.assertIn("AURA COMMAND CENTER", html)
        self.assertIn("Daily Personal API Key Reminder", html)
        lower_hdrs = {k.lower(): v for k, v in hdrs.items()}
        self.assertEqual(lower_hdrs.get("x-frame-options"), "DENY")
        self.assertEqual(lower_hdrs.get("cross-origin-opener-policy"), "same-origin")
        self.assertEqual(lower_hdrs.get("cross-origin-resource-policy"), "same-origin")

    def test_06_admin_routes_strictly_forbid_non_owner_and_log_intrusion(self):
        auth_h = {"Authorization": f"Bearer {self.token_a}"}
        for ep in ("/api/admin/overview", "/api/admin/security/events"):
            st, _, _ = self._req("GET", ep, headers=auth_h)
            self.assertEqual(st, 403)
        st_post, _, _ = self._req(
            "POST",
            "/api/admin/notifications/push",
            body={"title": "Spoof", "message": "Attempt"},
            headers=auth_h,
        )
        self.assertEqual(st_post, 403)
        evts = aura_db.list_security_events(limit=30)
        self.assertTrue(any(e.get("event_type") == "admin_forbidden_access" for e in evts))

    def test_07_notifications_endpoint_includes_daily_byok_and_direct_links(self):
        st, _, raw = self._req("GET", "/api/notifications", headers={"Authorization": f"Bearer {self.token_a}"})
        self.assertEqual(st, 200)
        data = json.loads(raw)
        self.assertTrue(data["success"])
        daily = data["daily_byok_reminder"]
        self.assertTrue(daily["enabled"])
        urls = [p["key_url"] for p in daily["providers"]]
        self.assertIn("https://aistudio.google.com/apikey", urls)
        self.assertIn("https://console.groq.com/keys", urls)
        self.assertIn("https://openrouter.ai/keys", urls)

    def test_08_zero_pictographic_emojis_in_production_ui_and_brain(self):
        picto = re.compile(r"[\U0001F300-\U0001FAFF\U0001F1E6-\U0001F1FF\U00002600-\U000026FF\u2700-\u2704\u2708-\u2712\u2728\u274c\u2753-\u2757\u27a1\ufe0f]")
        for fn in ("index.html", "admin.html", "aura_wallpapers.js", "aura_work_ide.js", "aura_web.py", "aura_brain.py"):
            content = (ROOT / fn).read_text(encoding="utf-8", errors="ignore")
            found = picto.findall(content)
            self.assertEqual(len(found), 0, f"Found pictographic emojis in {fn}: {found[:10]}")


if __name__ == "__main__":
    unittest.main()
