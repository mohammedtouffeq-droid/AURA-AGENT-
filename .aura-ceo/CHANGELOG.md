# CHANGELOG — PROJECT AURA

- **2026-12-24 (Week 01 Complete — Days 04–07 / `v49.3`):**
  - **Day 04 (`aura_divisions.py`, `GET /api/system/divisions`, `.aura-ceo/PRODUCT_REQUIREMENTS.md`):** Added honest 8-division runtime capability & 8 GB RAM budget telemetry registry (`Core`, `Browser`, `Code`, `Desktop`, `Research`, `Memory`, `Studio`, `Guard`) and measurable Release Candidate acceptance gates.
  - **Day 05 (`aura_brain.py`):** Bounded `_call_api` total wall-clock failover ceiling to `<= 11.5s` and added instant `HTTP 401` / `API_KEY_INVALID` dead-key short-circuit (`1` request instead of `7` sequential model retries) while preserving 100% strict personal-key isolation (`last_cloud_provider = "personal:error"`).
  - **Day 06 (`aura_db.py`, `aura_web.py`):** Fixed authenticated `get_user_memories(user_id, search="")` and `save_user_memory(..., category="fact")` signatures for `tool_remember_fact` / `tool_recall_memory` / `tool_mem0_memory`, added `clear_user_memories()`, and shipped `GET /api/user/trust_ledger` + `POST /api/user/memory/clear`.
  - **Day 07 (`test_aura_v49_week01_foundation.py`):** Added integrated end-to-end verification across all 8 divisions, 401 circuit breaker, user memory tools, CoderX workspace file execution, and Trust Ledger BYOK isolation transition (**273/273 root tests passing**).

- **2026-12-24 (Day 02–03 / `v49.0–v49.2`):**
  - Fixed `detectClientDeviceLabel()` `ReferenceError`, added non-blocking 1st-screen `#heroAuthCard` inside `#welcomeHero`, added `POST /api/auth/set_username` + `Q1..Q7 -> Demo Video -> Profile/Highlights/Themes -> API Key` onboarding, switched free trial to **24 hours (1 day)** with live sidebar `HH:MM:SS` countdown, enforced **100% strict personal-key isolation** across `AuraBrain` and `CoderX`, and achieved 100% green `270/270` pytest + live `check_site.mjs` `Result: PASS` on `https://www.aura-agent.xyz/`.

- **2026-12-23 (Day 01 / `v48.9`):**
  - Initialized `.aura-ceo/` executive structure and `AGENTS.md`; fixed `/api/auth/firebase` stdlib `urllib` and `/` COOP `same-origin-allow-popups`.
