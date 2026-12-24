# CHANGELOG — PROJECT AURA

- **2026-12-24 (Week 02 Part 1 — Days 08–11 / `v49.4`):**
  - **Day 08–09 (`aura_live_browser.py`):** Added structured `<form>` DOM extraction (`action_url`, `method`, sensitive field detection, `requires_human_confirmation`), safe non-submitting `prepare_form_draft()` with `[MASKED_UNTIL_USER_CONFIRM]` secret redaction, honest `execution_mode_honest` tab metadata, and human-in-the-loop irreversible click/submit confirmation gating (`confirmed=True` required for payment/checkout/delete controls).
  - **Day 10–11 (`coderx_engine.py`, `test_aura_v49_week02_browser_coderx.py`):** Added `AiderDiffPatcher.apply_multi_file_transaction()` for all-or-nothing multi-file patching with Python AST syntax validation and byte-for-byte rollback, plus automatic companion `test_<module>.py` unit-test execution & self-healing inside `CoderXStateGraph.run()` (**276/276 root tests passing**).

- **2026-12-24 (Week 01 Complete — Days 04–07 / `v49.3`):**
  - Shipped `aura_divisions.py` + `GET /api/system/divisions` (verified `39.9 MB` RSS live on Vercel, 9x under 350 MB 8 GB-laptop budget), `.aura-ceo/PRODUCT_REQUIREMENTS.md`, `<= 11.5s` failover ceiling + 1-call HTTP 401 circuit breaker in `aura_brain.py`, authenticated memory search/save fix in `aura_db.py`, and `GET /api/user/trust_ledger` + `POST /api/user/memory/clear`.

- **2026-12-24 (Day 02–03 / `v49.0–v49.2`):**
  - Fixed `detectClientDeviceLabel()` `ReferenceError`, added non-blocking 1st-screen `#heroAuthCard` inside `#welcomeHero`, added `POST /api/auth/set_username` + `Q1..Q7 -> Demo Video -> Profile/Highlights/Themes -> API Key` onboarding, switched free trial to **24 hours (1 day)** with live sidebar `HH:MM:SS` countdown, enforced **100% strict personal-key isolation** across `AuraBrain` and `CoderX`, and verified `check_site.mjs` `Result: PASS` live on `https://www.aura-agent.xyz/`.

- **2026-12-23 (Day 01 / `v48.9`):**
  - Initialized `.aura-ceo/` executive structure and `AGENTS.md`; fixed `/api/auth/firebase` stdlib `urllib` and `/` COOP `same-origin-allow-popups`.
