# KNOWN ISSUES — PROJECT AURA

1. **Frontend Monolith (`index.html` = 22,947 lines):** Hard to maintain, slow initial parse (~1.3 MB), and contains overlapping/dense modals and popovers that need systematic cleanup in Week 03.
2. **Duplicate Test Files in `workspace/`:** Running bare `pytest` without `--ignore=workspace` fails collection with 182 errors due to historical generated mission tests in `workspace/user_*`.
3. **Pre-existing Failing Tests Outside Core Web Suite:** Earlier full root run (`--ignore=workspace`) showed 5 non-UI failures in `test_aura_models.py`, `test_aura_models_v2_engines.py` (camera prompt wording), `test_aura_reliability_fixes.py` (data URI vs `/media/...` image embedding), and `test_aura_sovereign_v5.py` (`test_aura_v36_fortress_byok_admin.py` flagged by secret hygiene scan due to synthetic test key strings).
4. **Live Google Sign-In (`v48.9`) User Verification Pending:** Backend `/api/auth/firebase` (401 on invalid token) and `COOP: same-origin-allow-popups` are verified live; end-to-end browser sign-in with the Founder's real Google account awaits Founder confirmation.
5. **Vercel Env Propagation on GitHub Push:** `FIREBASE_*` env vars required explicit `create_deployment` + `assign_alias` on `aura-agent`; verify future GitHub auto-deploys retain env vars.
