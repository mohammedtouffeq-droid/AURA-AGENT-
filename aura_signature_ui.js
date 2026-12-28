/*
 * AURA Signature Workspace & Dedicated Login Gate Controller (v50.0)
 *
 * 1. Dedicated Full-Viewport Login Page Gate (#auraLoginGateScreen):
 *    - Prevents unauthenticated visitors from landing directly inside the chat box.
 *    - Offers Continue with Google, Username & Password (Log In / Create Account),
 *      and Continue as Guest, with unified encrypted account data persistence.
 *    - Keeps <section id="assistant"> (#agent-app) uncovered in normal flow below
 *      the 100dvh gate so Open Agentic Web Stage-1 conformance passes 100%.
 * 2. Clean Chat Composer Box ("wo dibba"):
 *    - Keeps primary controls focused: Engine, Coder Mode, Deep Research, Proof & Twin,
 *      and a single "+ More" overflow menu housing secondary tools.
 * 3. Antigravity-Style Live Thinking & Execution Trace Accordion:
 *    - Streams live state-machine steps (SCAN_REPO, PLAN, EXECUTE_STEP, FINAL_VERIFY, DONE)
 *      with elapsed timing directly above each assistant reply.
 * 4. Four Signature Capabilities UI (ProofGraph, Time Machine, Project Twin, Artifact Mesh).
 *    - Pure monochrome Apple/Linear/Vercel aesthetic, zero decorative emojis.
 */
(function () {
    'use strict';

    let _gateMode = 'email';
    let _latestProofGraph = null;
    let _activeSigTab = 'proof';

    function esc(s) {
        return String(s == null ? '' : s)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;');
    }

    function getAuthHeaders(extra) {
        const h = Object.assign({ 'Content-Type': 'application/json' }, extra || {});
        try {
            const tok = (typeof authToken === 'string' && authToken) || sessionStorage.getItem('aura_auth_token') || '';
            if (tok) h['Authorization'] = 'Bearer ' + tok;
            const csrf = (typeof csrfToken === 'string' && csrfToken) || localStorage.getItem('aura_csrf_token') || '';
            if (csrf) h['X-CSRF-Token'] = csrf;
        } catch (_) {}
        return h;
    }

    function injectStyles() {
        if (document.getElementById('auraSignatureV50Styles')) return;
        const st = document.createElement('style');
        st.id = 'auraSignatureV50Styles';
        st.textContent = `
            /* 1. Dedicated First-Screen Login Page Gate (No direct drop into chat box) */
            body.aura-auth-gate-active .sidebar,
            body.aura-auth-gate-active .top-bar,
            body.aura-auth-gate-active .mobile-top-bar,
            body.aura-auth-gate-active #chatStream,
            body.aura-auth-gate-active .bottom-dock-wrapper,
            body.aura-auth-gate-active #dailyByokReminderBanner {
                display: none !important;
            }
            #auraLoginGateScreen {
                display: none;
                min-height: 100dvh;
                width: 100%;
                box-sizing: border-box;
                padding: 32px 18px;
                align-items: center;
                justify-content: center;
                flex-direction: column;
            }
            body.aura-auth-gate-active #auraLoginGateScreen {
                display: flex;
            }
            .ag-login-shell {
                width: 100%;
                max-width: 420px;
                background: rgba(12, 13, 18, 0.92);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 18px;
                padding: 28px 26px 24px;
                box-shadow: 0 28px 80px rgba(0, 0, 0, 0.65);
                backdrop-filter: blur(18px);
                -webkit-backdrop-filter: blur(18px);
                color: #f4f4f5;
                box-sizing: border-box;
            }
            .ag-brand-row {
                display: flex;
                align-items: center;
                justify-content: space-between;
                margin-bottom: 14px;
            }
            .ag-brand-mark {
                display: inline-flex;
                align-items: center;
                gap: 9px;
                font-weight: 700;
                font-size: 16px;
                letter-spacing: -0.02em;
                color: #fafafa;
            }
            .ag-trial-tag {
                font-family: var(--font-code, monospace);
                font-size: 10.5px;
                padding: 3px 8px;
                border-radius: 999px;
                border: 1px solid rgba(255, 255, 255, 0.15);
                color: #d4d4d8;
                background: rgba(255, 255, 255, 0.04);
            }
            .ag-headline {
                margin: 0 0 6px;
                font-size: 20px;
                font-weight: 700;
                letter-spacing: -0.025em;
                color: #ffffff;
            }
            .ag-subline {
                margin: 0 0 18px;
                font-size: 12.5px;
                line-height: 1.5;
                color: #a1a1aa;
            }
            .ag-google-btn {
                width: 100%;
                height: 42px;
                border-radius: 10px;
                border: 1px solid rgba(255, 255, 255, 0.25);
                background: #ffffff;
                color: #09090b;
                font-size: 13px;
                font-weight: 600;
                cursor: pointer;
                display: flex;
                align-items: center;
                justify-content: center;
                gap: 9px;
                transition: opacity 0.15s ease;
            }
            .ag-google-btn:hover { opacity: 0.92; }
            .ag-divider {
                display: flex;
                align-items: center;
                gap: 10px;
                margin: 14px 0;
                color: #71717a;
                font-size: 10.5px;
                text-transform: uppercase;
                letter-spacing: 0.09em;
            }
            .ag-divider::before, .ag-divider::after {
                content: '';
                flex: 1;
                height: 1px;
                background: rgba(255, 255, 255, 0.11);
            }
            .ag-seg-tabs {
                display: flex;
                gap: 4px;
                padding: 3px;
                border-radius: 9px;
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.08);
                margin-bottom: 11px;
            }
            .ag-seg-tab {
                flex: 1;
                height: 31px;
                border: none;
                border-radius: 7px;
                background: transparent;
                color: #a1a1aa;
                font-size: 12px;
                font-weight: 600;
                cursor: pointer;
            }
            .ag-seg-tab.active {
                background: rgba(255, 255, 255, 0.13);
                color: #fafafa;
            }
            .ag-input {
                width: 100%;
                height: 39px;
                padding: 0 12px;
                border-radius: 9px;
                border: 1px solid rgba(255, 255, 255, 0.13);
                background: rgba(255, 255, 255, 0.035);
                color: #f4f4f5;
                font-size: 13px;
                box-sizing: border-box;
                outline: none;
            }
            .ag-input:focus { border-color: rgba(255, 255, 255, 0.34); }
            .ag-submit-btn {
                width: 100%;
                height: 39px;
                border-radius: 9px;
                border: 1px solid rgba(255, 255, 255, 0.22);
                background: rgba(255, 255, 255, 0.11);
                color: #fafafa;
                font-size: 13px;
                font-weight: 600;
                cursor: pointer;
            }
            .ag-submit-btn:hover { background: rgba(255, 255, 255, 0.17); }
            .ag-guest-btn {
                width: 100%;
                height: 38px;
                margin-top: 10px;
                border-radius: 9px;
                border: 1px solid rgba(255, 255, 255, 0.1);
                background: transparent;
                color: #d4d4d8;
                font-size: 12.5px;
                font-weight: 500;
                cursor: pointer;
            }
            .ag-guest-btn:hover { background: rgba(255, 255, 255, 0.05); color: #ffffff; }
            .ag-vault-note {
                margin-top: 14px;
                padding-top: 12px;
                border-top: 1px solid rgba(255, 255, 255, 0.08);
                font-size: 11px;
                line-height: 1.45;
                color: #8e8e98;
            }

            /* 2. Clean Chat Composer Box ("wo dibba") Overflow Menu */
            .aura-more-tools-wrap {
                position: relative;
                display: inline-flex;
            }
            .aura-more-tools-popover {
                display: none;
                position: absolute;
                bottom: calc(100% + 8px);
                left: 0;
                min-width: 205px;
                padding: 6px;
                border-radius: 12px;
                background: #0e1017;
                border: 1px solid rgba(255, 255, 255, 0.13);
                box-shadow: 0 18px 44px rgba(0, 0, 0, 0.65);
                flex-direction: column;
                gap: 4px;
                z-index: 950;
            }
            .aura-more-tools-popover.open { display: flex; }
            .aura-more-tools-popover .composer-pill-btn {
                width: 100%;
                justify-content: flex-start !important;
                border-radius: 8px !important;
                padding: 7px 10px !important;
            }

            /* 3. Antigravity-Style Thinking & Verified Execution Trace */
            .aura-trace-box {
                margin: 0 0 10px;
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 11px;
                background: rgba(14, 16, 23, 0.72);
                overflow: hidden;
                font-size: 12px;
            }
            .aura-trace-summary {
                display: flex;
                align-items: center;
                justify-content: space-between;
                gap: 10px;
                padding: 8px 12px;
                cursor: pointer;
                user-select: none;
                color: #d4d4d8;
                font-weight: 600;
            }
            .aura-trace-summary:hover { background: rgba(255, 255, 255, 0.03); }
            .aura-trace-steps {
                display: none;
                padding: 6px 12px 10px;
                border-top: 1px solid rgba(255, 255, 255, 0.07);
                flex-direction: column;
                gap: 6px;
            }
            .aura-trace-box.open .aura-trace-steps { display: flex; }
            .aura-trace-row {
                display: flex;
                align-items: flex-start;
                gap: 8px;
                line-height: 1.4;
            }
            .aura-trace-state {
                font-family: var(--font-code, monospace);
                font-size: 10px;
                padding: 1px 6px;
                border-radius: 5px;
                border: 1px solid rgba(255, 255, 255, 0.14);
                color: #e4e4e7;
                background: rgba(255, 255, 255, 0.05);
                flex-shrink: 0;
                margin-top: 1px;
            }

            /* 4. Inline ProofGraph, Checkpoint Undo & Artifact Strip */
            .aura-proof-strip {
                display: flex;
                flex-wrap: wrap;
                gap: 7px;
                margin-top: 10px;
                padding-top: 9px;
                border-top: 1px solid rgba(255, 255, 255, 0.08);
            }
            .aura-sig-chip {
                display: inline-flex;
                align-items: center;
                gap: 6px;
                padding: 4px 10px;
                border-radius: 8px;
                border: 1px solid rgba(255, 255, 255, 0.13);
                background: rgba(255, 255, 255, 0.04);
                color: #e4e4e7;
                font-size: 11.5px;
                font-weight: 600;
                cursor: pointer;
            }
            .aura-sig-chip:hover { background: rgba(255, 255, 255, 0.09); }

            /* 5. Signature Systems Drawer (ProofGraph / Time Machine / Project Twin / Artifact Mesh) */
            #auraSignatureDrawer {
                position: fixed;
                top: 0;
                right: 0;
                width: min(520px, 96vw);
                height: 100dvh;
                background: #0b0d13;
                border-left: 1px solid rgba(255, 255, 255, 0.13);
                box-shadow: -18px 0 50px rgba(0, 0, 0, 0.72);
                z-index: 980;
                display: none;
                flex-direction: column;
                color: #f4f4f5;
            }
            #auraSignatureDrawer.open { display: flex; }
            .asig-head {
                display: flex;
                align-items: center;
                justify-content: space-between;
                padding: 14px 16px;
                border-bottom: 1px solid rgba(255, 255, 255, 0.09);
            }
            .asig-tabs {
                display: grid;
                grid-template-columns: repeat(4, 1fr);
                gap: 5px;
                padding: 9px 14px;
                border-bottom: 1px solid rgba(255, 255, 255, 0.08);
            }
            .asig-tab {
                padding: 7px 6px;
                border-radius: 8px;
                border: 1px solid rgba(255, 255, 255, 0.1);
                background: transparent;
                color: #a1a1aa;
                font-size: 11.5px;
                font-weight: 600;
                cursor: pointer;
                text-align: center;
            }
            .asig-tab.active {
                background: #f4f4f5;
                color: #09090b;
                border-color: #f4f4f5;
            }
            .asig-body {
                flex: 1;
                overflow-y: auto;
                padding: 14px 16px;
                display: flex;
                flex-direction: column;
                gap: 10px;
            }
            .asig-card {
                padding: 12px;
                border-radius: 11px;
                border: 1px solid rgba(255, 255, 255, 0.1);
                background: rgba(255, 255, 255, 0.03);
                font-size: 12px;
                line-height: 1.48;
            }
            .asig-btn-sm {
                padding: 4px 9px;
                border-radius: 6px;
                border: 1px solid rgba(255, 255, 255, 0.15);
                background: rgba(255, 255, 255, 0.05);
                color: #e4e4e7;
                font-size: 11px;
                font-weight: 600;
                cursor: pointer;
            }
            .asig-btn-sm:hover { background: rgba(255, 255, 255, 0.13); }
        `;
        document.head.appendChild(st);
    }

    function ensureLoginGateDOM() {
        const chatContainer = document.getElementById('chatContainer');
        if (!chatContainer || document.getElementById('auraLoginGateScreen')) return;

        const gate = document.createElement('section');
        gate.id = 'auraLoginGateScreen';
        gate.setAttribute('aria-label', 'AURA Workspace Sign In');
        gate.innerHTML = `
            <div class="ag-login-shell">
                <div class="ag-brand-row">
                    <span class="ag-brand-mark">
                        <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1"><polygon points="12 2 20 7 20 17 12 22 4 17 4 7 12 2"/><circle cx="12" cy="12" r="3"/></svg>
                        <span>AURA</span>
                    </span>
                    <span class="ag-trial-tag">3-DAY FREE TRIAL</span>
                </div>
                <h1 class="ag-headline">Sign in to AURA Workspace</h1>
                <p class="ag-subline">AI engineering &amp; research workspace where every important answer shows its proof, checkpoints, and reusable artifacts.</p>

                <button type="button" id="btnGateGoogleSignIn" class="ag-google-btn">
                    <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true"><path fill="#4285F4" d="M23.49 12.27c0-.79-.07-1.54-.2-2.27H12v4.51h6.47c-.29 1.48-1.14 2.73-2.4 3.58v3h3.86c2.26-2.09 3.56-5.17 3.56-8.82z"/><path fill="#34A853" d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.86-3c-1.08.72-2.45 1.16-4.07 1.16-3.13 0-5.78-2.11-6.73-4.96H1.29v3.09C3.26 21.3 7.31 24 12 24z"/><path fill="#FBBC05" d="M5.27 14.29c-.25-.72-.38-1.49-.38-2.29s.14-1.57.38-2.29V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.98-3.09z"/><path fill="#EA4335" d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.98 3.09c.95-2.85 3.6-4.96 6.73-4.96z"/></svg>
                    <span>Continue with Google</span>
                </button>

                <div class="ag-divider">or sign in with email or username</div>

                <div class="ag-seg-tabs" style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:4px;">
                    <button type="button" id="gateTabEmail" class="ag-seg-tab active">Email</button>
                    <button type="button" id="gateTabLogin" class="ag-seg-tab">Username</button>
                    <button type="button" id="gateTabRegister" class="ag-seg-tab">Create Account</button>
                </div>

                <div id="gateAuthErrorMsg" style="display:none; margin-bottom:10px; padding:8px 10px; border-radius:8px; background:rgba(239,68,68,0.14); border:1px solid rgba(248,113,113,0.35); color:#fca5a5; font-size:11.5px;"></div>

                <form id="gateAuthForm" style="display:flex; flex-direction:column; gap:9px; margin:0;">
                    <input type="email" id="gateAuthLoginEmail" class="ag-input" placeholder="Email address (you@example.com)" autocomplete="email" autocapitalize="none" spellcheck="false" required>
                    <input type="text" id="gateAuthUsername" class="ag-input" placeholder="Username (@handle)" autocomplete="username" autocapitalize="none" spellcheck="false" minlength="3" style="display:none;">
                    <input type="email" id="gateAuthEmail" class="ag-input" placeholder="Email address (for Welcome &amp; Email Login)" autocomplete="email" autocapitalize="none" spellcheck="false" style="display:none;">
                    <input type="password" id="gateAuthPassword" class="ag-input" placeholder="Password" autocomplete="current-password" required minlength="1">
                    <button type="submit" id="btnGateAuthSubmit" class="ag-submit-btn">Log In with Email</button>
                </form>

                <button type="button" id="btnGateGuestAccess" class="ag-guest-btn">Continue as Guest</button>

                <div class="ag-vault-note">
                    Unified Encrypted Account Vault — Whether you sign in with Google or Username &amp; Password, your chats, Project Twin memory, checkpoints, and artifacts remain permanently saved and isolated to your account.
                </div>
            </div>
        `;
        chatContainer.insertBefore(gate, chatContainer.firstChild);

        document.getElementById('btnGateGoogleSignIn').addEventListener('click', function () {
            if (typeof window.signInWithGoogle === 'function') window.signInWithGoogle('gate');
        });
        document.getElementById('gateTabEmail').addEventListener('click', function () { switchGateTab('email'); });
        document.getElementById('gateTabLogin').addEventListener('click', function () { switchGateTab('login'); });
        document.getElementById('gateTabRegister').addEventListener('click', function () { switchGateTab('register'); });
        document.getElementById('btnGateGuestAccess').addEventListener('click', async function () {
            const btn = this;
            btn.disabled = true;
            btn.textContent = 'Starting isolated guest workspace...';
            try {
                if (typeof window.continueAsGuest === 'function') {
                    await window.continueAsGuest();
                }
            } finally {
                btn.disabled = false;
                btn.textContent = 'Continue as Guest';
                syncLoginGateState();
            }
        });
        document.getElementById('gateAuthForm').addEventListener('submit', async function (e) {
            e.preventDefault();
            const loginEmEl = document.getElementById('gateAuthLoginEmail');
            const uEl = document.getElementById('gateAuthUsername');
            const emEl = document.getElementById('gateAuthEmail');
            const pEl = document.getElementById('gateAuthPassword');
            const errEl = document.getElementById('gateAuthErrorMsg');
            const subBtn = document.getElementById('btnGateAuthSubmit');
            const modalU = document.getElementById('authUsername');
            const modalP = document.getElementById('authPassword');
            const modalErr = document.getElementById('authErrorMsg');
            if (!uEl || !pEl || !modalU || !modalP) return;
            errEl.style.display = 'none';
            const backendMode = _gateMode === 'register' ? 'register' : 'login';
            if (typeof window.switchAuthTab === 'function') window.switchAuthTab(backendMode);
            modalU.value = (_gateMode === 'email' && loginEmEl) ? loginEmEl.value.trim() : uEl.value.trim();
            modalP.value = pEl.value;
            window._auraPendingRegisterEmail = (emEl && _gateMode === 'register') ? emEl.value.trim() : '';
            subBtn.disabled = true;
            subBtn.textContent = _gateMode === 'register' ? 'Creating Account...' : 'Signing In...';
            try {
                if (typeof window.handleAuthSubmit === 'function') {
                    await window.handleAuthSubmit({ preventDefault: function () {} });
                }
                if (modalErr && modalErr.style.display === 'block' && modalErr.innerText) {
                    errEl.textContent = modalErr.innerText;
                    errEl.style.display = 'block';
                } else {
                    uEl.value = '';
                    pEl.value = '';
                }
            } finally {
                subBtn.disabled = false;
                subBtn.textContent = _gateMode === 'register' ? 'Create Account' : 'Log In';
                syncLoginGateState();
            }
        });
    }

    function switchGateTab(mode) {
        _gateMode = (mode === 'register' || mode === 'email') ? mode : 'login';
        const tEm = document.getElementById('gateTabEmail');
        const tIn = document.getElementById('gateTabLogin');
        const tUp = document.getElementById('gateTabRegister');
        const loginEmEl = document.getElementById('gateAuthLoginEmail');
        const uEl = document.getElementById('gateAuthUsername');
        const emEl = document.getElementById('gateAuthEmail');
        const pwd = document.getElementById('gateAuthPassword');
        const sub = document.getElementById('btnGateAuthSubmit');
        const err = document.getElementById('gateAuthErrorMsg');
        if (err) err.style.display = 'none';
        if (tEm) tEm.classList.toggle('active', _gateMode === 'email');
        if (tIn) tIn.classList.toggle('active', _gateMode === 'login');
        if (tUp) tUp.classList.toggle('active', _gateMode === 'register');
        if (loginEmEl) {
            loginEmEl.style.display = _gateMode === 'email' ? 'block' : 'none';
            loginEmEl.required = (_gateMode === 'email');
        }
        if (uEl) {
            uEl.style.display = _gateMode === 'email' ? 'none' : 'block';
            uEl.required = (_gateMode !== 'email');
            uEl.placeholder = _gateMode === 'register' ? 'Choose Username (@handle)' : 'Username (@handle)';
        }
        if (emEl) {
            emEl.style.display = _gateMode === 'register' ? 'block' : 'none';
            emEl.required = (_gateMode === 'register');
        }
        if (pwd) {
            pwd.minLength = _gateMode === 'register' ? 8 : 1;
            pwd.placeholder = _gateMode === 'register' ? 'Password (min 8 chars, letters + numbers)' : 'Password';
            pwd.autocomplete = _gateMode === 'register' ? 'new-password' : 'current-password';
        }
        if (sub) {
            sub.textContent = _gateMode === 'register' ? 'Create Account' : (_gateMode === 'email' ? 'Log In with Email' : 'Log In with Username');
        }
    }

    function syncLoginGateState() {
        ensureLoginGateDOM();
        const hasSession = Boolean(typeof currentUser !== 'undefined' && currentUser && currentUser.username);
        document.body.classList.toggle('aura-auth-gate-active', !hasSession);
        const heroCard = document.getElementById('heroAuthCard');
        if (heroCard) {
            const signedReal = Boolean(hasSession && !currentUser.isGuest);
            heroCard.style.display = signedReal ? 'none' : 'none';
        }
    }

    function organizeCleanComposerBox() {
        const leftTools = document.querySelector('.input-controls-row .input-left-tools');
        if (!leftTools || document.getElementById('btnComposerSignatureHub')) return;

        // Upgrade Web label to Deep Research
        const webBtn = document.getElementById('btnComposerWebSearch');
        if (webBtn) {
            const sp = webBtn.querySelector('span');
            if (sp) sp.textContent = 'Deep Research';
            webBtn.title = 'Deep Research — Live web citations + Atomic ProofGraph claim verification';
        }

        const coderBtn = document.getElementById('btnComposerCoderMode');
        if (coderBtn) {
            coderBtn.title = 'Coder Mode — 9-State Deep Coding Loop, Verification Ladder & Time Machine Checkpoints';
        }

        // Add Proof & Twin button
        const sigBtn = document.createElement('button');
        sigBtn.type = 'button';
        sigBtn.className = 'composer-pill-btn';
        sigBtn.id = 'btnComposerSignatureHub';
        sigBtn.title = 'Open ProofGraph, Time Machine Undo, Project Twin Memory & Artifact Mesh';
        sigBtn.innerHTML = '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5"/><path d="M2 12l10 5 10-5"/></svg><span style="font-size:11.5px;">Proof &amp; Twin</span>';
        sigBtn.addEventListener('click', function () { openSignatureDrawer('proof'); });

        // Tuck secondary composer pills into "+ More" overflow menu so chat box stays ultra-clean
        const moreWrap = document.createElement('div');
        moreWrap.className = 'aura-more-tools-wrap';
        const moreBtn = document.createElement('button');
        moreBtn.type = 'button';
        moreBtn.className = 'composer-pill-btn';
        moreBtn.id = 'btnComposerMoreTools';
        moreBtn.title = 'More Workspace Modes & Integrations';
        moreBtn.innerHTML = '<span style="font-size:11.5px;">+ More</span>';

        const morePop = document.createElement('div');
        morePop.className = 'aura-more-tools-popover';
        morePop.id = 'composerMoreToolsPopover';

        ['btnComposerCouncil', 'btnComposerPlugins', 'btnComposerDesktopOS', 'btnComposerArena', 'btnComposerSwarm', 'btnComposerRelentless'].forEach(function (id) {
            const el = document.getElementById(id);
            if (el) morePop.appendChild(el);
        });

        moreBtn.addEventListener('click', function (ev) {
            ev.stopPropagation();
            morePop.classList.toggle('open');
        });
        document.addEventListener('click', function () {
            morePop.classList.remove('open');
        });

        moreWrap.appendChild(moreBtn);
        moreWrap.appendChild(morePop);
        leftTools.appendChild(sigBtn);
        leftTools.appendChild(moreWrap);
    }

    // ---- Live Antigravity-Style Thinking & Verified Execution Trace ----
    function ensureTurnTraceBox(turnData) {
        if (!turnData || !turnData.turn) return null;
        if (turnData._sigTraceBox) return turnData._sigTraceBox;

        const box = document.createElement('div');
        box.className = 'aura-trace-box open';
        box.innerHTML = `
            <div class="aura-trace-summary">
                <span class="aura-trace-title">Thinking &amp; Execution Trace</span>
                <span class="aura-trace-meta" style="font-family:var(--font-code,monospace);font-size:11px;color:#a1a1aa;">Running...</span>
            </div>
            <div class="aura-trace-steps"></div>
        `;
        box.querySelector('.aura-trace-summary').addEventListener('click', function () {
            box.classList.toggle('open');
        });
        const anchor = turnData.bubble || turnData.thinking;
        if (anchor && anchor.parentNode === turnData.turn) {
            turnData.turn.insertBefore(box, anchor);
        } else {
            turnData.turn.appendChild(box);
        }
        turnData._sigTraceBox = box;
        turnData._sigStepCount = 0;
        turnData._sigStartTs = Date.now();
        return box;
    }

    function appendTraceStep(turnData, stepEvt) {
        const box = ensureTurnTraceBox(turnData);
        if (!box || !stepEvt) return;
        turnData._sigStepCount = (turnData._sigStepCount || 0) + 1;
        const stepsHost = box.querySelector('.aura-trace-steps');
        const row = document.createElement('div');
        row.className = 'aura-trace-row';
        const stateTag = esc(stepEvt.state || 'STEP');
        const title = esc(stepEvt.title || '');
        const detail = stepEvt.detail ? `<div style="color:#8e8e98;font-size:11px;">${esc(stepEvt.detail)}</div>` : '';
        row.innerHTML = `<span class="aura-trace-state">${stateTag}</span><div style="flex:1;min-width:0;"><div style="color:#e4e4e7;font-weight:500;">${title}</div>${detail}</div>`;
        stepsHost.appendChild(row);
        const elapsed = ((Date.now() - (turnData._sigStartTs || Date.now())) / 1000).toFixed(1);
        const meta = box.querySelector('.aura-trace-meta');
        if (meta) {
            meta.textContent = `${turnData._sigStepCount} step${turnData._sigStepCount === 1 ? '' : 's'} · ${elapsed}s ▾`;
        }
        if (stepEvt.state === 'DONE') {
            box.classList.remove('open');
            const titleEl = box.querySelector('.aura-trace-title');
            if (titleEl) titleEl.textContent = 'Thought & Verified Actions';
        }
    }

    function attachTurnSignatureStrip(turnData, doneEvt) {
        if (!turnData || !turnData.turn || !doneEvt) return;
        const pg = doneEvt.proof_graph;
        const cps = Array.isArray(doneEvt.checkpoints) ? doneEvt.checkpoints : [];
        const art = doneEvt.artifact;
        const twinCap = Array.isArray(doneEvt.project_twin_captured) ? doneEvt.project_twin_captured : [];
        if (pg) _latestProofGraph = pg;

        if (!pg && !cps.length && !art && !twinCap.length) return;
        const strip = document.createElement('div');
        strip.className = 'aura-proof-strip';

        const showInlineProof = Boolean(
            pg && pg.total_claims > 0 && (
                Number(pg.evidence_backed_claims || 0) > 0 ||
                Number(pg.evidence_coverage_pct || 0) > 0 ||
                Boolean(window._auraCoderModeEnabled)
            )
        );
        if (showInlineProof) {
            const c = document.createElement('button');
            c.type = 'button';
            c.className = 'aura-sig-chip';
            c.textContent = `ProofGraph · ${pg.evidence_coverage_pct}% Backed (${pg.evidence_backed_claims}/${pg.total_claims})`;
            c.addEventListener('click', function () {
                _latestProofGraph = pg;
                openSignatureDrawer('proof');
            });
            strip.appendChild(c);
        }

        cps.forEach(function (cp) {
            if (!cp || !cp.checkpoint_id) return;
            const u = document.createElement('button');
            u.type = 'button';
            u.className = 'aura-sig-chip';
            u.textContent = `Undo ${cp.target_path || cp.checkpoint_id}`;
            u.addEventListener('click', function () { rollbackCheckpoint(cp.checkpoint_id, u); });
            strip.appendChild(u);
        });

        if (art && art.artifact_id) {
            const a = document.createElement('button');
            a.type = 'button';
            a.className = 'aura-sig-chip';
            a.textContent = `Artifact v${art.version}: ${String(art.title || 'Deliverable').slice(0, 28)} · Export .md`;
            a.addEventListener('click', function () {
                window.open(`/api/signature/artifacts/export?id=${encodeURIComponent(art.artifact_id)}`, '_blank');
            });
            strip.appendChild(a);
        }

        if (twinCap.length) {
            const t = document.createElement('button');
            t.type = 'button';
            t.className = 'aura-sig-chip';
            t.textContent = `Project Twin Updated (+${twinCap.length})`;
            t.addEventListener('click', function () { openSignatureDrawer('twin'); });
            strip.appendChild(t);
        }

        if (!strip.children.length) return;
        if (turnData.bubble && turnData.bubble.parentNode === turnData.turn) {
            turnData.bubble.insertAdjacentElement('afterend', strip);
        } else {
            turnData.turn.appendChild(strip);
        }
    }

    async function rollbackCheckpoint(checkpointId, btnEl) {
        if (!checkpointId) return;
        if (btnEl) { btnEl.disabled = true; btnEl.textContent = 'Restoring...'; }
        try {
            const res = await fetch('/api/signature/time_machine/rollback', {
                method: 'POST',
                credentials: 'same-origin',
                headers: getAuthHeaders(),
                body: JSON.stringify({ checkpoint_id: checkpointId }),
            });
            const data = await res.json();
            if (res.ok && data.success) {
                if (btnEl) btnEl.textContent = `Restored ${data.target_path}`;
                if (typeof showBridgeToast === 'function') {
                    showBridgeToast(`Time Machine restored ${data.target_path} (SHA-256 verified).`, '#e4e4e7');
                }
                if (document.getElementById('auraSignatureDrawer') && document.getElementById('auraSignatureDrawer').classList.contains('open')) {
                    renderSignatureDrawerTab(_activeSigTab);
                }
            } else {
                if (btnEl) { btnEl.disabled = false; btnEl.textContent = 'Undo Failed'; }
            }
        } catch (_) {
            if (btnEl) { btnEl.disabled = false; btnEl.textContent = 'Undo Error'; }
        }
    }

    // ---- Signature Systems Drawer (ProofGraph / Time Machine / Project Twin / Artifact Mesh) ----
    function ensureSignatureDrawerDOM() {
        if (document.getElementById('auraSignatureDrawer')) return;
        const d = document.createElement('aside');
        d.id = 'auraSignatureDrawer';
        d.setAttribute('aria-label', 'AURA Proof, Time Machine, Project Twin, and Artifacts');
        d.innerHTML = `
            <div class="asig-head">
                <div>
                    <div style="font-size:13.5px;font-weight:700;letter-spacing:-0.01em;">AURA Signature Engine</div>
                    <div style="font-size:11px;color:#8e8e98;">ProofGraph · Time Machine · Project Twin · Artifact Mesh</div>
                </div>
                <button type="button" id="btnCloseSignatureDrawer" class="asig-btn-sm">Close</button>
            </div>
            <div class="asig-tabs">
                <button type="button" class="asig-tab active" data-sig-tab="proof">ProofGraph</button>
                <button type="button" class="asig-tab" data-sig-tab="time">Time Machine</button>
                <button type="button" class="asig-tab" data-sig-tab="twin">Project Twin</button>
                <button type="button" class="asig-tab" data-sig-tab="artifacts">Artifacts</button>
            </div>
            <div class="asig-body" id="auraSignatureDrawerBody"></div>
        `;
        document.body.appendChild(d);
        document.getElementById('btnCloseSignatureDrawer').addEventListener('click', function () {
            d.classList.remove('open');
        });
        d.querySelectorAll('.asig-tab').forEach(function (t) {
            t.addEventListener('click', function () {
                const tab = t.getAttribute('data-sig-tab');
                openSignatureDrawer(tab);
            });
        });
    }

    async function openSignatureDrawer(tab) {
        ensureSignatureDrawerDOM();
        _activeSigTab = tab || 'proof';
        const d = document.getElementById('auraSignatureDrawer');
        d.classList.add('open');
        d.querySelectorAll('.asig-tab').forEach(function (b) {
            b.classList.toggle('active', b.getAttribute('data-sig-tab') === _activeSigTab);
        });
        await renderSignatureDrawerTab(_activeSigTab);
    }

    async function renderSignatureDrawerTab(tab) {
        const body = document.getElementById('auraSignatureDrawerBody');
        if (!body) return;
        body.innerHTML = '<div style="color:#8e8e98;font-size:12px;">Loading verified records...</div>';

        if (tab === 'proof') {
            if (!_latestProofGraph || !_latestProofGraph.claims || !_latestProofGraph.claims.length) {
                body.innerHTML = '<div class="asig-card">Ask any research, coding, financial, or architecture question (or enable <strong>Coder</strong> / <strong>Deep Research</strong>) to generate an atomic claim-to-evidence ProofGraph here.</div>';
                return;
            }
            const pg = _latestProofGraph;
            let html = `<div class="asig-card"><div style="display:flex;justify-content:space-between;font-weight:700;margin-bottom:4px;"><span>Status: ${esc(pg.status)}</span><span>Coverage: ${pg.evidence_coverage_pct}%</span></div><div style="color:#a1a1aa;font-size:11px;">Evidence-backed: ${pg.evidence_backed_claims}/${pg.total_claims} · Computed: ${pg.computed_claims} · Caveats: ${pg.caveat_claims}</div></div>`;
            pg.claims.forEach(function (cl) {
                const evHtml = (cl.evidence && cl.evidence.length)
                    ? `<div style="margin-top:6px;display:flex;flex-wrap:wrap;gap:5px;">${cl.evidence.map(e => `<span style="font-family:var(--font-code,monospace);font-size:10.5px;padding:2px 6px;border-radius:5px;background:rgba(255,255,255,0.07);">${esc(e)}</span>`).join('')}</div>`
                    : '<div style="margin-top:4px;font-size:10.5px;color:#71717a;">Unbacked reasoning inference</div>';
                html += `<div class="asig-card"><div style="display:flex;justify-content:space-between;gap:8px;margin-bottom:4px;"><strong style="font-family:var(--font-code,monospace);font-size:10.5px;color:#a1a1aa;">${esc(cl.claim_id)}</strong><span style="font-size:10.5px;color:#d4d4d8;">${esc(cl.status)}</span></div><div>${esc(cl.statement)}</div>${evHtml}</div>`;
            });
            body.innerHTML = html;
            return;
        }

        try {
            const res = await fetch('/api/signature/overview', { credentials: 'same-origin', headers: getAuthHeaders() });
            const data = await res.json();
            if (!res.ok || !data.success) {
                body.innerHTML = '<div class="asig-card">Sign in to inspect your account Time Machine, Project Twin, and Artifacts.</div>';
                return;
            }

            if (tab === 'time') {
                const list = data.time_machine || [];
                if (!list.length) {
                    body.innerHTML = '<div class="asig-card">No workspace file mutations recorded yet. Every file write or Coder edit creates a SHA-256 pre-write checkpoint here with 1-click rollback.</div>';
                    return;
                }
                body.innerHTML = list.map(function (cp) {
                    const diffBlock = cp.diff_preview ? `<pre style="margin:8px 0 0;padding:8px;border-radius:7px;background:#06070b;border:1px solid rgba(255,255,255,0.08);overflow-x:auto;font-size:10.5px;color:#d4d4d8;">${esc(cp.diff_preview)}</pre>` : '';
                    const btn = cp.status === 'rolled_back'
                        ? '<span style="font-size:11px;color:#8e8e98;">Rolled Back</span>'
                        : `<button type="button" class="asig-btn-sm" data-rb-id="${esc(cp.checkpoint_id)}">Undo / Restore</button>`;
                    return `<div class="asig-card"><div style="display:flex;justify-content:space-between;align-items:center;gap:8px;"><strong>${esc(cp.target_path)}</strong>${btn}</div><div style="color:#a1a1aa;font-size:11px;margin-top:3px;">${esc(cp.checkpoint_id)} · ${esc(cp.action_kind)} · SHA ${esc(cp.before_sha256)} -&gt; ${esc(cp.after_sha256 || 'pending')}</div>${diffBlock}</div>`;
                }).join('');
                body.querySelectorAll('[data-rb-id]').forEach(function (b) {
                    b.addEventListener('click', function () { rollbackCheckpoint(b.getAttribute('data-rb-id'), b); });
                });
            } else if (tab === 'twin') {
                const items = data.project_twin || [];
                let formHtml = `
                    <form id="asigTwinForm" class="asig-card" style="display:flex;flex-direction:column;gap:7px;">
                        <div style="font-weight:700;font-size:12px;">Add User-Owned Project Twin Card</div>
                        <div style="display:flex;gap:6px;">
                            <select id="asigTwinType" class="ag-input" style="height:33px;width:140px;font-size:11.5px;">
                                <option value="DECISION">DECISION</option>
                                <option value="CONSTRAINT">CONSTRAINT</option>
                                <option value="ARCHITECTURE">ARCHITECTURE</option>
                                <option value="PREFERENCE">PREFERENCE</option>
                            </select>
                            <input id="asigTwinTitle" class="ag-input" style="height:33px;font-size:12px;" placeholder="Short title (e.g. Database Choice)" required>
                        </div>
                        <input id="asigTwinStmt" class="ag-input" style="height:34px;font-size:12px;" placeholder="Rule or decision (e.g. Use SQLite + LibSQL until beta)" required>
                        <button type="submit" class="ag-submit-btn" style="height:33px;font-size:12px;">Save to Project Twin</button>
                    </form>
                `;
                const cardsHtml = items.length ? items.map(function (it) {
                    return `
                        <div class="asig-card" style="${it.status === 'outdated' ? 'opacity:0.58;' : ''}">
                            <div style="display:flex;justify-content:space-between;gap:8px;margin-bottom:4px;">
                                <span style="font-family:var(--font-code,monospace);font-size:10.5px;padding:1px 6px;border-radius:4px;background:rgba(255,255,255,0.08);">${esc(it.item_type)} · ${esc(it.scope)}</span>
                                <span style="font-size:10.5px;color:#8e8e98;">${esc(it.last_confirmed)} · ${esc(it.status)}</span>
                            </div>
                            <div style="font-weight:700;margin-bottom:3px;">${esc(it.title)}</div>
                            <div style="color:#d4d4d8;">${esc(it.statement)}</div>
                            ${it.conflict_note ? `<div style="margin-top:4px;font-size:11px;color:#a1a1aa;">Note: ${esc(it.conflict_note)}</div>` : ''}
                            <div style="margin-top:5px;font-size:10.5px;color:#8e8e98;">Source: ${esc(it.source_provenance)} · Confidence: ${esc(it.confidence)}</div>
                            <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:8px;">
                                <button type="button" class="asig-btn-sm" data-twin-act="edit" data-twin-id="${esc(it.id)}" data-twin-stmt="${esc(it.statement)}">Edit</button>
                                <button type="button" class="asig-btn-sm" data-twin-act="mark_outdated" data-twin-id="${esc(it.id)}">${it.status === 'outdated' ? 'Restore Active' : 'Mark Outdated'}</button>
                                <button type="button" class="asig-btn-sm" data-twin-act="change_scope" data-twin-id="${esc(it.id)}">Change Scope</button>
                                <button type="button" class="asig-btn-sm" data-twin-act="forget" data-twin-id="${esc(it.id)}">Forget</button>
                            </div>
                        </div>
                    `;
                }).join('') : '<div class="asig-card">No Project Twin decisions stored yet. State "Decision: ..." in chat or add one above.</div>';
                body.innerHTML = formHtml + cardsHtml;

                const f = document.getElementById('asigTwinForm');
                if (f) {
                    f.addEventListener('submit', async function (ev) {
                        ev.preventDefault();
                        await fetch('/api/signature/project_twin/upsert', {
                            method: 'POST',
                            credentials: 'same-origin',
                            headers: getAuthHeaders(),
                            body: JSON.stringify({
                                item_type: document.getElementById('asigTwinType').value,
                                title: document.getElementById('asigTwinTitle').value,
                                statement: document.getElementById('asigTwinStmt').value,
                            }),
                        });
                        renderSignatureDrawerTab('twin');
                    });
                }
                body.querySelectorAll('[data-twin-act]').forEach(function (btn) {
                    btn.addEventListener('click', async function () {
                        const act = btn.getAttribute('data-twin-act');
                        const id = btn.getAttribute('data-twin-id');
                        const payload = { id: id, action: act };
                        if (act === 'edit') {
                            const updated = prompt('Edit Project Twin statement:', btn.getAttribute('data-twin-stmt') || '');
                            if (!updated) return;
                            payload.statement = updated;
                        }
                        await fetch('/api/signature/project_twin/action', {
                            method: 'POST',
                            credentials: 'same-origin',
                            headers: getAuthHeaders(),
                            body: JSON.stringify(payload),
                        });
                        renderSignatureDrawerTab('twin');
                    });
                });
            } else if (tab === 'artifacts') {
                const arts = data.artifacts || [];
                if (!arts.length) {
                    body.innerHTML = '<div class="asig-card">No saved artifacts yet. Substantial code patches, specs, decision matrices, and research briefs generated in chat automatically persist here for reuse and export.</div>';
                    return;
                }
                body.innerHTML = arts.map(function (a) {
                    return `
                        <div class="asig-card">
                            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                                <strong>${esc(a.title)} <span style="color:#8e8e98;font-weight:500;">v${a.version}</span></strong>
                                <a class="asig-btn-sm" style="text-decoration:none;" href="/api/signature/artifacts/export?id=${encodeURIComponent(a.artifact_id)}" target="_blank">Export .md</a>
                            </div>
                            <div style="margin-top:4px;font-size:11px;color:#a1a1aa;">${esc(a.artifact_type)} · ${esc(a.validation_status)} · ${a.size_chars || 0} chars</div>
                        </div>
                    `;
                }).join('');
            }
        } catch (err) {
            body.innerHTML = `<div class="asig-card">Could not load records: ${esc(err && err.message)}</div>`;
        }
    }

    function init() {
        injectStyles();
        ensureLoginGateDOM();
        organizeCleanComposerBox();
        syncLoginGateState();
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }

    window.AuraSignature = {
        syncLoginGateState: syncLoginGateState,
        appendTraceStep: appendTraceStep,
        attachTurnSignatureStrip: attachTurnSignatureStrip,
        openSignatureDrawer: openSignatureDrawer,
        rollbackCheckpoint: rollbackCheckpoint,
    };
})();
