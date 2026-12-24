# CHANGELOG — PROJECT AURA

- **2026-12-24 (Day 02–03 / `v49.0` — Identity, 24h Trial, Strict Personal-Key Isolation & 100% Green Suite):**
  - **Google Sign-In & First-Screen Auth (`index.html`, `aura_v40_launch.js`, `aura_db.py`, `aura_web.py`):**
    - Fixed `detectClientDeviceLabel()` `ReferenceError` in `index.html` blocking Firebase Google token exchange.
    - Added non-blocking monochrome `#heroAuthCard` inside `#welcomeHero` (Continue with Google + Username/Password Log In / Create Account) while keeping `#agent-app` and `#welcomeHero`'s closing `</div></div></div>` 100% intact for Open Agentic Web conformance.
    - Added `POST /api/auth/set_username` and OAuth UID persistence (`settings_json.oauth_uid`) so new Google users claim a unique `@username` once and returning Google users resolve cleanly without duplicate accounts.
    - Routed both new Google (`@username`) and new Username/Password registrations through the unified onboarding sequence: **Q1..Q7 -> Cinematic Demo Video -> Instagram-clean Profile/Bio/Highlights/Themes Setup -> API Key Vault Setup**.
  - **24-Hour (1-Day) Free Trial & Strict Personal-Key Isolation (`aura_db.py`, `aura_web.py`, `aura_brain.py`, `coderx_engine.py`, `aura_membership.py`, `aura_v40_launch.js`):**
    - Changed shared-key free trial from 5 days to **1 day (24 hours / 86,400s)** (`BYOK_FREE_TRIAL_DAYS = 1`) with a live 1-second `HH:MM:SS` countdown card (`#sidebarTrialCountdownCard`) in the sidebar and strict post-24h chat/CoderX lock until a personal API key is attached.
    - Enforced **100% strict personal-key isolation**: once a user attaches any personal Gemini, Groq, or OpenRouter key (`has_personal_key`), Founder server keys (`GEMINI_API_KEY`, `GEMINI_API_KEYS`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`) and shared caches are completely deactivated (`strict_personal_key_only = True`) across `AuraBrain` and `CoderX` — never used even as a fallback on HTTP 401/429/5xx.
  - **Full Repository Verification & Day 02–03 Governance (`pytest.ini`, `test_aura_v49_auth_trial_isolation.py`, `.aura-ceo/`):**
    - Fixed cross-suite `sys.path` shadowing, Windows loopback TCP RST (`WinError 10053`) in `AuraLaptopBridge.do_POST`, CSP `127.0.0.1:5055` origin, and blocked-tool execution badges, bringing all **24 root test suites to 270/270 passing (0 failures)**.
    - Published `.aura-ceo/FEATURE_MATRIX.json`, `.aura-ceo/COMPETITOR_ANALYSIS.md`, and `.aura-ceo/research/WEEK_01_MODULAR_ARCHITECTURE.md`.

- **2026-12-23 (Day 01 / `v48.9`):**
  - Initialized `.aura-ceo/` executive structure and workspace `AGENTS.md`.
  - Fixed `/api/auth/firebase` (`urllib.request`) and `/` COOP (`same-origin-allow-popups`) for Firebase Google Sign-In on `https://www.aura-agent.xyz/`.
  - Confirmed Open Agentic Web Stage 1 conformance (`node conformance/check_site.mjs https://www.aura-agent.xyz/` -> `Result: PASS`).
