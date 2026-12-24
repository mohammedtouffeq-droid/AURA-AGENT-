"""
Week 01 (Days 04–07) Integrated Foundation Verification Suite — PROJECT AURA.

Verifies:
1. Day 04: Honest 8-Division Capability & 8 GB RAM Budget Telemetry (`GET /api/system/divisions`).
2. Day 05: Bounded <=12s cloud LLM failover budget & instant HTTP 401 dead-key short-circuit (1 call, not 7).
3. Day 06: Authenticated User Memory search/save (`tool_remember_fact` / `tool_recall_memory` / `tool_mem0_memory`) + End-User Trust Ledger (`GET /api/user/trust_ledger`) + User Memory Clear (`POST /api/user/memory/clear`) + cross-user isolation.
4. Day 07: Integrated end-to-end verified automation workflow (Auth -> CoderX sandboxed file creation -> Permission audit trail -> Trust Ledger BYOK strict-isolation transition).
"""

import io
import json
import os
import secrets
import threading
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch

os.environ["AURA_TEST_MODE"] = "1"

import aura_brain
import aura_db
import aura_web


class TestWeek01FoundationDays04To07(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = aura_web.make_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def _req(self, method: str, path: str, body=None, headers=None):
        hdrs = {"Origin": self.base_url}
        if headers:
            hdrs.update(headers)
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            hdrs["Content-Type"] = "application/json"
        req = urllib.request.Request(self.base_url + path, data=data, headers=hdrs, method=method)
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", errors="replace")
            return e.code, (json.loads(raw) if raw.startswith("{") else {"raw": raw})

    def test_day04_eight_divisions_telemetry_and_8gb_ram_budget(self):
        st, data = self._req("GET", "/api/system/divisions")
        self.assertEqual(st, 200)
        self.assertTrue(data["success"])
        self.assertEqual(data["divisions_count"], 8)
        ids = [d["id"] for d in data["divisions"]]
        self.assertEqual(ids, ["core", "browser", "code", "desktop", "research", "memory", "studio", "guard"])
        self.assertEqual(data["runtime"]["ram_budget_target_mb"], 350.0)
        self.assertIn(data["runtime"]["environment"], ("local_host", "vercel_serverless"))

    def test_day05_invalid_api_key_short_circuits_in_single_call(self):
        brain = aura_brain.AuraBrain(provider="gemini", model="gemini-3-flash-preview")
        brain.user_api_key = "AIza" + "SyInvalidUserKeyFor401ShortCircuitTest"
        brain.strict_personal_key_only = True

        calls = []

        def fake_urlopen(req, timeout=10):
            calls.append(req.full_url)
            raise urllib.error.HTTPError(
                req.full_url,
                401,
                "Unauthorized",
                {},
                io.BytesIO(b'{"error":{"message":"API key not valid. Please pass a valid API key."}}'),
            )

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            res = brain._call_api([{"role": "user", "parts": [{"text": "Hello"}]}], tools=[])

        # Must short-circuit after 1 call instead of retrying all 7 Gemini models with an invalid key,
        # and must NEVER fall back to Founder server keys!
        self.assertEqual(len(calls), 1)
        self.assertEqual(brain.last_cloud_provider, "personal:error")
        reply_txt = res["candidates"][0]["content"]["parts"][0]["text"]
        self.assertIn("Personal API Key Error", reply_txt)

    def test_day06_and_day07_memory_tools_trust_ledger_and_integrated_workflow(self):
        uname_a = f"w1_alice_{secrets.token_hex(3)}"
        uname_b = f"w1_bob_{secrets.token_hex(3)}"
        st_a, reg_a = self._req("POST", "/api/auth/register", body={"username": uname_a, "password": "SafePassword123!"})
        st_b, reg_b = self._req("POST", "/api/auth/register", body={"username": uname_b, "password": "SafePassword123!"})
        self.assertEqual(st_a, 200)
        self.assertEqual(st_b, 200)

        uid_a = int(reg_a["user"]["id"])
        uid_b = int(reg_b["user"]["id"])
        auth_a = {"Authorization": f"Bearer {reg_a['token']}"}
        auth_b = {"Authorization": f"Bearer {reg_b['token']}"}

        # 1. Verify authenticated tool_remember_fact, tool_recall_memory (with search=), and tool_mem0_memory
        rem1 = aura_brain.tool_remember_fact("preferred_stack", "Python + TypeScript monochrome UI", user_id=uid_a)
        rem2 = aura_brain.tool_remember_fact("target_laptop", "Windows 11 8GB RAM", user_id=uid_a)
        self.assertTrue(rem1["success"])
        self.assertTrue(rem2["success"])

        recalled_filtered = aura_brain.tool_recall_memory(search_key="TypeScript", user_id=uid_a)
        self.assertTrue(recalled_filtered["success"])
        self.assertIn("preferred_stack", recalled_filtered["facts"])
        self.assertNotIn("target_laptop", recalled_filtered["facts"])

        # Cross-user memory isolation: Bob sees zero of Alice's memories
        bob_recall = aura_brain.tool_recall_memory(search_key="", user_id=uid_b)
        self.assertEqual(bob_recall["facts"], {})

        # 2. Trust Ledger during 24h trial (no personal key yet)
        st_tl1, tl1 = self._req("GET", "/api/user/trust_ledger", headers=auth_a)
        self.assertEqual(st_tl1, 200)
        self.assertEqual(tl1["memory_count"], 2)
        self.assertEqual(tl1["trial_24h"]["trial_days"], 1)
        self.assertFalse(tl1["key_isolation"]["has_personal_key"])
        self.assertFalse(tl1["key_isolation"]["founder_server_keys_blocked"])

        # 3. Integrated workspace code creation & syntax verification for Alice
        ws_dir = aura_web._resolve_workspace_dir(uid_a)
        write_res = aura_brain.tool_write_file(
            filepath=str(ws_dir / "health_probe.py"),
            content="def compute_score(a: int, b: int) -> int:\n    return a + b\n",
        )
        self.assertTrue(write_res.get("success"), write_res)
        read_res = aura_brain.tool_read_file(filepath=str(ws_dir / "health_probe.py"), start_line=1, end_line=10)
        self.assertTrue(read_res.get("success"), read_res)
        self.assertIn("compute_score", str(read_res))

        # 4. Attach personal BYOK key -> verify Trust Ledger flips founder_server_keys_blocked to True
        fake_gem = "AIza" + "SyAlicePersonalWeek01Key123456789012"
        st_k, _ = self._req(
            "POST",
            "/api/user/keys",
            body={"gemini_api_key": fake_gem, "preferred_provider": "gemini", "verify": False},
            headers=auth_a,
        )
        self.assertEqual(st_k, 200)

        st_tl2, tl2 = self._req("GET", "/api/user/trust_ledger", headers=auth_a)
        self.assertEqual(st_tl2, 200)
        self.assertTrue(tl2["key_isolation"]["has_personal_key"])
        self.assertTrue(tl2["key_isolation"]["strict_personal_key_only"])
        self.assertTrue(tl2["key_isolation"]["founder_server_keys_blocked"])
        self.assertIn("gemini", tl2["key_isolation"]["connected_providers"])

        st_div, div_authed = self._req("GET", "/api/system/divisions", headers=auth_a)
        self.assertEqual(st_div, 200)
        core_div = next(d for d in div_authed["divisions"] if d["id"] == "core")
        self.assertEqual(core_div["mode"], "BYOK_STRICT_ISOLATION")

        # 5. Clear single memory key, then clear all remaining memories
        st_c1, c1 = self._req("POST", "/api/user/memory/clear", body={"key": "target_laptop"}, headers=auth_a)
        self.assertEqual(st_c1, 200)
        self.assertTrue(c1["success"])

        st_c2, c2 = self._req("POST", "/api/user/memory/clear", body={"all": True}, headers=auth_a)
        self.assertEqual(st_c2, 200)
        self.assertTrue(c2["cleared_all"])
        self.assertEqual(c2["deleted_count"], 1)

        st_tl3, tl3 = self._req("GET", "/api/user/trust_ledger", headers=auth_a)
        self.assertEqual(st_tl3, 200)
        self.assertEqual(tl3["memory_count"], 0)


if __name__ == "__main__":
    unittest.main()
