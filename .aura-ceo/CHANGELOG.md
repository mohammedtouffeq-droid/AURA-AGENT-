# CHANGELOG — PROJECT AURA

- **2026-12-26 (`v50.0` — Dedicated Login Gate, Clean Composer, 9-State Deep Coder & 4 Signature Systems):**
  - **1st-Screen Full-Viewport Login Page Gate (`index.html`, `aura_signature_ui.js`, `aura_db.py`):**
    - Added `<body class="aura-auth-gate-active">` + `#auraLoginGateScreen` so unauthenticated visitors never drop straight into the chat box; they choose **Continue with Google**, **Username & Password (`Log In` / `Create Account`)**, or **Continue as Guest** first, while `<section id="assistant">` (`#agent-app`) stays uncovered below the `100dvh` fold for Open Agentic Web Stage 1 conformance.
    - Extended `export_user_vault()` and `restore_user_vault()` to include `aura_project_twin` and `aura_artifact_mesh` alongside chats, messages, memories, and projects so both Google and Username/Password accounts keep 100% unified durable data.
  - **Clean Chat Composer ("wo dibba") & Live Thinking + Execution Trace (`aura_signature_ui.js`, `aura_web.py`, `aura_brain.py`):**
    - Streamlined the chat input bar into crisp primary pills (`Engine`, `Coder`, `Deep Research`, `Proof & Twin`, `+ More`) while keeping all legacy control IDs intact.
    - Added live SSE `trace_step` streaming (`SCAN_REPO`, `PLAN`, `EXECUTE_STEP`, `FINAL_VERIFY`, `DONE`) rendered in a collapsible Antigravity-style **Thinking & Verified Actions** accordion above every assistant reply.
    - Granted complex coding, research, and architecture turns an extended **Deep-Work Budget** (`45s` model budget, `8192` max output tokens, `thinkingLevel = "HIGH"`) while keeping casual chats fast (`<= 11.5s`).
  - **Deep Coder Roadmap & 4 Signature Capabilities (`aura_signature_core.py`, `test_aura_v50_login_coder_signature.py`):**
    - **`CapabilityRouter` + `AuthorityHierarchyGuard` + `VerificationLadder`:** Task complexity & local-Ollama/BYOK routing, OWASP untrusted-file prompt-injection quarantine, and deterministic Python AST / JSON / JS / HTML syntax verification.
    - **`ProofGraphEngine`:** Decomposes answers into atomic claims bound to live citations, deterministic math calculations (`calc_*`), tool observations, and verification checks with honest `evidence_coverage_pct`.
    - **`TimeMachineLedger`:** Automatic pre-write SHA-256 file snapshots + unified diff previews + **1-Click `Undo` (`POST /api/signature/time_machine/rollback`)** restoring workspace files byte-for-byte.
    - **`ProjectTwinStore`:** Inspectable user-owned project memory cards (`DECISION`, `CONSTRAINT`, `ARCHITECTURE`, `PREFERENCE`) with conflict notes and `[Edit]`, `[Mark Outdated]`, `[Change Scope]`, `[Forget]`.
    - **`ArtifactMeshRegistry`:** Captures versioned deliverables (`code_patch`, `decision_matrix`, `research_brief`, `specification`) with 1-click `.md` download (`GET /api/signature/artifacts/export`).

- **2026-12-24 (`v49.0–v49.4`):**
  - Google Sign-In (`detectClientDeviceLabel`), `@username` + Q1..Q7 onboarding, 1-day (24h) free trial + 100% strict BYOK personal-key isolation, 8-division telemetry (`/api/system/divisions`), Trust Ledger (`/api/user/trust_ledger`), Browser `<form>` staging & irreversible action gate, and CoderX multi-file atomic rollback.
