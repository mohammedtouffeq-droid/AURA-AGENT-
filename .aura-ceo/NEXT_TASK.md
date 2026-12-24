# NEXT TASK — DAY 04 & DAY 05 (NON-STOP WEEK 01 EXECUTION)

1. **Day 04 — Measurable Product Requirements & Division Honesty Telemetry (`aura_divisions.py` + `GET /api/system/divisions`):**
   - Implement a lightweight, 8 GB-RAM-friendly division health & capability registry across AURA's 8 core divisions (`Core`, `Browser`, `Code`, `Desktop`, `Research`, `Memory`, `Studio`, `Guard`) reporting honest live vs local-companion vs simulated capabilities (`VERIFIED` / `LOCAL_BRIDGE_REQUIRED` / `BYOK_REQUIRED` / `SIMULATED`), never fake telemetry.
   - Add `.aura-ceo/PRODUCT_REQUIREMENTS.md` defining measurable latency, RAM, security, and test gates for Release Candidate acceptance.
2. **Day 05 — Core Execution & Tool-Verification Reliability Hardening (`aura_brain.py`):**
   - Add bounded per-attempt timeout & transient rate-limit circuit breaker in `AuraBrain._call_api` so sequential Gemini model retries never stall user chat turns past 12–15 seconds while preserving 100% strict personal-key isolation (`strict_personal_key_only`).
   - Verify with unit tests (`test_aura_v49_day04_05_divisions_reliability.py`) and full `pytest` regression run.
