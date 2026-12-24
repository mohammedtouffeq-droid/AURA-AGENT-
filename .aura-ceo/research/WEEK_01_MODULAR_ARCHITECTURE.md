# TARGET MODULAR ARCHITECTURE — AURA DIVISIONS (WEEK 01 BLUEPRINT)

- **Date:** 2026-12-24
- **Hardware Envelope:** Windows 11 (8 GB RAM, Intel integrated GPU) + Vercel Serverless Production (`https://www.aura-agent.xyz/`)

## 1. Division Boundaries & Strict Invariants

1. **AURA Core (`aura_web.py`, `aura_brain.py`):**
   - Stateless-capable HTTP/SSE gateway + signed session/CSRF validation.
   - **Strict Key Isolation Invariant:** `strict_personal_key_only = True` whenever a user attaches any personal key (`gemini`, `groq`, `openrouter`), zeroing `brain.api_key` and blocking all `ENV` key fallbacks across `AuraBrain` and `CoderXStateGraph`.
2. **AURA Guard & Identity (`aura_db.py`, `aura_membership.py`, `aura_permission_system.py`, `aura_jarvis_hub.py`):**
   - Scrypt password hashing, Firebase Google ID-token verification (`identitytoolkit`), unique `@username` handle registry, per-user HKDF/HMAC Encrypt-then-MAC secret vault, 24-hour free trial & compute-weighted credit ledger, and irreversible-action human consent gate.
3. **AURA Code (`coderx_engine.py`):**
   - AST symbol mapper, atomic `SEARCH/REPLACE` patcher, isolated per-user workspace sandbox, and automatic file rollback on failed verification.
4. **AURA Browser & Open Agentic Web (`runtime/`, `site.js`, `site-actions.js`, `aura_live_browser.py`):**
   - Stage 1 Open Agentic Web runtime (`runtime/` immutable) + Playwright/HTTP dual-mode browser inspection.
5. **AURA Desktop (`aura_computer_use.py`, PWA Desktop Installer):**
   - Opt-in localhost companion bridge (`127.0.0.1:5055`) + `/remote` device pairing with explicit user consent.
6. **AURA Research & Integrations (`aura_research.py`, `aura_plugins.py`):**
   - SSRF-hardened HTTPS connectors + live web citation grounding.
7. **AURA Memory (`aura_db.py` threads/vaults + IndexedDB client vault):**
   - Dual cloud (Turso/SQLite) + signed client vault backup for zero chat loss across serverless cold starts.
8. **AURA Studio (`index.html`, `aura_v40_launch.js`, `aura_wallpapers.js`, `aura_work_ide.js`):**
   - Monochrome 6-theme workspace, living wallpapers, clean profile highlights, and inline live code preview.
