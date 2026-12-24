# MASTER ROADMAP — PROJECT AURA (28-DAY EXECUTIVE PLAN)

## Week 01 (Days 01–07): Audit, Architecture & Core Foundation — `COMPLETED & VERIFIED`
- **Day 01:** Complete existing repository audit (`aura_web.py`, `aura_brain.py`, `index.html`, test suites, live Vercel production) -> `VERIFIED`
- **Day 02:** Competitor & UX benchmark study (`.aura-ceo/COMPETITOR_ANALYSIS.md`), `FEATURE_MATRIX.json`, Google Sign-In + 1st-screen login + `@username` onboarding, 24h free trial + strict personal-key isolation (`v49.0–v49.2`) -> `VERIFIED`
- **Day 03:** Target modular architecture specification (`.aura-ceo/research/WEEK_01_MODULAR_ARCHITECTURE.md` across `Core`, `Browser`, `Code`, `Desktop`, `Research`, `Memory`, `Studio`, `Guard`) -> `VERIFIED`
- **Day 04:** Measurable product requirements (`.aura-ceo/PRODUCT_REQUIREMENTS.md`) & honest 8-division capability telemetry (`aura_divisions.py` + `GET /api/system/divisions`) -> `VERIFIED`
- **Day 05:** Core execution & tool-verification reliability hardening (`<= 11.5s` wall-clock failover ceiling + instant `0ms` HTTP 401 dead-key short-circuit in `AuraBrain._call_api`) -> `VERIFIED`
- **Day 06:** End-user Permissions & Memory architecture audit (fixed authenticated `get_user_memories(..., search=)` & `save_user_memory(..., category=)` contract, added `GET /api/user/trust_ledger` + `POST /api/user/memory/clear`) -> `VERIFIED`
- **Day 07:** First integrated end-to-end verified automation suite (`test_aura_v49_week01_foundation.py`) -> `VERIFIED`

## Week 02 (Days 08–14): Real-World Execution Intelligence — `IN_PROGRESS (DAYS 08–11 VERIFIED)`
- **Day 08–09:** Browser controller structured `<form>` DOM inspection, sensitive-field masked draft staging (`prepare_form_draft`), and human-in-the-loop irreversible click/submit confirmation gate (`aura_live_browser.py`) -> `VERIFIED`
- **Day 10–11:** CoderX atomic multi-file transaction patcher (`apply_multi_file_transaction` with all-or-nothing rollback) & automatic companion `test_<module>.py` unit-test verification inside `CoderXStateGraph` (`coderx_engine.py`) -> `VERIFIED`
- **Day 12–13:** Desktop companion bridge (`127.0.0.1:5055`) 1-click pairing diagnostics & failure recovery state machine -> `PENDING`
- **Day 14:** Week 02 integrated automated regression benchmark -> `PENDING`

## Week 03 (Days 15–21): Premium Human-Designed Product Experience
- Break up `23,045`-line `index.html` monolith into clean modular components, surface the Trust Ledger & 8-Division status cleanly in Settings without clutter, and verify mobile/desktop responsiveness.

## Week 04 (Days 22–28): Reliability, Evaluation & Release Candidate
- Persistent memory quality tests, security/privacy verification, 8 GB RAM optimization, full documentation, and Release Candidate assessment.
