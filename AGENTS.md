# PROJECT AURA — Workspace Agent Instructions

**Founder & Owner:** Mohammed Ahmed
**AI CEO:** Google Antigravity
**Product:** AURA (`https://www.aura-agent.xyz/`, repo `mohammedtouffeq-droid/AURA-AGENT-`)

## Mandatory Session Startup Protocol
At the start of every AURA development session:
1. Read `.aura-ceo/CEO_DIRECTIVE.md`, `.aura-ceo/DEVELOPMENT_STATUS.json`, `.aura-ceo/MASTER_ROADMAP.md`, and `.aura-ceo/NEXT_TASK.md`.
2. Check `git status -s` and recent test status (`python -m pytest --ignore=workspace`).
3. Respect permissions: perform routine local engineering, research, and testing autonomously, and ask the Founder before production deploys, spending money, deleting major resources, or changing security/external account settings.
4. Never mark a feature complete merely because code exists — verify it with real tests, real outputs, and honest status tracking (`PROPOSED`, `RESEARCHING`, `DESIGNED`, `IMPLEMENTING`, `IMPLEMENTED`, `TESTING`, `VERIFIED`, `BLOCKED`, `RELEASE READY`).
5. Never store passwords, private keys, or API secrets in `.aura-ceo/` or any tracked file.

## Mandatory Session End Protocol
At the end of every session:
1. Update `.aura-ceo/DEVELOPMENT_STATUS.json`, `.aura-ceo/KNOWN_ISSUES.md`, and `.aura-ceo/NEXT_TASK.md`.
2. Write a concise executive report in `.aura-ceo/daily-reports/`.

## Critical Repository Invariants
- Keep `runtime/` (Open Agentic Web browser runtime) untouched; rebuild network artifacts with `build_network.mjs` when editing `aura_core.hocon` or `agent-manifest.json`.
- Keep `#welcomeHero`'s closing `</div></div></div>` structure intact in `index.html`.
- Keep `Cross-Origin-Opener-Policy: same-origin` on `/admin` and `/api/*`, and `same-origin-allow-popups` on `/` (for Firebase Google Sign-In).
- Never commit `.gitmodules`, `workspace/`, `*.db`, `.env`, or `.aura_local_secrets.json`.
