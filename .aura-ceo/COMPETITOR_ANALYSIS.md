# DAY 02 COMPETITOR & UX BENCHMARK — PROJECT AURA

- **Date:** 2026-12-24 (Day 02 / 28)
- **Author:** Google Antigravity (AI CEO)
- **Founder:** Mohammed Ahmed

---

## 1. Benchmark Matrix Against World-Class Products

| Product | Core Strength Worth Studying | Anti-Pattern to Avoid | Concrete Lesson Applied to AURA |
| :--- | :--- | :--- | :--- |
| **Linear** | Sub-50ms keyboard-first transitions, high-contrast monochrome hierarchy, zero decorative noise, clear state badges. | Over-dense settings trees. | Keep `#welcomeHero`, `#heroAuthCard`, and onboarding (`@username` -> `Q1..Q7` -> Profile) monochrome, crisp, and Enter-key navigable. |
| **Cursor** | Workspace-grounded code context, atomic diff previews, verify-after-edit test loops. | Silent edits without verification output. | `CoderXStateGraph` validates AST syntax + sandboxed execution and rolls back automatically on failure while respecting strict user-key isolation. |
| **Raycast** | Instant `Ctrl+K` command launcher, compact utility cards, low RAM footprint on everyday laptops. | Heavy background Electron processes draining 8 GB RAM laptops. | Keep AURA zero-build browser-native + lightweight Python stdlib/SQLite backend tailored for 8 GB RAM Windows 11 machines. |
| **Vercel / v0** | Clean inline live preview + 1-click deploy/share without modal overload. | Cluttered floating action buttons covering content. | Inline `Run Live Preview` & `Inspect Verification Proof` inside tool replies instead of floating corner widgets. |
| **Manus / Autonomous Agents** | Transparent step timeline, explicit human consent before irreversible external actions. | Opaque "magic" claims when a tool is simulated or offline. | Honest status badges (`VERIFIED` / `LIVE` vs `OFFLINE` / `SIMULATED`) and mandatory confirmation on irreversible actions (`check_site.mjs` P4 PASS). |
| **Open Agentic Web (`nsdeploy`)** | Visitor-owned BYOK privacy (`P6`), grounded `website_*` tools (`P3`), explicit irreversible consent (`P4`). | Blocking fullscreen login walls on `/` that break public agentic inspection. | Non-blocking `#heroAuthCard` inside `#welcomeHero` leaves `#agent-app` 100% accessible while offering 1-click Google & `@username` sign-in. |

---

## 2. Critical UX & Architecture Gaps Identified in AURA Today

1. **First-Screen Conversion & Identity Flow (`SOLVED IN v49.0`):**
   - *Before:* Visitors landed on `#welcomeHero` with `#authOverlay` hidden, making Google Sign-In and account creation hard to discover; clicking Google Sign-In threw `ReferenceError: detectClientDeviceLabel is not defined`.
   - *Now (`v49.0`):* Non-blocking `#heroAuthCard` sits cleanly inside `#welcomeHero`, Google Sign-In works end-to-end, new Google users claim a clean `@username`, and all new accounts flow through `Q1..Q7 -> Demo Video -> Clean Profile & Highlights -> Personal API Key Setup`.
2. **Sustainable Zero-Cost Unit Economics (`SOLVED IN v49.0`):**
   - *Before:* 5-day shared trial risked draining Founder API quotas during traffic spikes, and personal-key users could still trigger server env fallbacks if their personal key errored.
   - *Now (`v49.0`):* 1-Day (`24h`) shared free trial with live `HH:MM:SS` sidebar countdown + **100% Strict Personal-Key Isolation** (Founder's `GEMINI_API_KEY`, `GROQ_API_KEY`, and `OPENROUTER_API_KEY` are completely deactivated whenever a user attaches a personal key).
3. **Monolithic `index.html` (`23,100+` lines — Scheduled for Incremental Modularization in Week 01–03):**
   - Extract CSS themes, auth/onboarding controller, and workspace drawers into dedicated cached static assets (`/aura_auth_hero.js`, `/aura_workspace_panels.css`, etc.) without breaking `#welcomeHero`'s closing `</div></div></div>` or `#agent-app`.
