/**
 * AURA v40 — Launch Edition UI Suite (Liberty)
 * --------------------------------------------
 * Pure Monochrome Luxury Architecture (Zero decorative emojis, zero colored clutter):
 *  1. First-Time Interactive Onboarding Wizard (Name, Email, Age, DOB, Theme,
 *     NASA/Living Wallpaper, 5-Day Free Trial + Personal Free API Key, Visual Guide).
 *  2. Universal Real Plugins Marketplace & Custom API/Webhook Builder (live test + run).
 *  3. Direct Built-In "Chat with Admin" Inbox (replaces all phone numbers & WhatsApp).
 *  4. 5-Day Trial Countdown & Personal Key Activation Gate.
 */
(function (global) {
    'use strict';

    const STYLE_ID = 'auraV40Styles';
    const ONBOARD_ID = 'auraV40OnboardingModal';
    const PLUGINS_ID = 'auraV40PluginsModal';
    const ADMIN_CHAT_ID = 'auraV40AdminChatModal';
    const BYOK_GATE_ID = 'auraV40ByokGateModal';

    let _v40Profile = null;
    let _v40Trial = null;
    let _v40PluginsData = null;
    let _v40ActivePluginCategory = 'All';
    let _v40EditingPluginId = null;
    let _v40AdminChatTimer = null;
    let _v40ObStep = 1;
    let _v40ObSelectedTheme = 'obsidian';
    let _v40ObSelectedWall = 'space_rot_01';
    let _v40ObPreLoginMode = false;
    const PRELOGIN_DRAFT_KEY = 'aura_v42_prelogin_draft';
    const PRELOGIN_DONE_KEY = 'aura_v42_prelogin_done';
    const PRELOGIN_TEMP_KEY_SS = 'aura_v42_temp_api_key_ss';

    function loadPreLoginDraft() {
        try {
            const raw = JSON.parse(localStorage.getItem(PRELOGIN_DRAFT_KEY) || '{}');
            return (raw && typeof raw === 'object') ? raw : {};
        } catch (_) { return {}; }
    }

    function savePreLoginDraft(patch) {
        const cur = Object.assign(loadPreLoginDraft(), patch || {});
        try { localStorage.setItem(PRELOGIN_DRAFT_KEY, JSON.stringify(cur)); } catch (_) {}
        return cur;
    }

    const THEMES_LIST = [
        { id: 'obsidian', name: 'Obsidian Black', desc: 'Pure dark monochrome flagship', swatch: '#09090b', fg: '#f4f4f5' },
        { id: 'white', name: 'Alabaster White', desc: 'Crisp monochrome daylight studio', swatch: '#f7f7f8', fg: '#09090b' },
        { id: 'blue', name: 'Midnight Blue', desc: 'Deep twilight navy workspace', swatch: '#08111f', fg: '#e2e8f0' },
        { id: 'graphite', name: 'Graphite Slate', desc: 'Soft carbon minimalist tone', swatch: '#141518', fg: '#f4f4f5' },
        { id: 'emerald', name: 'Deep Forest', desc: 'Quiet botanical dark matte', swatch: '#07110d', fg: '#ecfdf5' },
        { id: 'champagne', name: 'Warm Charcoal', desc: 'Editorial monochrome charcoal', swatch: '#100f0d', fg: '#f5f2eb' },
    ];

    const STARTER_WALLPAPERS = [
        { id: 'space_rot_01', name: 'NASA Rotating Earth', sub: '1080p Living Space (Recommended)' },
        { id: 'space_flm_02', name: 'Gargantua Black Hole', sub: 'Rotating Orbital Cosmos' },
        { id: 'obsidian', name: 'Pure Matte Surface', sub: 'Minimalist Distraction-Free' },
        { id: 'hacker_01', name: 'Binary Matrix Studio', sub: 'Animated Live Code Rain' },
        { id: 'env_01', name: 'Giant Cliff Waterfall', sub: 'Live 60fps Nature Cascade' },
        { id: 'interior_01', name: 'Ambient Cockpit', sub: 'Calm Minimal Interior' },
        { id: 'modcar_01', name: 'BMW M4 Night Drift', sub: 'Optional Automotive World' },
    ];

    function esc(s) {
        return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
            return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
        });
    }

    function fmtTime(ts) {
        if (!ts) return '';
        try { return new Date(Number(ts) * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }); } catch (_) { return ''; }
    }

    async function apiCall(path, method, body) {
        const opts = { method: method || 'GET', headers: { 'Content-Type': 'application/json' } };
        if (body !== undefined) opts.body = JSON.stringify(body);
        const fn = typeof global.apiFetch === 'function' ? global.apiFetch : fetch;
        const res = await fn(path, opts);
        let data = {};
        try { data = await res.json(); } catch (_) {}
        return { ok: res.ok, status: res.status, data: data };
    }

    function injectStyles() {
        if (document.getElementById(STYLE_ID)) return;
        const st = document.createElement('style');
        st.id = STYLE_ID;
        st.textContent = `
/* AURA v40 Pure Monochrome Luxury Modals & Full-App Themes */
html[data-aura-theme="white"] {
    --bg-primary: #f6f6f7 !important;
    --bg-sidebar: #ededef !important;
    --bg-elevated: #ffffff !important;
    --bg-input: #ffffff !important;
    --text-primary: #111113 !important;
    --text-secondary: #3f3f46 !important;
    --text-muted: #52525b !important;
    --border-subtle: rgba(0, 0, 0, 0.11) !important;
    --border-focus: rgba(0, 0, 0, 0.34) !important;
    --accent-gold: #111113 !important;
    color-scheme: light;
}
html[data-aura-theme="white"] body,
html[data-aura-theme="white"] .main-chat-area,
html[data-aura-theme="white"] .chat-container {
    background: #f6f6f7 !important;
    color: #111113 !important;
}
html[data-aura-theme="white"] .sidebar {
    background: #ededef !important;
    border-right: 1px solid rgba(0, 0, 0, 0.09) !important;
    color: #111113 !important;
}
html[data-aura-theme="white"] .hero-title,
html[data-aura-theme="white"] .msg-bubble-agent,
html[data-aura-theme="white"] .sidebar-logo-text,
html[data-aura-theme="white"] .thread-title {
    color: #111113 !important;
}
html[data-aura-theme="white"] .hero-subtitle,
html[data-aura-theme="white"] .dock-disclaimer {
    color: #52525b !important;
}
html[data-aura-theme="white"] .input-box-shell,
html[data-aura-theme="white"] .msg-bubble-user,
html[data-aura-theme="white"] .sb-tool-chip,
html[data-aura-theme="white"] .composer-pill-btn,
html[data-aura-theme="white"] .aura-followup-chip,
html[data-aura-theme="white"] .v40-card,
html[data-aura-theme="white"] .v40-modal {
    background: #ffffff !important;
    color: #111113 !important;
    border-color: rgba(0, 0, 0, 0.13) !important;
}
html[data-aura-theme="white"] .input-textarea,
html[data-aura-theme="white"] .v40-input,
html[data-aura-theme="white"] .v40-select {
    color: #111113 !important;
    background: #f9f9fa !important;
    border-color: rgba(0, 0, 0, 0.16) !important;
}
html[data-aura-theme="white"] .v40-btn-pri {
    background: #111113 !important;
    color: #ffffff !important;
    border-color: #111113 !important;
}
html[data-aura-theme="white"] .v40-btn-ghost {
    background: #f4f4f5 !important;
    color: #18181b !important;
    border-color: rgba(0, 0, 0, 0.14) !important;
}
html[data-aura-theme="white"] #auraWallpaperLayer,
html[data-aura-theme="white"] #auraWallpaperCanvas {
    opacity: 0.16 !important;
}

.v40-backdrop {
    display: none;
    position: fixed;
    inset: 0;
    background: rgba(5, 5, 7, 0.82);
    backdrop-filter: blur(12px);
    z-index: 1300;
    align-items: center;
    justify-content: center;
    padding: 16px;
}
.v40-backdrop.open { display: flex; }
.v40-modal {
    width: min(780px, 96vw);
    max-height: 90vh;
    background: #0b0b0d;
    color: #f4f4f5;
    border: 1px solid rgba(255, 255, 255, 0.13);
    border-radius: 16px;
    box-shadow: 0 32px 100px rgba(0, 0, 0, 0.85);
    display: flex;
    flex-direction: column;
    overflow: hidden;
    font-family: var(--font-ui, Inter, system-ui, sans-serif);
}
.v40-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 16px 20px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.09);
}
.v40-title { font-size: 15px; font-weight: 700; letter-spacing: -0.015em; }
.v40-sub { font-size: 12px; opacity: 0.68; margin-top: 2px; }
.v40-body {
    padding: 18px 20px 22px;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 14px;
}
.v40-foot {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 13px 20px;
    border-top: 1px solid rgba(255, 255, 255, 0.09);
}
.v40-steps-bar {
    display: flex;
    gap: 6px;
    padding: 0 20px 12px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.07);
}
.v40-step-pill {
    flex: 1;
    height: 3px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.12);
    transition: background 0.2s;
}
.v40-step-pill.done { background: rgba(255, 255, 255, 0.85); }
.v40-grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 10px; }
.v40-grid-3 { display: grid; grid-template-columns: repeat(auto-fit, minmax(195px, 1fr)); gap: 10px; }
.v40-card {
    background: rgba(255, 255, 255, 0.025);
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 12px;
    padding: 13px 14px;
    display: flex;
    flex-direction: column;
    gap: 8px;
}
.v40-card.selectable { cursor: pointer; transition: border-color 0.15s, background 0.15s; text-align: left; }
.v40-card.selectable:hover { border-color: rgba(255, 255, 255, 0.3); background: rgba(255, 255, 255, 0.05); }
.v40-card.selected { border-color: #ffffff; background: rgba(255, 255, 255, 0.08); }
.v40-lbl { display: block; font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.06em; opacity: 0.68; margin-bottom: 5px; }
.v40-input, .v40-select {
    width: 100%;
    height: 36px;
    padding: 0 11px;
    border-radius: 9px;
    border: 1px solid rgba(255, 255, 255, 0.14);
    background: rgba(255, 255, 255, 0.04);
    color: #f4f4f5;
    font-size: 13px;
    box-sizing: border-box;
}
.v40-btn-pri, .v40-btn-ghost {
    height: 35px;
    padding: 0 14px;
    border-radius: 9px;
    font-size: 12.5px;
    font-weight: 600;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    text-decoration: none;
    transition: opacity 0.15s, background 0.15s;
}
.v40-btn-pri {
    background: #f4f4f5;
    color: #09090b;
    border: 1px solid #f4f4f5;
}
.v40-btn-pri:hover { opacity: 0.9; }
.v40-btn-ghost {
    background: rgba(255, 255, 255, 0.05);
    color: #e4e4e7;
    border: 1px solid rgba(255, 255, 255, 0.14);
}
.v40-btn-ghost:hover { background: rgba(255, 255, 255, 0.1); }
.v40-badge {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 10.5px;
    font-weight: 600;
    font-family: var(--font-code, monospace);
    border: 1px solid rgba(255, 255, 255, 0.16);
    background: rgba(255, 255, 255, 0.05);
}
.v40-badge.live { border-color: rgba(255, 255, 255, 0.48); background: rgba(255, 255, 255, 0.14); }
.v40-tabs { display: flex; gap: 6px; flex-wrap: wrap; }
.v40-tab {
    padding: 5px 11px;
    border-radius: 999px;
    border: 1px solid rgba(255, 255, 255, 0.12);
    background: transparent;
    color: inherit;
    opacity: 0.72;
    font-size: 11.5px;
    font-weight: 600;
    cursor: pointer;
}
.v40-tab.active { opacity: 1; background: rgba(255, 255, 255, 0.12); border-color: rgba(255, 255, 255, 0.34); }
.v40-out {
    font-family: var(--font-code, monospace);
    font-size: 11.5px;
    padding: 10px 12px;
    border-radius: 9px;
    border: 1px solid rgba(255, 255, 255, 0.12);
    background: rgba(0, 0, 0, 0.45);
    white-space: pre-wrap;
    word-break: break-word;
    max-height: 220px;
    overflow: auto;
}
.v40-chat-feed {
    display: flex;
    flex-direction: column;
    gap: 8px;
    min-height: 260px;
    max-height: 360px;
    overflow-y: auto;
    padding: 10px;
    border-radius: 11px;
    border: 1px solid rgba(255, 255, 255, 0.1);
    background: rgba(255, 255, 255, 0.02);
}
.v40-chat-bubble {
    max-width: 82%;
    padding: 9px 12px;
    border-radius: 11px;
    font-size: 13px;
    line-height: 1.48;
    border: 1px solid rgba(255, 255, 255, 0.12);
    word-break: break-word;
}
.v40-chat-bubble.me { align-self: flex-end; background: rgba(255, 255, 255, 0.12); }
.v40-chat-bubble.admin { align-self: flex-start; background: rgba(255, 255, 255, 0.04); }
.v40-chat-meta { font-size: 10px; opacity: 0.6; margin-top: 4px; font-family: var(--font-code, monospace); }
`;
        document.head.appendChild(st);
    }

    function applyFullAppTheme(themeId) {
        const clean = THEMES_LIST.some(t => t.id === themeId) ? themeId : 'obsidian';
        document.documentElement.setAttribute('data-aura-theme', clean);
        const map = {
            obsidian: 'matte',
            white: 'white',
            blue: 'blue',
            graphite: 'graphite',
            emerald: 'emerald',
            champagne: 'obsidian',
        };
        try { localStorage.setItem('aura_v40_theme', clean); } catch (_) {}
        if (typeof global.applyAuraThemePreset === 'function') {
            global.applyAuraThemePreset(map[clean] || 'matte');
        }
    }

    // -----------------------------------------------------------------------
    // 1. FIRST-TIME INTERACTIVE ONBOARDING WIZARD + VISUAL PRODUCT TOUR
    // -----------------------------------------------------------------------
    function ensureOnboardingModal() {
        if (document.getElementById(ONBOARD_ID)) return;
        const wrap = document.createElement('div');
        wrap.id = ONBOARD_ID;
        wrap.className = 'v40-backdrop';
        wrap.setAttribute('role', 'dialog');
        wrap.setAttribute('aria-label', 'AURA Workspace Setup and Guide');
        wrap.innerHTML =
            `<div class="v40-modal">` +
                `<div class="v40-head">` +
                    `<div>` +
                        `<div class="v40-title" id="v40ObTitle">Welcome to AURA</div>` +
                        `<div class="v40-sub" id="v40ObSub">Personalize your workspace in 60 seconds.</div>` +
                    `</div>` +
                    `<button type="button" id="v40ObTopSkipBtn" class="v40-btn-ghost" style="height:30px;padding:0 10px;font-size:11px;" onclick="AuraV40.closeOnboarding(true)">Already have an account? Log In</button>` +
                `</div>` +
                `<div class="v40-steps-bar" id="v40ObBar">` +
                    `<div class="v40-step-pill" data-s="1"></div>` +
                    `<div class="v40-step-pill" data-s="2"></div>` +
                    `<div class="v40-step-pill" data-s="3"></div>` +
                    `<div class="v40-step-pill" data-s="4"></div>` +
                    `<div class="v40-step-pill" data-s="5"></div>` +
                `</div>` +
                `<div class="v40-body" id="v40ObBody"></div>` +
                `<div class="v40-foot">` +
                    `<button type="button" class="v40-btn-ghost" id="v40ObBackBtn" onclick="AuraV40.obStep(-1)">Back</button>` +
                    `<span id="v40ObStatus" style="font-size:11.5px;opacity:0.75;font-family:var(--font-code,monospace);"></span>` +
                    `<button type="button" class="v40-btn-pri" id="v40ObNextBtn" onclick="AuraV40.obStep(1)">Continue</button>` +
                `</div>` +
            `</div>`;
        document.body.appendChild(wrap);
    }

    function renderOnboardingStep() {
        const body = document.getElementById('v40ObBody');
        const title = document.getElementById('v40ObTitle');
        const sub = document.getElementById('v40ObSub');
        const backBtn = document.getElementById('v40ObBackBtn');
        const nextBtn = document.getElementById('v40ObNextBtn');
        if (!body) return;

        document.querySelectorAll('#v40ObBar .v40-step-pill').forEach(el => {
            el.classList.toggle('done', Number(el.getAttribute('data-s')) <= _v40ObStep);
        });
        backBtn.style.visibility = _v40ObStep > 1 ? 'visible' : 'hidden';
        const skipBtn = document.getElementById('v40ObTopSkipBtn');
        if (skipBtn) skipBtn.textContent = _v40ObPreLoginMode ? 'Already have an account? Log In' : 'Close';
        nextBtn.textContent = _v40ObStep === 5 ? (_v40ObPreLoginMode ? 'Continue to Create Account / Log In' : 'Finish & Enter AURA') : 'Continue';

        const p = Object.assign({}, loadPreLoginDraft(), _v40Profile || {});
        if (_v40ObStep === 1) {
            title.textContent = 'Step 1 of 5 — Tell AURA About You';
            sub.textContent = 'Your name appears on your Home greeting (Good morning, Name). Your email enables AURA updates & news alerts.';
            body.innerHTML =
                `<div class="v40-grid-2">` +
                    `<div><label class="v40-lbl" for="v40InpName">Full Name (Shown on Home Page)</label>` +
                    `<input id="v40InpName" class="v40-input" type="text" maxlength="48" placeholder="e.g. Mohammed Ahmed" value="${esc(p.display_name || '')}"></div>` +
                    `<div><label class="v40-lbl" for="v40InpEmail">Email Address (For AURA Updates Bot)</label>` +
                    `<input id="v40InpEmail" class="v40-input" type="email" maxlength="120" placeholder="you@gmail.com" value="${esc(p.email || '')}"></div>` +
                    `<div><label class="v40-lbl" for="v40InpAge">Age</label>` +
                    `<input id="v40InpAge" class="v40-input" type="number" min="7" max="120" placeholder="e.g. 17" value="${esc(p.age || '')}"></div>` +
                    `<div><label class="v40-lbl" for="v40InpDob">Date of Birth</label>` +
                    `<input id="v40InpDob" class="v40-input" type="date" value="${esc(p.dob || '')}"></div>` +
                `</div>` +
                `<label class="v40-card" style="flex-direction:row;align-items:center;gap:10px;cursor:pointer;">` +
                    `<input id="v40InpEmailOpt" type="checkbox" ${p.email_updates_opt_in !== false ? 'checked' : ''} style="width:16px;height:16px;accent-color:#ffffff;">` +
                    `<span style="font-size:12.5px;">Receive AURA product updates, new plugins, and daily news briefings on email.</span>` +
                `</label>`;
        } else if (_v40ObStep === 2) {
            title.textContent = 'Step 2 of 5 — Set Up Your Starting Wallpaper';
            sub.textContent = 'Starts on NASA Rotating Earth (never forced on cars). Tap any world below to preview live right now.';
            body.innerHTML = `<div class="v40-grid-3">` + STARTER_WALLPAPERS.map(w => (
                `<button type="button" class="v40-card selectable ${_v40ObSelectedWall === w.id ? 'selected' : ''}" onclick="AuraV40.pickObWall('${w.id}')">` +
                    `<div style="font-size:13px;font-weight:700;">${esc(w.name)}</div>` +
                    `<div style="font-size:11.5px;opacity:0.68;">${esc(w.sub)}</div>` +
                    `<span class="v40-badge" style="align-self:flex-start;">${_v40ObSelectedWall === w.id ? 'SELECTED' : 'PREVIEW'}</span>` +
                `</button>`
            )).join('') + `</div>`;
        } else if (_v40ObStep === 3) {
            const tr = _v40Trial || {};
            const daysTxt = tr.exempt ? 'Personal Key or Managed Plan Active' : `${tr.days_left || 5}-Day Free Trial Timer`;
            title.textContent = 'Step 3 of 5 — Free Personal API Key (5-Day Free Trial)';
            sub.textContent = 'Use AURA free for 5 days on our shared key. Within 5 days, add your own 100% free Google AI Studio or Groq key so AURA answers forever.';
            const hasStagedKey = Boolean(sessionStorage.getItem(PRELOGIN_TEMP_KEY_SS));
            body.innerHTML =
                `<div class="v40-card">` +
                    `<div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;">` +
                        `<strong style="font-size:13px;">Zero-Trust Per-Account Encrypted Key Vault</strong>` +
                        `<span class="v40-badge live">${esc(daysTxt)}</span>` +
                    `</div>` +
                    `<div style="font-size:12.5px;line-height:1.62;opacity:0.88;">` +
                        `<strong>1.</strong> Open either official free-tier link below (always $0 free tier, no credit card required).<br>` +
                        `<strong>2.</strong> Click <strong>Create API Key</strong> and copy your key.<br>` +
                        `<strong>3.</strong> Paste it below — encrypted strictly to YOUR account only (zero leaks, never shared with any other user, zero Google exposure warnings). After 5 days, AURA pauses answers ONLY for accounts that have not added a personal key.` +
                    `</div>` +
                    `<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:4px;">` +
                        `<a href="https://aistudio.google.com/app/apikey" target="_blank" rel="noopener noreferrer" class="v40-btn-pri">Get Free Google AI Studio Key ↗</a>` +
                        `<a href="https://console.groq.com/keys" target="_blank" rel="noopener noreferrer" class="v40-btn-ghost">Get Free Groq Key ↗</a>` +
                    `</div>` +
                `</div>` +
                `<div class="v40-card">` +
                    `<label class="v40-lbl" for="v40ObKeyInput">Paste Your Free Google AI Studio (AIza...) or Groq (gsk_...) Key (Optional Now — Required After Day 5)</label>` +
                    `<div style="display:flex;gap:8px;flex-wrap:wrap;">` +
                        `<input id="v40ObKeyInput" class="v40-input" type="password" autocomplete="off" placeholder="${hasStagedKey ? 'Key staged securely — will encrypt on sign in' : 'AIza... or gsk_...'}" style="flex:1;min-width:220px;">` +
                        `<button type="button" class="v40-btn-pri" onclick="AuraV40.saveKeyFromInput('v40ObKeyInput','v40ObKeyNote')">Encrypt &amp; Save Key</button>` +
                    `</div>` +
                    `<div id="v40ObKeyNote" style="font-size:11.5px;font-family:var(--font-code,monospace);opacity:0.8;min-height:16px;">${hasStagedKey ? 'Your free key is staged securely and will be encrypted into your vault immediately after sign-in.' : 'Or press Continue to start your 5-day free trial right away.'}</div>` +
                `</div>`;
        } else if (_v40ObStep === 4) {
            title.textContent = 'Step 4 of 5 — Choose Your App Theme';
            sub.textContent = 'Pick your workspace color (Black, White, Midnight Blue, Graphite, Forest, Charcoal). Changeable anytime in Settings -> Appearance.';
            body.innerHTML = `<div class="v40-grid-3">` + THEMES_LIST.map(t => (
                `<button type="button" class="v40-card selectable ${_v40ObSelectedTheme === t.id ? 'selected' : ''}" onclick="AuraV40.pickObTheme('${t.id}')">` +
                    `<div style="display:flex;align-items:center;justify-content:space-between;">` +
                        `<span style="width:22px;height:22px;border-radius:999px;background:${t.swatch};border:1px solid rgba(128,128,128,0.45);display:inline-block;"></span>` +
                        `<span class="v40-badge">${_v40ObSelectedTheme === t.id ? 'ACTIVE' : 'SELECT'}</span>` +
                    `</div>` +
                    `<div style="font-size:13px;font-weight:700;">${esc(t.name)}</div>` +
                    `<div style="font-size:11.5px;opacity:0.68;">${esc(t.desc)}</div>` +
                `</button>`
            )).join('') + `</div>`;
        } else {
            title.textContent = 'Step 5 of 5 — Workspace Instruction Guide';
            sub.textContent = 'Quick map of where everything is inside AURA before you enter.';
            body.innerHTML =
                `<div class="v40-grid-2">` +
                    `<div class="v40-card"><strong>1. Chat Box &amp; Flagship Modes</strong><div style="font-size:12px;opacity:0.76;line-height:1.5;">Bottom bar switches AURA 2.0 / 2.3 / 2.6, Live Web Citations, Council, <strong>Arena 2x</strong> (Plus+), <strong>Swarm 4x</strong> (Ultra), and VOX Live Voice.</div></div>` +
                    `<div class="v40-card"><strong>2. Universal Real Plugins</strong><div style="font-size:12px;opacity:0.76;line-height:1.5;">Click <strong>Plugins</strong> in the sidebar or chat bar to connect real Gmail/Email, GitHub, Discord, Slack, Telegram, Notion, Weather, RSS, or ANY custom HTTPS API.</div></div>` +
                    `<div class="v40-card"><strong>3. Official Desktop App (100% Safe)</strong><div style="font-size:12px;opacity:0.76;line-height:1.5;">Click <strong>Desktop App</strong> (or Settings -> Desktop App) to place the verified standalone AURA icon straight on your Desktop — zero code files downloaded.</div></div>` +
                    `<div class="v40-card"><strong>4. Living Wallpapers &amp; Themes</strong><div style="font-size:12px;opacity:0.76;line-height:1.5;">Sidebar -> <strong>Wallpapers</strong> or <strong>Settings -> Appearance</strong> gives NASA Space + 71 living worlds and Black, White, Blue, Graphite, Forest &amp; Charcoal themes.</div></div>` +
                    `<div class="v40-card"><strong>5. Free Personal API Keys (5-Day Timer)</strong><div style="font-size:12px;opacity:0.76;line-height:1.5;">Sidebar -> <strong>API Keys</strong> tracks your 5-day trial and stores your free Google AI Studio / Groq key with per-account authenticated encryption.</div></div>` +
                    `<div class="v40-card"><strong>6. Direct Chat with Admin</strong><div style="font-size:12px;opacity:0.76;line-height:1.5;">Click <strong>Chat with Admin</strong> anytime in the sidebar or Subscriptions to message the AURA team privately inside the app.</div></div>` +
                `</div>`;
        }
    }

    async function saveProfileStep1() {
        const nameEl = document.getElementById('v40InpName');
        if (!nameEl) return true;
        const statusEl = document.getElementById('v40ObStatus');
        const payload = {
            display_name: nameEl.value.trim(),
            email: (document.getElementById('v40InpEmail')?.value || '').trim(),
            age: (document.getElementById('v40InpAge')?.value || '').trim(),
            dob: (document.getElementById('v40InpDob')?.value || '').trim(),
            email_updates_opt_in: Boolean(document.getElementById('v40InpEmailOpt')?.checked),
        };
        if (payload.email && (!payload.email.includes('@') || !payload.email.split('@').pop().includes('.'))) {
            if (statusEl) statusEl.textContent = 'Please enter a valid email address (or leave blank).';
            return false;
        }
        if (payload.age) {
            const ageNum = Number(payload.age);
            if (!Number.isFinite(ageNum) || ageNum < 7 || ageNum > 120) {
                if (statusEl) statusEl.textContent = 'Age must be between 7 and 120.';
                return false;
            }
        }
        savePreLoginDraft(payload);
        if (_v40ObPreLoginMode || !global.currentUser) {
            if (statusEl) statusEl.textContent = '';
            return true;
        }
        const r = await apiCall('/api/user/profile', 'POST', payload);
        if (!r.ok || !r.data.success) {
            if (statusEl) statusEl.textContent = (r.data && r.data.error) || 'Please check your inputs.';
            return false;
        }
        _v40Profile = r.data.profile;
        if (global.currentUser && _v40Profile.display_name) {
            global.currentUser.display_name = _v40Profile.display_name;
            if (typeof global.updateUserUI === 'function') global.updateUserUI(global.currentUser);
            if (typeof global.updateTimeGreeting === 'function') global.updateTimeGreeting();
        }
        if (statusEl) statusEl.textContent = '';
        return true;
    }

    async function obStep(delta) {
        if (_v40ObStep === 1 && delta > 0) {
            const ok = await saveProfileStep1();
            if (!ok) return;
        }
        if (_v40ObStep === 4 && delta > 0) {
            savePreLoginDraft({ theme: _v40ObSelectedTheme });
            if (!_v40ObPreLoginMode && global.currentUser) {
                await apiCall('/api/user/profile', 'POST', { theme: _v40ObSelectedTheme });
            }
        }
        const next = _v40ObStep + delta;
        if (next < 1) return;
        if (next > 5) {
            await closeOnboarding(false);
            return;
        }
        _v40ObStep = next;
        renderOnboardingStep();
    }

    async function closeOnboarding(skipped) {
        const bd = document.getElementById(ONBOARD_ID);
        if (bd) bd.classList.remove('open');
        try {
            localStorage.setItem('aura_v40_onboard_done', '1');
            localStorage.setItem(PRELOGIN_DONE_KEY, '1');
        } catch (_) {}
        savePreLoginDraft({ theme: _v40ObSelectedTheme, wallpaper: _v40ObSelectedWall, onboarding_completed: true });
        if (_v40ObPreLoginMode || !global.currentUser) {
            _v40ObPreLoginMode = false;
            const authOv = document.getElementById('authOverlay');
            if (authOv) authOv.style.display = 'flex';
            if (!skipped && typeof global.switchAuthTab === 'function') {
                global.switchAuthTab('register');
            }
            return;
        }
        await apiCall('/api/user/profile', 'POST', { onboarding_completed: true, theme: _v40ObSelectedTheme });
        if (_v40Profile) _v40Profile.onboarding_completed = true;
    }

    async function syncPreLoginDraftAfterAuth() {
        const draft = loadPreLoginDraft();
        const hasDraft = Boolean(draft && (draft.display_name || draft.email || draft.age || draft.dob || draft.theme));
        if (hasDraft) {
            const r = await apiCall('/api/user/profile', 'POST', Object.assign({}, draft, { onboarding_completed: true }));
            if (r.ok && r.data && r.data.profile) {
                _v40Profile = r.data.profile;
                if (global.currentUser && _v40Profile.display_name) {
                    global.currentUser.display_name = _v40Profile.display_name;
                }
                if (_v40Profile.theme) applyFullAppTheme(_v40Profile.theme);
            }
            try { localStorage.removeItem(PRELOGIN_DRAFT_KEY); } catch (_) {}
        }
        let stagedKey = '';
        try { stagedKey = (sessionStorage.getItem(PRELOGIN_TEMP_KEY_SS) || '').trim(); } catch (_) {}
        if (stagedKey) {
            const prov = stagedKey.startsWith('gsk_') ? 'groq' : (stagedKey.startsWith('sk-or-') ? 'openrouter' : 'gemini');
            const kr = await apiCall('/api/user/keys', 'POST', { provider: prov, api_key: stagedKey, preferred_provider: prov });
            if (kr.ok && kr.data && kr.data.byok_envelope) {
                try { localStorage.setItem('aura_byok_vault_envelope', kr.data.byok_envelope); } catch (_) {}
            }
            try { sessionStorage.removeItem(PRELOGIN_TEMP_KEY_SS); } catch (_) {}
        }
    }

    function maybeOpenPreLoginOnboarding() {
        try {
            if (localStorage.getItem(PRELOGIN_DONE_KEY) === '1') return false;
        } catch (_) {}
        openOnboarding(1, { preLogin: true });
        return true;
    }

    // -----------------------------------------------------------------------
    // 2. UNIVERSAL REAL PLUGINS MARKETPLACE & CUSTOM API BUILDER
    // -----------------------------------------------------------------------
    function ensurePluginsModal() {
        if (document.getElementById(PLUGINS_ID)) return;
        const wrap = document.createElement('div');
        wrap.id = PLUGINS_ID;
        wrap.className = 'v40-backdrop';
        wrap.setAttribute('role', 'dialog');
        wrap.setAttribute('aria-label', 'AURA Universal Real Plugins Hub');
        wrap.addEventListener('click', function (e) { if (e.target === wrap) closePluginsModal(); });
        wrap.innerHTML =
            `<div class="v40-modal" style="width:min(880px,96vw);">` +
                `<div class="v40-head">` +
                    `<div>` +
                        `<div class="v40-title">AURA Universal Plugins Hub</div>` +
                        `<div class="v40-sub" id="v40PluginsSub">Plug real services (Gmail, GitHub, Discord, Slack, Telegram, Notion, Weather, RSS) or connect ANY HTTPS API / Webhook in the world.</div>` +
                    `</div>` +
                    `<div style="display:flex;align-items:center;gap:8px;">` +
                        `<span id="v40PluginsQuotaBadge" class="v40-badge">0 Active</span>` +
                        `<button type="button" class="v40-btn-ghost" style="height:30px;padding:0 10px;font-size:11px;" onclick="AuraV40.closePluginsModal()">ESC</button>` +
                    `</div>` +
                `</div>` +
                `<div class="v40-body">` +
                    `<div class="v40-tabs" id="v40PluginCats"></div>` +
                    `<div id="v40PluginEditorWrap" style="display:none;"></div>` +
                    `<div id="v40PluginOutBox" class="v40-out" style="display:none;"></div>` +
                    `<div id="v40PluginsGrid" class="v40-grid-2"></div>` +
                `</div>` +
            `</div>`;
        document.body.appendChild(wrap);
    }

    async function openPluginsModal() {
        ensurePluginsModal();
        document.getElementById(PLUGINS_ID).classList.add('open');
        const grid = document.getElementById('v40PluginsGrid');
        if (grid) grid.innerHTML = '<div style="font-size:12.5px;opacity:0.7;">Loading your live plugins...</div>';
        const r = await apiCall('/api/plugins', 'GET');
        if (!r.ok || !r.data.ok) {
            if (grid) grid.innerHTML = `<div style="font-size:12.5px;">${esc((r.data && r.data.error) || 'Please sign in to connect plugins.')}</div>`;
            return;
        }
        _v40PluginsData = r.data;
        renderPluginsUI();
    }

    function closePluginsModal() {
        const el = document.getElementById(PLUGINS_ID);
        if (el) el.classList.remove('open');
    }

    function renderPluginsUI() {
        if (!_v40PluginsData) return;
        const badge = document.getElementById('v40PluginsQuotaBadge');
        if (badge) {
            const maxP = _v40PluginsData.max_plugins;
            badge.textContent = maxP ? `${_v40PluginsData.active_count} / ${maxP} Active (Free)` : `${_v40PluginsData.active_count} Active (Unlimited)`;
        }
        const cats = ['All', 'Zero-Auth Live', 'Communication', 'Developer', 'Productivity', 'Cloud & Deploy', 'Automation', '+ Plug Any API'];
        const catsEl = document.getElementById('v40PluginCats');
        if (catsEl) {
            catsEl.innerHTML = cats.map(c => (
                `<button type="button" class="v40-tab ${_v40ActivePluginCategory === c ? 'active' : ''}" onclick="AuraV40.setPluginCat('${esc(c)}')">${esc(c)}</button>`
            )).join('');
        }

        const editor = document.getElementById('v40PluginEditorWrap');
        const grid = document.getElementById('v40PluginsGrid');
        if (_v40ActivePluginCategory === '+ Plug Any API') {
            if (editor) {
                editor.style.display = 'block';
                editor.innerHTML =
                    `<div class="v40-card">` +
                        `<strong style="font-size:13.5px;">Universal Custom Plugin Builder — Plug Any HTTPS API, Webhook, or MCP Endpoint</strong>` +
                        `<div style="font-size:12px;opacity:0.74;">AURA encrypts your secret per-account, verifies live HTTPS reachability, and lets you invoke it by keyword or @plugin_name right in chat.</div>` +
                        `<div class="v40-grid-2">` +
                            `<div><label class="v40-lbl">Plugin Name</label><input id="v40CpName" class="v40-input" placeholder="e.g. Stripe Orders or My CRM"></div>` +
                            `<div><label class="v40-lbl">HTTPS Endpoint URL</label><input id="v40CpUrl" class="v40-input" type="url" placeholder="https://api.example.com/v1/status"></div>` +
                            `<div><label class="v40-lbl">HTTP Method</label><select id="v40CpMethod" class="v40-select"><option value="GET">GET</option><option value="POST">POST</option></select></div>` +
                            `<div><label class="v40-lbl">Authentication</label><select id="v40CpAuth" class="v40-select"><option value="none">None (Public HTTPS)</option><option value="bearer">Bearer Token</option><option value="header">Custom API Key Header</option><option value="basic">Basic Auth (user:pass)</option></select></div>` +
                            `<div><label class="v40-lbl">Header Name (If Custom Header)</label><input id="v40CpHdr" class="v40-input" value="X-API-Key"></div>` +
                            `<div><label class="v40-lbl">Token / Secret (Encrypted)</label><input id="v40CpSecret" class="v40-input" type="password" placeholder="Optional secret"></div>` +
                            `<div><label class="v40-lbl">Chat Trigger Keywords (comma-separated)</label><input id="v40CpKw" class="v40-input" placeholder="e.g. crm, orders, inventory"></div>` +
                            `<div><label class="v40-lbl">Short Description</label><input id="v40CpDesc" class="v40-input" placeholder="What does this endpoint do?"></div>` +
                        `</div>` +
                        `<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:4px;">` +
                            `<button type="button" class="v40-btn-pri" onclick="AuraV40.saveCustomPlugin(true)">Test &amp; Plug Live</button>` +
                            `<button type="button" class="v40-btn-ghost" onclick="AuraV40.saveCustomPlugin(false)">Save Without Test</button>` +
                        `</div>` +
                    `</div>`;
            }
            const customList = _v40PluginsData.custom_plugins || [];
            grid.innerHTML = customList.length ? customList.map(renderPluginCard).join('') : '<div style="font-size:12px;opacity:0.68;">No custom API plugins yet. Add any HTTPS endpoint above.</div>';
            return;
        }

        if (editor && !_v40EditingPluginId) editor.style.display = 'none';
        const all = (_v40PluginsData.plugins || []).concat(_v40PluginsData.custom_plugins || []);
        const filtered = _v40ActivePluginCategory === 'All'
            ? all
            : all.filter(p => p.category === _v40ActivePluginCategory);
        grid.innerHTML = filtered.map(renderPluginCard).join('');
    }

    function renderPluginCard(p) {
        const isConn = Boolean(p.connected);
        return (
            `<div class="v40-card">` +
                `<div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">` +
                    `<strong style="font-size:13px;">${esc(p.name)}</strong>` +
                    `<span class="v40-badge ${isConn ? 'live' : ''}">${isConn ? (p.verified ? 'LIVE' : 'PLUGGED') : esc(p.category)}</span>` +
                `</div>` +
                `<div style="font-size:12px;opacity:0.74;line-height:1.45;">${esc(p.tagline || '')}</div>` +
                (p.status_note ? `<div style="font-size:11px;font-family:var(--font-code,monospace);opacity:0.72;">${esc(p.status_note)}</div>` : '') +
                `<div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:auto;padding-top:4px;">` +
                    (p.is_custom
                        ? `<button type="button" class="v40-btn-pri" style="height:30px;font-size:11.5px;" onclick="AuraV40.runPlugin('${esc(p.id)}','run')">Run Live</button>` +
                          `<button type="button" class="v40-btn-ghost" style="height:30px;font-size:11.5px;" onclick="AuraV40.unplug('${esc(p.id)}')">Unplug</button>`
                        : (isConn
                            ? `<button type="button" class="v40-btn-pri" style="height:30px;font-size:11.5px;" onclick="AuraV40.runPlugin('${esc(p.id)}','${esc((p.actions && p.actions[0]) || 'test')}')">Run Live</button>` +
                              `<button type="button" class="v40-btn-ghost" style="height:30px;font-size:11.5px;" onclick="AuraV40.openPluginConfig('${esc(p.id)}')">Configure</button>` +
                              `<button type="button" class="v40-btn-ghost" style="height:30px;font-size:11.5px;" onclick="AuraV40.unplug('${esc(p.id)}')">Unplug</button>`
                            : `<button type="button" class="v40-btn-pri" style="height:30px;font-size:11.5px;" onclick="AuraV40.openPluginConfig('${esc(p.id)}')">${p.auth_mode === 'none' ? 'Plug Live (1-Click)' : 'Connect &amp; Plug'}</button>`
                        )
                    ) +
                `</div>` +
            `</div>`
        );
    }

    function openPluginConfig(pid) {
        const spec = (_v40PluginsData && _v40PluginsData.plugins || []).find(x => x.id === pid);
        if (!spec) return;
        _v40EditingPluginId = pid;
        const editor = document.getElementById('v40PluginEditorWrap');
        if (!editor) return;
        const masked = spec.masked_config || {};
        editor.style.display = 'block';
        editor.innerHTML =
            `<div class="v40-card">` +
                `<div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;">` +
                    `<strong style="font-size:13.5px;">Connect ${esc(spec.name)}</strong>` +
                    `<div style="display:flex;gap:6px;">` +
                        (spec.docs_url ? `<a href="${esc(spec.docs_url)}" target="_blank" rel="noopener noreferrer" class="v40-btn-ghost" style="height:28px;font-size:11px;">${esc(spec.docs_label || 'Setup Guide')} ↗</a>` : '') +
                        `<button type="button" class="v40-btn-ghost" style="height:28px;font-size:11px;" onclick="AuraV40.cancelPluginConfig()">Cancel</button>` +
                    `</div>` +
                `</div>` +
                `<div class="v40-grid-2">` +
                    (spec.fields || []).map(f => (
                        `<div><label class="v40-lbl">${esc(f.label)}${f.required ? ' *' : ''}</label>` +
                        `<input class="v40-input" data-pf-key="${esc(f.key)}" type="${esc(f.type || 'text')}" autocomplete="off" ` +
                        `placeholder="${esc(masked[f.key] ? ('Saved: ' + masked[f.key]) : (f.placeholder || ''))}" ` +
                        `value="${f.secret ? '' : esc(masked[f.key] || f.default || '')}"></div>`
                    )).join('') +
                `</div>` +
                `<div style="display:flex;gap:8px;flex-wrap:wrap;">` +
                    `<button type="button" class="v40-btn-pri" onclick="AuraV40.submitPluginConnect('${esc(pid)}', true)">Test &amp; Plug Live</button>` +
                    `<button type="button" class="v40-btn-ghost" onclick="AuraV40.submitPluginConnect('${esc(pid)}', false)">Save Encrypted Only</button>` +
                `</div>` +
            `</div>`;
        editor.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }

    function showPluginOut(txt) {
        const box = document.getElementById('v40PluginOutBox');
        if (!box) return;
        box.style.display = 'block';
        box.textContent = txt;
    }

    async function submitPluginConnect(pid, runLiveTest) {
        const cfg = {};
        document.querySelectorAll('#v40PluginEditorWrap [data-pf-key]').forEach(inp => {
            cfg[inp.getAttribute('data-pf-key')] = inp.value.trim();
        });
        showPluginOut(`Connecting ${pid}${runLiveTest ? ' & running live verification...' : '...'}`);
        const r = await apiCall('/api/plugins/connect', 'POST', { plugin_id: pid, config: cfg, run_live_test: Boolean(runLiveTest) });
        if (!r.ok || !r.data.ok) {
            showPluginOut('Connection failed: ' + ((r.data && r.data.error) || ('HTTP ' + r.status)));
            return;
        }
        _v40EditingPluginId = null;
        showPluginOut(`LIVE PLUGGED: ${r.data.status_note || 'Connected'}\n` + (r.data.preview ? JSON.stringify(r.data.preview, null, 2).slice(0, 900) : ''));
        const fresh = await apiCall('/api/plugins', 'GET');
        if (fresh.ok && fresh.data.ok) _v40PluginsData = fresh.data;
        renderPluginsUI();
    }

    async function saveCustomPlugin(runLiveTest) {
        const payload = {
            name: (document.getElementById('v40CpName')?.value || '').trim(),
            base_url: (document.getElementById('v40CpUrl')?.value || '').trim(),
            method: document.getElementById('v40CpMethod')?.value || 'GET',
            auth_type: document.getElementById('v40CpAuth')?.value || 'none',
            auth_header_name: (document.getElementById('v40CpHdr')?.value || 'X-API-Key').trim(),
            secret_value: (document.getElementById('v40CpSecret')?.value || '').trim(),
            keywords: (document.getElementById('v40CpKw')?.value || '').trim(),
            description: (document.getElementById('v40CpDesc')?.value || '').trim(),
            run_live_test: Boolean(runLiveTest),
        };
        showPluginOut('Validating & plugging custom HTTPS connector...');
        const r = await apiCall('/api/plugins/custom', 'POST', payload);
        if (!r.ok || !r.data.ok) {
            showPluginOut('Could not connect custom plugin: ' + ((r.data && r.data.error) || ('HTTP ' + r.status)));
            return;
        }
        showPluginOut(`CUSTOM PLUGIN LIVE: ${r.data.status_note || 'Saved'}\n` + (r.data.preview ? JSON.stringify(r.data.preview, null, 2).slice(0, 900) : ''));
        const fresh = await apiCall('/api/plugins', 'GET');
        if (fresh.ok && fresh.data.ok) _v40PluginsData = fresh.data;
        renderPluginsUI();
    }

    async function runPlugin(pid, action) {
        let params = {};
        if (pid === 'discord' || pid === 'slack' || pid === 'telegram') {
            const msg = global.prompt('Enter message to send live:');
            if (!msg) return;
            params = { message: msg };
        } else if (pid === 'supabase') {
            const tbl = global.prompt('Enter Supabase table name to query:');
            if (!tbl) return;
            params = { table: tbl };
        }
        showPluginOut(`Executing live plugin '${pid}' (${action})...`);
        const r = await apiCall('/api/plugins/execute', 'POST', { plugin_id: pid, action: action, params: params });
        if (!r.ok || !r.data.ok) {
            showPluginOut('Execution error: ' + ((r.data && r.data.error) || ('HTTP ' + r.status)));
            return;
        }
        showPluginOut(`${r.data.summary || 'Success'}\n\n${JSON.stringify(r.data.data, null, 2).slice(0, 1800)}`);
    }

    async function unplug(pid) {
        await apiCall('/api/plugins/disconnect', 'POST', { plugin_id: pid });
        showPluginOut(`Disconnected plugin '${pid}' and erased its encrypted credentials.`);
        const fresh = await apiCall('/api/plugins', 'GET');
        if (fresh.ok && fresh.data.ok) _v40PluginsData = fresh.data;
        renderPluginsUI();
    }

    // -----------------------------------------------------------------------
    // 3. BUILT-IN "CHAT WITH ADMIN" LIVE SUPPORT DRAWER (ZERO PHONE NUMBERS!)
    // -----------------------------------------------------------------------
    function ensureAdminChatModal() {
        if (document.getElementById(ADMIN_CHAT_ID)) return;
        const wrap = document.createElement('div');
        wrap.id = ADMIN_CHAT_ID;
        wrap.className = 'v40-backdrop';
        wrap.setAttribute('role', 'dialog');
        wrap.setAttribute('aria-label', 'Chat with AURA Admin');
        wrap.addEventListener('click', function (e) { if (e.target === wrap) closeAdminChat(); });
        wrap.innerHTML =
            `<div class="v40-modal" style="width:min(580px,96vw);">` +
                `<div class="v40-head">` +
                    `<div>` +
                        `<div class="v40-title">Chat with AURA Admin</div>` +
                        `<div class="v40-sub">Private direct messaging with the AURA Founder for subscriptions, renewals, keys &amp; support.</div>` +
                    `</div>` +
                    `<button type="button" class="v40-btn-ghost" style="height:30px;padding:0 10px;font-size:11px;" onclick="AuraV40.closeAdminChat()">ESC</button>` +
                `</div>` +
                `<div class="v40-body">` +
                    `<div style="display:flex;gap:6px;flex-wrap:wrap;">` +
                        `<button type="button" class="v40-tab" onclick="AuraV40.prefillAdminChat('Hi Admin, I would like to request an AURA Plus / Pro / Ultra subscription key.')">Request Plan Key</button>` +
                        `<button type="button" class="v40-tab" onclick="AuraV40.prefillAdminChat('Hi Admin, I would like to renew my subscription key.')">Renew Key</button>` +
                        `<button type="button" class="v40-tab" onclick="AuraV40.prefillAdminChat('Hi Admin, I need help with my AURA workspace or plugins.')">Get Support</button>` +
                    `</div>` +
                    `<div id="v40AdminChatFeed" class="v40-chat-feed"><div style="font-size:12.5px;opacity:0.65;margin:auto;">Loading conversation...</div></div>` +
                    `<form onsubmit="event.preventDefault(); AuraV40.sendAdminChat();" style="display:flex;gap:8px;">` +
                        `<input id="v40AdminChatInput" class="v40-input" type="text" maxlength="1900" placeholder="Write a message directly to AURA Admin..." style="flex:1;">` +
                        `<button type="submit" class="v40-btn-pri">Send</button>` +
                    `</form>` +
                `</div>` +
            `</div>`;
        document.body.appendChild(wrap);
    }

    async function loadAdminChatHistory() {
        const feed = document.getElementById('v40AdminChatFeed');
        if (!feed) return;
        const r = await apiCall('/api/support/chat', 'GET');
        if (!r.ok || !r.data.success) {
            feed.innerHTML = '<div style="font-size:12.5px;opacity:0.7;margin:auto;">Sign in to start a private conversation with AURA Admin.</div>';
            return;
        }
        const msgs = r.data.messages || [];
        if (!msgs.length) {
            feed.innerHTML = '<div style="font-size:12.5px;opacity:0.68;margin:auto;text-align:center;">No messages yet. Say hello or tap a quick topic above — AURA Admin replies directly here.</div>';
            return;
        }
        feed.innerHTML = msgs.map(m => (
            `<div class="v40-chat-bubble ${m.sender === 'admin' ? 'admin' : 'me'}">` +
                `<div>${esc(m.message)}</div>` +
                `<div class="v40-chat-meta">${m.sender === 'admin' ? 'AURA Admin' : 'You'} · ${esc(fmtTime(m.created_at))}</div>` +
            `</div>`
        )).join('');
        feed.scrollTop = feed.scrollHeight;
    }

    function openAdminChat(prefillMsg) {
        ensureAdminChatModal();
        document.getElementById(ADMIN_CHAT_ID).classList.add('open');
        const inp = document.getElementById('v40AdminChatInput');
        if (inp && prefillMsg) inp.value = String(prefillMsg);
        loadAdminChatHistory();
        if (_v40AdminChatTimer) clearInterval(_v40AdminChatTimer);
        _v40AdminChatTimer = setInterval(loadAdminChatHistory, 7000);
        setTimeout(() => { if (inp) inp.focus(); }, 40);
    }

    function closeAdminChat() {
        const el = document.getElementById(ADMIN_CHAT_ID);
        if (el) el.classList.remove('open');
        if (_v40AdminChatTimer) { clearInterval(_v40AdminChatTimer); _v40AdminChatTimer = null; }
    }

    async function sendAdminChat() {
        const inp = document.getElementById('v40AdminChatInput');
        const txt = (inp && inp.value || '').trim();
        if (!txt) return;
        inp.value = '';
        const r = await apiCall('/api/support/chat', 'POST', { message: txt });
        if (r.ok && r.data.success) {
            loadAdminChatHistory();
        }
    }

    // -----------------------------------------------------------------------
    // 4. PERSONAL FREE API KEY SAVE & 5-DAY TRIAL LOCK MODAL
    // -----------------------------------------------------------------------
    async function saveKeyFromInput(inputId, noteId) {
        const inp = document.getElementById(inputId);
        const note = document.getElementById(noteId);
        const rawKey = (inp && inp.value || '').trim();
        if (!rawKey) {
            if (note) note.textContent = 'Paste a valid Google AI Studio (AIza...) or Groq (gsk_...) key first.';
            return false;
        }
        // If user is in Pre-Login setup, stage strictly in volatile sessionStorage (never localStorage) until sign-in encrypts it!
        if (_v40ObPreLoginMode || !global.currentUser) {
            try { sessionStorage.setItem(PRELOGIN_TEMP_KEY_SS, rawKey); } catch (_) {}
            if (inp) inp.value = '';
            if (note) note.textContent = 'Key staged securely in session memory — it will be encrypted into your private vault the moment you sign up or log in.';
            return true;
        }
        const provider = rawKey.startsWith('gsk_') ? 'groq' : (rawKey.startsWith('sk-or-') ? 'openrouter' : 'gemini');
        if (note) note.textContent = 'Encrypting & saving strictly to your private account vault...';
        const r = await apiCall('/api/user/keys', 'POST', { provider: provider, api_key: rawKey, preferred_provider: provider });
        if (!r.ok || !r.data.success) {
            if (note) note.textContent = (r.data && r.data.error) || 'Could not save key. Verify the key format.';
            return false;
        }
        if (r.data.byok_envelope) {
            try { localStorage.setItem('aura_byok_vault_envelope', r.data.byok_envelope); } catch (_) {}
        }
        if (r.data.trial) _v40Trial = r.data.trial;
        if (inp) inp.value = '';
        if (note) note.textContent = `Encrypted & active (${provider.toUpperCase()}). Your account is unlocked with zero trial limits.`;
        updateTrialBadgeUI();
        return true;
    }

    function openByokRequiredModal(trial, message) {
        let el = document.getElementById(BYOK_GATE_ID);
        if (!el) {
            el = document.createElement('div');
            el.id = BYOK_GATE_ID;
            el.className = 'v40-backdrop';
            el.setAttribute('role', 'dialog');
            el.setAttribute('aria-label', 'Add Your Free Personal API Key');
            document.body.appendChild(el);
        }
        el.innerHTML =
            `<div class="v40-modal" style="width:min(560px,95vw);">` +
                `<div class="v40-head">` +
                    `<div>` +
                        `<div class="v40-title">Connect Your Free Personal API Key</div>` +
                        `<div class="v40-sub">Your 5-day shared trial ended — add your own $0 free key in 30 seconds to keep using AURA forever.</div>` +
                    `</div>` +
                    `<button type="button" class="v40-btn-ghost" style="height:30px;padding:0 10px;font-size:11px;" onclick="document.getElementById('${BYOK_GATE_ID}').classList.remove('open')">Close</button>` +
                `</div>` +
                `<div class="v40-body">` +
                    `<div class="v40-card" style="font-size:12.5px;line-height:1.55;">${esc(message || 'Your 5-day shared free trial has ended. Paste your own free Google AI Studio or Groq API key below — encrypted privately to your account only.')}</div>` +
                    `<div style="display:flex;gap:8px;flex-wrap:wrap;">` +
                        `<a href="https://aistudio.google.com/app/apikey" target="_blank" rel="noopener noreferrer" class="v40-btn-pri">Get Free Google AI Studio Key ↗</a>` +
                        `<a href="https://console.groq.com/keys" target="_blank" rel="noopener noreferrer" class="v40-btn-ghost">Get Free Groq Key ↗</a>` +
                    `</div>` +
                    `<div style="display:flex;gap:8px;flex-wrap:wrap;">` +
                        `<input id="v40GateKeyInput" class="v40-input" type="password" autocomplete="off" placeholder="Paste AIza... or gsk_..." style="flex:1;min-width:210px;">` +
                        `<button type="button" class="v40-btn-pri" onclick="AuraV40.saveKeyFromInput('v40GateKeyInput','v40GateKeyNote').then(ok=>{if(ok) setTimeout(()=>document.getElementById('${BYOK_GATE_ID}').classList.remove('open'),900);})">Unlock Now</button>` +
                    `</div>` +
                    `<div id="v40GateKeyNote" style="font-size:11.5px;font-family:var(--font-code,monospace);opacity:0.8;min-height:16px;">Zero leaks: stored with per-user Encrypt-then-MAC encryption.</div>` +
                `</div>` +
            `</div>`;
        el.classList.add('open');
    }

    function updateTrialBadgeUI() {
        const el = document.getElementById('sidebarByokTrialNote');
        if (!el || !_v40Trial) return;
        if (_v40Trial.exempt) {
            el.textContent = _v40Trial.exempt_reason === 'personal_key' ? 'Personal Key Encrypted' : (_v40Trial.exempt_reason === 'paid_plan' ? 'Managed Plan Keys Active' : 'Owner Unlimited');
        } else if (_v40Trial.locked) {
            el.textContent = '5-Day Trial Ended — Add Free Key';
        } else {
            el.textContent = `${_v40Trial.days_left}d Left on Shared Trial — Add Free Key`;
        }
    }

    // -----------------------------------------------------------------------
    // BOOT & PUBLIC API
    // -----------------------------------------------------------------------
    function onAuthReady(authData) {
        injectStyles();
        if (!authData || !authData.user) return;
        _v40Profile = authData.profile || {};
        _v40Trial = (authData.byok && authData.byok.trial) || null;
        if (_v40Profile.display_name && global.currentUser) {
            global.currentUser.display_name = _v40Profile.display_name;
            if (typeof global.updateUserUI === 'function') global.updateUserUI(global.currentUser);
            if (typeof global.updateTimeGreeting === 'function') global.updateTimeGreeting();
        }
        const savedTheme = _v40Profile.theme || localStorage.getItem('aura_v40_theme') || 'obsidian';
        _v40ObSelectedTheme = savedTheme;
        applyFullAppTheme(savedTheme);
        updateTrialBadgeUI();

        const alreadyLocal = localStorage.getItem('aura_v40_onboard_done') === '1';
        if (!_v40Profile.onboarding_completed && !alreadyLocal) {
            setTimeout(() => openOnboarding(1, { preLogin: false }), 500);
        }
    }

    function openOnboarding(startStep, opts) {
        injectStyles();
        ensureOnboardingModal();
        _v40ObPreLoginMode = Boolean((opts && opts.preLogin) || !global.currentUser);
        _v40ObStep = Number(startStep || 1);
        renderOnboardingStep();
        document.getElementById(ONBOARD_ID).classList.add('open');
    }

    // Apply stored theme immediately on script load (prevents flash!)
    injectStyles();
    try {
        const initTheme = localStorage.getItem('aura_v40_theme');
        if (initTheme) applyFullAppTheme(initTheme);
    } catch (_) {}

    document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape') {
            closePluginsModal();
            closeAdminChat();
            const g = document.getElementById(BYOK_GATE_ID);
            if (g) g.classList.remove('open');
        }
    });

    // -----------------------------------------------------------------------
    // 5. OFFICIAL 100% SAFE STANDALONE DESKTOP APP INSTALLER (ZERO CODE EXPOSED)
    // -----------------------------------------------------------------------
    global._auraDeferredInstallPrompt = null;
    global.addEventListener('beforeinstallprompt', function (ev) {
        ev.preventDefault();
        global._auraDeferredInstallPrompt = ev;
        const st = document.getElementById('desktopOsModalStatus');
        if (st) st.textContent = 'Ready for 1-Click Install';
    });
    global.addEventListener('appinstalled', function () {
        global._auraDeferredInstallPrompt = null;
        const st = document.getElementById('desktopOsModalStatus');
        const note = document.getElementById('desktopOsModalNote');
        if (st) st.textContent = 'Installed on Desktop';
        if (note) note.textContent = 'AURA Desktop App is installed! Double-click the AURA icon on your Desktop or Start Menu anytime.';
    });

    async function installDesktopApp() {
        const note = document.getElementById('desktopOsModalNote');
        const note2 = document.getElementById('laptopCompanionNote');
        const setMsg = function (msg) {
            if (note) note.textContent = msg;
            if (note2) note2.textContent = msg;
        };
        if (global.matchMedia && global.matchMedia('(display-mode: standalone)').matches) {
            setMsg('You are already running the official installed AURA Desktop App!');
            return;
        }
        if (global._auraDeferredInstallPrompt) {
            try {
                global._auraDeferredInstallPrompt.prompt();
                const choice = await global._auraDeferredInstallPrompt.userChoice;
                if (choice && choice.outcome === 'accepted') {
                    setMsg('Installing AURA onto your Desktop & Start Menu... Double-click the AURA icon anytime!');
                } else {
                    setMsg('Install cancelled. You can click Install AURA Desktop App anytime.');
                }
                global._auraDeferredInstallPrompt = null;
                return;
            } catch (_) {}
        }
        const isMac = /mac/i.test(navigator.platform || '');
        const isMobile = /android|iphone|ipad/i.test(navigator.userAgent || '');
        if (isMobile) {
            setMsg('On phone: Tap Browser Menu -> "Add to Home Screen" for mobile app, OR tap "Copy Laptop Link" to install on your PC/Laptop.');
        } else if (isMac) {
            setMsg('In Chrome/Edge: click the Install icon on the right side of the address bar (or File -> Add to Dock in Safari) to place AURA on your Desktop.');
        } else {
            setMsg('In Chrome/Edge: click the Install App icon on the right side of the address bar (or Menu -> Cast, save, and share -> Install AURA) to place the official AURA icon directly on your Desktop!');
        }
    }

    function copyLaptopInstallLink() {
        const link = 'https://www.aura-agent.xyz/?install=desktop';
        const note = document.getElementById('desktopOsModalNote');
        const note2 = document.getElementById('laptopCompanionNote');
        const done = function () {
            const msg = 'Copied laptop install link: ' + link + ' — Open it in Chrome/Edge on your PC and click Install!';
            if (note) note.textContent = msg;
            if (note2) note2.textContent = msg;
        };
        if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(link).then(done).catch(done);
        } else {
            done();
        }
    }

    async function shareLaptopInstallLink() {
        const link = 'https://www.aura-agent.xyz/?install=desktop';
        if (navigator.share) {
            try {
                await navigator.share({
                    title: 'Install AURA Desktop App',
                    text: 'Open this link on your laptop or PC browser to install the official 100% safe AURA Desktop App:',
                    url: link,
                });
                return;
            } catch (_) {}
        }
        copyLaptopInstallLink();
    }

    function runSafeDeviceInfo(outId) {
        const box = document.getElementById(outId || 'desktopOsQuickResult');
        if (!box) return;
        box.style.display = 'block';
        const cores = navigator.hardwareConcurrency || 'N/A';
        const ram = navigator.deviceMemory ? (navigator.deviceMemory + ' GB+') : 'Standard';
        const mode = (global.matchMedia && global.matchMedia('(display-mode: standalone)').matches) ? 'Installed Standalone Desktop App' : 'Web Workspace';
        box.textContent = `Mode: ${mode}\nPlatform: ${navigator.platform || 'Desktop'}\nCPU Threads: ${cores} | Memory Tier: ${ram}\nDisplay: ${screen.width}x${screen.height} (${window.devicePixelRatio || 1}x)\nSecurity: 100% Sandboxed HTTPS · Zero Local Scripts`;
    }

    async function runSafeBrowserScreenCapture(outId) {
        const box = document.getElementById(outId || 'desktopOsQuickResult');
        if (!box) return;
        box.style.display = 'block';
        if (!navigator.mediaDevices || !navigator.mediaDevices.getDisplayMedia) {
            box.textContent = 'Browser screen capture is not supported in this browser.';
            return;
        }
        box.textContent = 'Choose the window or screen you want to capture...';
        try {
            const stream = await navigator.mediaDevices.getDisplayMedia({ video: { cursor: 'always' }, audio: false });
            const video = document.createElement('video');
            video.srcObject = stream;
            await video.play();
            const canvas = document.createElement('canvas');
            canvas.width = Math.min(1280, video.videoWidth || 1280);
            canvas.height = Math.round(canvas.width * ((video.videoHeight || 720) / (video.videoWidth || 1280)));
            const ctx = canvas.getContext('2d');
            ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
            stream.getTracks().forEach(t => t.stop());
            const dataUrl = canvas.toDataURL('image/png');
            box.innerHTML = `<div>Captured Safely via Browser Permission (${canvas.width}x${canvas.height} — zero local scripts)</div><img class="aura-os-shot-img" src="${dataUrl}" alt="Captured Screen">`;
        } catch (err) {
            box.textContent = 'Screen capture cancelled by user.';
        }
    }

    // Auto-open Desktop App Installer when arriving via Phone -> Laptop transfer link (?install=desktop)
    try {
        const params = new URLSearchParams(global.location.search || '');
        if (params.get('install') === 'desktop') {
            setTimeout(function () {
                if (typeof global.openAuraDesktopOsModal === 'function') global.openAuraDesktopOsModal();
            }, 900);
        }
    } catch (_) {}

    global.AuraV40 = {
        onAuthReady: onAuthReady,
        openOnboarding: openOnboarding,
        maybeOpenPreLoginOnboarding: maybeOpenPreLoginOnboarding,
        syncPreLoginDraftAfterAuth: syncPreLoginDraftAfterAuth,
        openTour: function () { openOnboarding(5); },
        closeOnboarding: closeOnboarding,
        obStep: obStep,
        pickObTheme: function (tid) { _v40ObSelectedTheme = tid; applyFullAppTheme(tid); renderOnboardingStep(); },
        pickObWall: function (wid) {
            _v40ObSelectedWall = wid;
            if (typeof global.applyCuratedWallpaper === 'function') global.applyCuratedWallpaper(wid);
            renderOnboardingStep();
        },
        applyTheme: applyFullAppTheme,
        openPluginsModal: openPluginsModal,
        closePluginsModal: closePluginsModal,
        setPluginCat: function (c) { _v40ActivePluginCategory = c; _v40EditingPluginId = null; renderPluginsUI(); },
        openPluginConfig: openPluginConfig,
        cancelPluginConfig: function () { _v40EditingPluginId = null; renderPluginsUI(); },
        submitPluginConnect: submitPluginConnect,
        saveCustomPlugin: saveCustomPlugin,
        runPlugin: runPlugin,
        unplug: unplug,
        openAdminChat: openAdminChat,
        closeAdminChat: closeAdminChat,
        prefillAdminChat: function (t) { const i = document.getElementById('v40AdminChatInput'); if (i) { i.value = t; i.focus(); } },
        sendAdminChat: sendAdminChat,
        saveKeyFromInput: saveKeyFromInput,
        openByokRequiredModal: openByokRequiredModal,
        installDesktopApp: installDesktopApp,
        copyLaptopInstallLink: copyLaptopInstallLink,
        shareLaptopInstallLink: shareLaptopInstallLink,
        runSafeDeviceInfo: runSafeDeviceInfo,
        runSafeBrowserScreenCapture: runSafeBrowserScreenCapture,
    };

    // Global alias so legacy/inline onclick buttons work cleanly
    global.openAdminSupportChat = openAdminChat;
    global.openUniversalPluginsHub = openPluginsModal;
})(window);
