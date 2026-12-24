# PRODUCT REQUIREMENTS & MEASURABLE ACCEPTANCE GATES — PROJECT AURA

- **Program:** 28-Day Executive Engineering Plan
- **Founder & Chairman:** Mohammed Ahmed
- **AI CEO:** Google Antigravity
- **Target Hardware Baseline:** Windows 11 Laptop (8 GB RAM, Intel integrated graphics) + Vercel Serverless Cloud (`https://www.aura-agent.xyz/`)

## 1. Non-Negotiable Release Gates

| Gate ID | Dimension | Measurable Target | Verification Method |
| :--- | :--- | :--- | :--- |
| **G-01** | **Identity & Onboarding** | Google Sign-In + Username/Password on 1st screen (`#heroAuthCard`), mandatory unique `@username` (`3..32` chars), and Q1..Q7 -> Demo Video -> Profile/Themes -> API Key sequence with 0 console `ReferenceError`s. | `test_aura_v49_auth_trial_isolation.py` + live `/api/auth/firebase_config` (`enabled: true`). |
| **G-02** | **24h Trial & Key Isolation** | 1-day (`86,400s`) shared-key trial with live `HH:MM:SS` countdown; **0% Founder server key usage** (`strict_personal_key_only = True`) the instant a user attaches any personal Gemini/Groq/OpenRouter key, even on HTTP 401/429/5xx. | `test_aura_v49_auth_trial_isolation.py` + `GET /api/user/trust_ledger`. |
| **G-03** | **Turn Latency & Failover** | Cloud LLM dispatch budget `<= 11.5s` (`<= 10.5s` with tools); invalid API keys (`HTTP 401` / `API_KEY_INVALID`) short-circuit remaining models in `0ms` (1 call, not 7). | `test_aura_v49_week01_foundation.py`. |
| **G-04** | **8 GB RAM Footprint** | Single Python gateway process idle RSS `<= 350 MB`; bounded thread pools, bounded 128-entry TTL cache, and zero mandatory local GPU models. | `GET /api/system/divisions` runtime memory telemetry. |
| **G-05** | **Permissions & Memory Control** | Every privileged tool gated by `permission_manager` + JARVIS Kill Switch (`ask_first`); authenticated users can inspect decisions (`GET /api/user/trust_ledger`) and search/delete/wipe their own memories (`tool_remember_fact`, `tool_recall_memory`, `POST /api/user/memory/clear`) with strict cross-user isolation. | `test_aura_v49_week01_foundation.py` + `test_aura_security_p0_p1.py`. |
| **G-06** | **Open Agentic Web Conformance** | `runtime/` untouched, `#welcomeHero` `</div></div></div>` & `#agent-app` unobstructed, visitor router key isolated. | `node conformance/check_site.mjs` (`Result: PASS` local & live). |
| **G-07** | **Zero-Slop Visual Standard** | `0` decorative pictographic emojis across production UI/backend files; monochrome Apple/Linear/Vercel-grade typography; honest capability badges (`VERIFIED_LIVE`, `LOCAL_COMPANION_REQUIRED`, `SIMULATED_FALLBACK`). | `test_aura_v36_fortress_byok_admin.py::test_08` + `aura_divisions.py`. |
| **G-08** | **Full Regression Suite** | `100%` pass rate across all root `pytest` suites (`>= 274` tests, `0` failures). | `python -m pytest -q`. |

## 2. Eight Core Product Divisions

1. **AURA Core (`aura_web.py`, `aura_brain.py`)** — Gateway, multi-provider reasoning, tool dispatch, bounded failover, strict BYOK isolation.
2. **AURA Browser (`aura_live_browser.py`, `runtime/`)** — Local Playwright live browser automation, cloud HTTP reader fallback, Open Agentic Web network.
3. **AURA Code (`coderx_engine.py`)** — Workspace-confined AST mapper, atomic SEARCH/REPLACE diff patcher, syntax verification & rollback.
4. **AURA Desktop (`aura_desktop_os.py`, `aura_computer_use.py`)** — Opt-in localhost companion bridge (`127.0.0.1:5055`) & mobile `/remote` pairing with granular permissions.
5. **AURA Research (`aura_research.py`, `aura_plugins.py`)** — Live web search citations & SSRF-guarded HTTPS plugin connectors.
6. **AURA Memory (`aura_db.py`)** — SQLite / Turso LibSQL persistence, encrypted BYOK & plugin secrets, user-controlled long-term memory facts.
7. **AURA Studio (`aura_v40_launch.js`, `aura_media_engine.py`, `godot_engine_manager.py`)** — Monochrome workspace UI, procedural/cloud media synthesis, portable Godot 4.3 builder.
8. **AURA Guard (`aura_permission_system.py`, `aura_jarvis_hub.py`)** — Permission gatekeeper, output secret scrubber, CSRF/CSP/COOP hardening, JARVIS emergency Kill Switch.
