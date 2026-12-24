"""
Week 02 (Days 08–11) Real-World Execution Intelligence Suite — PROJECT AURA.

Verifies:
1. Browser Structured Form Extraction (`GET` search vs `POST` payment/sensitive forms),
   `prepare_form_draft()` sensitive-field masking, and Human-in-the-Loop irreversible click gate.
2. CoderX `AiderDiffPatcher.apply_multi_file_transaction()` atomic multi-file commit
   and byte-for-byte multi-file rollback when any file in the transaction fails syntax/matching.
3. CoderX `CoderXStateGraph` automatic companion `test_<module>.py` unit-test verification,
   self-healing retry on assertion failure, and rollback if companion tests keep failing.
"""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ["AURA_TEST_MODE"] = "1"

import aura_live_browser
import coderx_engine


class TestWeek02BrowserAndCoderX(unittest.TestCase):
    def test_browser_structured_forms_draft_staging_and_irreversible_gate(self):
        sample_html = """
        <html>
          <head><title>Checkout Portal</title></head>
          <body>
            <h1>Order Summary</h1>
            <form id="searchForm" action="/search" method="GET">
              <input type="text" name="q" placeholder="Search docs" />
              <button type="submit">Find</button>
            </form>
            <form id="payForm" action="/billing/charge" method="POST">
              <input type="text" name="full_name" placeholder="Full Name" required />
              <input type="password" name="card_cvv" placeholder="CVV" required />
              <button type="submit">Pay Now $49</button>
            </form>
          </body>
        </html>
        """
        extractor = aura_live_browser._DomExtractor("https://shop.example.com/checkout")
        extractor.feed(sample_html)
        self.assertEqual(len(extractor.forms), 2)
        self.assertFalse(extractor.forms[0]["requires_human_confirmation"])
        self.assertTrue(extractor.forms[1]["requires_human_confirmation"])
        self.assertTrue(any(f["sensitive"] for f in extractor.forms[1]["fields"]))

        mgr = aura_live_browser.LiveBrowserManager()
        uid = "week02_test_user"
        sess = mgr._get_session(uid)
        tab = mgr._resolve_tab(sess)
        mgr._apply_snapshot_to_tab(
            tab,
            {
                "url": "https://shop.example.com/checkout",
                "title": "Checkout Portal",
                "page_text": "Order Summary",
                "headings": extractor.headings,
                "elements": extractor.elements,
                "forms": extractor.forms,
                "engine": "cloud_dom",
            },
            push_history=True,
        )

        # Stage form draft without submitting and confirm sensitive CVV is masked
        draft_res = mgr.prepare_form_draft(uid, {"full_name": "Mohammed Ahmed", "card_cvv": "999"}, form_index=1)
        self.assertTrue(draft_res["success"])
        self.assertFalse(draft_res["draft"]["submitted"])
        self.assertEqual(draft_res["draft"]["staged_fields"]["card_cvv"], "[MASKED_UNTIL_USER_CONFIRM]")

        # Clicking "Pay Now $49" without confirmed=True MUST stop and request confirmation
        pay_btn = next(el for el in tab.elements if "pay now" in el.get("text", "").lower())
        blocked = mgr.perform_action(uid, "click", element_index=pay_btn["index"], confirmed=False)
        self.assertFalse(blocked["success"])
        self.assertTrue(blocked["confirmation_required"])

        # With explicit confirmed=True, the gate permits execution
        allowed = mgr.perform_action(uid, "click", element_index=pay_btn["index"], confirmed=True)
        self.assertIn("tabs", allowed)

    def test_coderx_multi_file_atomic_transaction_and_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            f1 = ws / "math_ops.py"
            f1.write_text("def add(a, b):\n    return a - b\n", encoding="utf-8")

            # Transaction 1: File 1 valid patch + File 2 invalid Python syntax -> ZERO files changed!
            bad_tx = coderx_engine.AiderDiffPatcher.apply_multi_file_transaction(
                {
                    "math_ops.py": "<<<<<<< SEARCH\n    return a - b\n=======\n    return a + b\n>>>>>>> REPLACE",
                    "broken_helper.py": "def broken(:\n    pass\n",
                },
                workspace_root=ws,
            )
            self.assertFalse(bad_tx["success"])
            self.assertEqual(f1.read_text(encoding="utf-8"), "def add(a, b):\n    return a - b\n")
            self.assertFalse((ws / "broken_helper.py").exists())

            # Transaction 2: Both files valid -> atomically committed
            good_tx = coderx_engine.AiderDiffPatcher.apply_multi_file_transaction(
                {
                    "math_ops.py": "<<<<<<< SEARCH\n    return a - b\n=======\n    return a + b\n>>>>>>> REPLACE",
                    "extra_ops.py": "def mul(a, b):\n    return a * b\n",
                },
                workspace_root=ws,
            )
            self.assertTrue(good_tx["success"], good_tx)
            self.assertIn("return a + b", f1.read_text(encoding="utf-8"))
            self.assertTrue((ws / "extra_ops.py").is_file())

    def test_coderx_state_graph_companion_unittest_self_heal(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            comp_test = ws / "test_pricing.py"
            comp_test.write_text(
                "import unittest\nimport pricing\n\n"
                "class TestPricing(unittest.TestCase):\n"
                "    def test_discount(self):\n"
                "        self.assertEqual(pricing.apply_discount(100, 20), 80)\n\n"
                "if __name__ == '__main__':\n    unittest.main()\n",
                encoding="utf-8",
            )

            graph = coderx_engine.CoderXStateGraph(workspace=ws)
            # Iteration 1 returns buggy formula (100 + 20 = 120 -> companion test fails!)
            # Iteration 2 sees companion unittest failure and fixes it (100 - 20 = 80 -> PASS!)
            responses = [
                "def apply_discount(price, off):\n    return price + off\n",
                "def apply_discount(price, off):\n    return price - off\n",
            ]
            with patch.object(graph.router, "generate", side_effect=responses):
                res = graph.run("Implement apply_discount(price, off)", "pricing.py", max_iterations=3)

            self.assertTrue(res["success"], res)
            self.assertEqual(res["iterations_taken"], 2)
            self.assertIn("[Companion Test test_pricing.py: PASS]", res["terminal_output"])


if __name__ == "__main__":
    unittest.main()
