"""
AURA v37 — Liberty Flagship Edition Verification Suite:
- Live Web Research & Citations engine (aura_research.py + POST /api/research/search)
- Liberty Engineering & Product Council synthesis framing
- Context-aware follow-up generator
- Instant Stop Generation button (#btnStopGen + AbortController)
- Ctrl+K Command Palette (#auraCmdPaletteBackdrop)
- Perplexity Citations strip, Message Actions, Download Code button, and 0 UI emojis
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
import aura_research
from aura_web import make_server

ROOT = Path(__file__).resolve().parent


class TestAuraV37LibertyFlagship(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.port = 5067
        cls.server = make_server("127.0.0.1", cls.port)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        time.sleep(0.35)

        cls.uname = f"v37_liberty_{int(time.time())}"
        reg = aura_db.register_user(cls.uname, "LibertyFlag#2026")
        assert reg.get("success"), reg
        cls.token = reg["token"]

    @classmethod
    def tearDownClass(cls):
        try:
            aura_db.admin_delete_user(cls.uname)
        except Exception:
            pass
        try:
            cls.server.shutdown()
            cls.server.server_close()
        except Exception:
            pass

    def _post(self, path: str, body: dict, headers=None):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json", **(headers or {})},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode("utf-8"))

    def test_01_research_helpers_grounding_council_and_followups(self):
        cits = [
            {"id": 1, "title": "SQLite Docs", "domain": "sqlite.org", "snippet": "WAL mode improves concurrency.", "url": "https://sqlite.org/wal.html"}
        ]
        inst = aura_research.build_web_grounding_instruction("SQLite WAL mode", cits)
        self.assertIn("[1] SQLite Docs (sqlite.org)", inst)
        self.assertIn("Cite source numbers inline", inst)

        council = aura_research.build_council_instruction()
        self.assertIn("LIBERTY ENGINEERING & PRODUCT COUNCIL MODE", council)
        self.assertIn("Architecture & First Principles", council)
        self.assertIn("Security & Edge Cases", council)

        fups = aura_research.generate_smart_followups("Build a dark calculator in HTML CSS JS", "```html\n<div></div>```")
        self.assertEqual(len(fups), 3)
        self.assertTrue(any("XSS" in f or "responsive" in f for f in fups))

        distilled = aura_research.distill_search_query(
            "Compare SQLite WAL mode vs PostgreSQL for a 500-student college portal in 6 concise bullets."
        )
        self.assertIn("SQLite", distilled)
        self.assertIn("PostgreSQL", distilled)
        self.assertNotIn("bullets", distilled.lower())

    def test_02_research_search_endpoint_requires_auth_and_validates(self):
        st_unauth, _ = self._post("/api/research/search", {"query": "python"})
        self.assertEqual(st_unauth, 401)
        auth_h = {"Authorization": f"Bearer {self.token}"}
        st_empty, _ = self._post("/api/research/search", {"query": ""}, headers=auth_h)
        self.assertEqual(st_empty, 400)

    def test_03_liberty_flagship_ui_controls_present_and_zero_emojis(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        for marker in (
            'id="btnStopGen"',
            'function stopActiveGeneration()',
            'id="auraCmdPaletteBackdrop"',
            'function openAuraCommandPalette()',
            'id="btnComposerWebSearch"',
            'id="btnComposerCouncil"',
            'function renderTurnCitations(',
            'function attachMessageFooterActions(',
            'class="btn-download-code"',
            'AURA · BY LIBERTY',
        ):
            self.assertIn(marker, html, f"Missing Liberty v37 UI control: {marker}")

        picto = re.compile(r"[\U0001F300-\U0001FAFF\U0001F1E6-\U0001F1FF\U00002600-\U000026FF\u2700-\u2704\u2708-\u2712\u2728\u274c\u2753-\u2757\u27a1\ufe0f]")
        for fn in ("index.html", "admin.html", "aura_research.py", "aura_web.py", "aura_brain.py"):
            found = picto.findall((ROOT / fn).read_text(encoding="utf-8", errors="ignore"))
            self.assertEqual(len(found), 0, f"Found pictographic emojis in {fn}: {found[:8]}")


if __name__ == "__main__":
    unittest.main()
