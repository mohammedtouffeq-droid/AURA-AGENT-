/**
 * AURA v43 — Flagship Onboarding, Workspace Guide, Universal Plugins & Admin Chat
 * -------------------------------------------------------------------------------
 * Design Philosophy: Apple / Linear / OpenAI pure monochrome luxury.
 * - Full-viewport frosted glass onboarding triggered strictly AFTER Create Account.
 * - 1 question per screen with smooth slide-fade transitions, Enter-to-advance,
 *   live greeting preview, real 4K wallpaper thumbnails, and miniature live theme cards.
 * - Exact sequence: Create Account -> Q1..Q7 (Next, Next...) -> 60s AURA Intro Video
 *   -> Visual Workspace Guidelines Map -> Home Workspace (`Good morning, <Name>`).
 * - Zero personal details of Founder in public placeholders; zero decorative emojis.
 */
(function (global) {
    'use strict';

    const STYLE_ID = 'auraV43Styles';
    const ONBOARD_ID = 'auraV43Stage';
    const GUIDE_ID = 'auraV43GuideModal';
    const PLUGINS_ID = 'auraV40PluginsModal';
    const ADMIN_CHAT_ID = 'auraV40AdminChatModal';
    const BYOK_GATE_ID = 'auraV40ByokGateModal';

    let _v40Profile = null;
    let _v40Trial = null;
    let _v40TrialTicker = null;
    let _v40PluginsData = null;
    let _v40ActivePluginCategory = 'All';
    let _v40EditingPluginId = null;
    let _v40AdminChatTimer = null;

    // 7-step one-question-at-a-time onboarding + @username + Demo Video + Instagram-clean Profile + API Key Setup
    let _obMode = 'questions'; // 'username' | 'questions' | 'profile_setup' | 'apikey_setup'
    let _obStep = 1;
    let _obPlayVideoAfter = false;
    let _obDraft = {
        username: '',
        display_name: '',
        email: '',
        email_updates_opt_in: true,
        age: '',
        dob: '',
        bio: '',
        highlights: ['Code', 'Research', 'Security'],
        wallpaper: 'space_rot_01',
        theme: 'obsidian',
    };

    const HIGHLIGHT_OPTIONS = [
        { id: 'Code', label: 'Code', sub: 'Full-Stack & Systems' },
        { id: 'Research', label: 'Research', sub: 'Live Web Citations' },
        { id: 'Security', label: 'Security', sub: 'Red-Team Audits' },
        { id: 'Browser', label: 'Browser', sub: 'Autonomous Web' },
        { id: 'Automation', label: 'Automation', sub: 'Workflows & APIs' },
        { id: 'Agents', label: 'Agents', sub: 'Multi-Agent Runs' },
        { id: 'Design', label: 'Design', sub: 'UI & Architecture' },
        { id: 'Study', label: 'Study', sub: 'First-Principles' },
    ];

    const TOTAL_Q = 7;

    const THEMES_LIST = [
        { id: 'obsidian', name: 'Obsidian Black', desc: 'Signature deep monochrome dark', bg: '#09090b', side: '#111114', card: '#18181c', fg: '#f4f4f5' },
        { id: 'white', name: 'Alabaster White', desc: 'Crisp minimalist daylight mode', bg: '#f6f6f7', side: '#e9e9ec', card: '#ffffff', fg: '#111113' },
        { id: 'blue', name: 'Midnight Blue', desc: 'Deep twilight sapphire slate', bg: '#070e1a', side: '#0c1629', card: '#111e35', fg: '#e2e8f0' },
        { id: 'graphite', name: 'Graphite Slate', desc: 'Soft architectural carbon', bg: '#131417', side: '#1b1c21', card: '#22242a', fg: '#f4f4f5' },
        { id: 'emerald', name: 'Deep Forest', desc: 'Quiet botanical dark matte', bg: '#060f0b', side: '#0b1812', card: '#11221a', fg: '#ecfdf5' },
        { id: 'champagne', name: 'Warm Charcoal', desc: 'Editorial monochrome charcoal', bg: '#0e0d0c', side: '#161412', card: '#1f1c19', fg: '#f5f2eb' },
        { id: 'rose', name: 'Rose Pink', desc: 'Velvet rose editorial dark', bg: '#1a0b12', side: '#241019', card: '#2f1522', fg: '#fdf2f8' },
        { id: 'plum', name: 'Royal Plum', desc: 'Deep twilight violet matte', bg: '#140b1a', side: '#1c1026', card: '#261633', fg: '#faf5ff' },
        { id: 'indigo', name: 'Cyber Indigo', desc: 'Precision cobalt night', bg: '#090b1a', side: '#101329', card: '#171c3b', fg: '#eef2ff' },
        { id: 'sunset', name: 'Amber Sunset', desc: 'Warm copper & espresso', bg: '#180e08', side: '#24150c', card: '#301c10', fg: '#fff7ed' },
    ];

    const STARTER_WALLPAPERS = [
        { id: 'space_rot_01', name: 'NASA Rotating Earth', sub: '1080p Living Space · Default', img: 'https://images.unsplash.com/photo-1451187580459-43490279c0fa?auto=format&fit=crop&w=480&q=72' },
        { id: 'space_flm_02', name: 'Gargantua Black Hole', sub: 'Orbital Cosmos', img: 'https://images.unsplash.com/photo-1462331940025-496dfbfc7564?auto=format&fit=crop&w=480&q=72' },
        { id: 'obsidian', name: 'Pure Obsidian Matte', sub: 'Zero-Distraction Minimal', img: '' },
        { id: 'hacker_01', name: 'Binary Matrix Studio', sub: 'Live 0101 Code Rain', img: '/wp_hacker_blue.jpg' },
        { id: 'env_01', name: 'Giant Cliff Waterfall', sub: 'Live 60fps Cascade', img: 'https://images.unsplash.com/photo-1432405972618-c60b0225b8f9?auto=format&fit=crop&w=480&q=72' },
        { id: 'interior_01', name: 'Ambient Cockpit', sub: 'Minimal Dark Interior', img: 'https://images.unsplash.com/photo-1549317661-bd32c8ce0db2?auto=format&fit=crop&w=480&q=72' },
        { id: 'modcar_01', name: 'Midnight Stealth Drift', sub: 'Optional Automotive', img: 'https://images.unsplash.com/photo-1563826773-1e2b4b2cde42?auto=format&fit=crop&w=480&q=72' },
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

    function timeGreetingPrefix() {
        const h = new Date().getHours();
        if (h >= 5 && h < 12) return 'Good morning';
        if (h >= 12 && h < 17) return 'Good afternoon';
        if (h >= 21 || h < 5) return 'Good night';
        return 'Good evening';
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
/* ===== AURA v43 FULL-APP THEMES (PURE MONOCHROME CRAFT) ===== */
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
html[data-aura-theme="white"] .chat-container { background: #f6f6f7 !important; color: #111113 !important; }
html[data-aura-theme="white"] .sidebar { background: #ededef !important; border-right: 1px solid rgba(0,0,0,0.09) !important; color: #111113 !important; }
html[data-aura-theme="white"] .hero-title,
html[data-aura-theme="white"] .msg-bubble-agent,
html[data-aura-theme="white"] .sidebar-logo-text,
html[data-aura-theme="white"] .thread-title { color: #111113 !important; }
html[data-aura-theme="white"] .hero-subtitle,
html[data-aura-theme="white"] .dock-disclaimer { color: #52525b !important; }
html[data-aura-theme="white"] .input-box-shell,
html[data-aura-theme="white"] .msg-bubble-user,
html[data-aura-theme="white"] .sb-tool-chip,
html[data-aura-theme="white"] .composer-pill-btn,
html[data-aura-theme="white"] .aura-followup-chip,
html[data-aura-theme="white"] .v40-card,
html[data-aura-theme="white"] .v40-modal { background: #ffffff !important; color: #111113 !important; border-color: rgba(0,0,0,0.13) !important; }
html[data-aura-theme="white"] .input-textarea,
html[data-aura-theme="white"] .v40-input,
html[data-aura-theme="white"] .v40-select { color: #111113 !important; background: #f9f9fa !important; border-color: rgba(0,0,0,0.16) !important; }
html[data-aura-theme="white"] .v40-btn-pri { background: #111113 !important; color: #ffffff !important; border-color: #111113 !important; }
html[data-aura-theme="white"] .v40-btn-ghost { background: #f4f4f5 !important; color: #18181b !important; border-color: rgba(0,0,0,0.14) !important; }
html[data-aura-theme="white"] #auraWallpaperLayer,
html[data-aura-theme="white"] #auraWallpaperCanvas { opacity: 0.16 !important; }

/* ===== APPLE / LINEAR FULL-VIEWPORT 1-QUESTION ONBOARDING STAGE ===== */
@keyframes v43SlideIn {
    from { opacity: 0; transform: translateY(18px) scale(0.99); }
    to { opacity: 1; transform: translateY(0) scale(1); }
}
.v43-stage {
    display: none;
    position: fixed;
    inset: 0;
    z-index: 1350;
    background: radial-gradient(ellipse 80% 70% at 50% 25%, rgba(16, 16, 20, 0.72), rgba(5, 5, 7, 0.94) 85%);
    backdrop-filter: blur(26px) saturate(135%);
    -webkit-backdrop-filter: blur(26px) saturate(135%);
    color: #f4f4f5;
    color-scheme: dark;
    font-family: var(--font-ui, Inter, -apple-system, BlinkMacSystemFont, sans-serif);
    flex-direction: column;
    overflow-y: auto;
    transition: background 0.35s ease, backdrop-filter 0.35s ease;
}
.v43-stage.open { display: flex; }
.v43-stage.preview-wall {
    background: radial-gradient(ellipse 85% 75% at 50% 25%, rgba(10, 10, 14, 0.44), rgba(4, 4, 7, 0.72) 85%);
    backdrop-filter: blur(10px) saturate(125%);
    -webkit-backdrop-filter: blur(10px) saturate(125%);
}
html[data-aura-theme="white"] .v43-stage {
    background: radial-gradient(ellipse 80% 70% at 50% 25%, rgba(248, 248, 250, 0.88), rgba(238, 238, 242, 0.96) 85%);
    color: #111113;
    color-scheme: light;
}
.v43-progress-track {
    position: fixed;
    top: 0;
    left: 0;
    right: 0;
    height: 2px;
    background: rgba(255, 255, 255, 0.08);
    z-index: 10;
}
html[data-aura-theme="white"] .v43-progress-track { background: rgba(0, 0, 0, 0.08); }
.v43-progress-fill {
    height: 100%;
    width: 14%;
    background: #ffffff;
    transition: width 0.45s cubic-bezier(0.16, 1, 0.3, 1);
}
html[data-aura-theme="white"] .v43-progress-fill { background: #111113; }
.v43-topbar {
    width: 100%;
    max-width: 820px;
    margin: 0 auto;
    padding: 26px 28px 0;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
}
.v43-brand-mark {
    display: inline-flex;
    align-items: center;
    gap: 9px;
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    opacity: 0.92;
}
.v43-step-counter {
    font-family: var(--font-code, monospace);
    font-size: 11.5px;
    letter-spacing: 0.08em;
    opacity: 0.56;
}
.v43-center {
    flex: 1;
    width: 100%;
    max-width: 680px;
    margin: 0 auto;
    padding: 36px 28px 44px;
    display: flex;
    flex-direction: column;
    justify-content: center;
    animation: v43SlideIn 0.36s cubic-bezier(0.16, 1, 0.3, 1);
}
.v43-center.wide { max-width: 860px; }
.v43-eyebrow {
    font-family: var(--font-code, monospace);
    font-size: 11px;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    opacity: 0.52;
    margin-bottom: 12px;
}
.v43-q-title {
    font-size: clamp(28px, 4.4vw, 40px);
    font-weight: 700;
    letter-spacing: -0.035em;
    line-height: 1.14;
    margin: 0 0 12px;
}
.v43-q-sub {
    font-size: 15px;
    line-height: 1.58;
    opacity: 0.66;
    margin: 0 0 30px;
    max-width: 560px;
}
.v43-big-input {
    width: 100%;
    height: 58px;
    padding: 0 20px;
    border-radius: 14px;
    border: 1px solid rgba(255, 255, 255, 0.16);
    background: rgba(255, 255, 255, 0.04);
    color: inherit;
    font-size: 18px;
    font-weight: 500;
    letter-spacing: -0.01em;
    outline: none;
    box-sizing: border-box;
    transition: border-color 0.2s, background 0.2s, box-shadow 0.2s;
}
.v43-big-input:focus {
    border-color: rgba(255, 255, 255, 0.55);
    background: rgba(255, 255, 255, 0.07);
    box-shadow: 0 0 0 4px rgba(255, 255, 255, 0.07);
}
html[data-aura-theme="white"] .v43-big-input {
    border-color: rgba(0, 0, 0, 0.18);
    background: #ffffff;
}
html[data-aura-theme="white"] .v43-big-input:focus {
    border-color: #111113;
    box-shadow: 0 0 0 4px rgba(0, 0, 0, 0.06);
}
.v43-live-preview {
    margin-top: 14px;
    font-size: 13.5px;
    opacity: 0.72;
    min-height: 20px;
    letter-spacing: -0.01em;
}
.v43-error {
    margin-top: 12px;
    font-size: 12.5px;
    font-family: var(--font-code, monospace);
    opacity: 0.9;
    min-height: 18px;
}
.v43-wp-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(185px, 1fr));
    gap: 12px;
}
.v43-wp-tile {
    position: relative;
    height: 124px;
    border-radius: 14px;
    overflow: hidden;
    border: 1px solid rgba(255, 255, 255, 0.14);
    background: #0d0d10;
    cursor: pointer;
    text-align: left;
    padding: 0;
    transition: transform 0.2s cubic-bezier(0.16, 1, 0.3, 1), border-color 0.2s, box-shadow 0.2s;
}
.v43-wp-tile:hover { transform: translateY(-2px); border-color: rgba(255, 255, 255, 0.42); }
.v43-wp-tile.selected { border: 2px solid #ffffff; box-shadow: 0 12px 32px rgba(0, 0, 0, 0.45); }
.v43-wp-tile img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; opacity: 0.72; transition: opacity 0.2s, transform 0.35s; }
.v43-wp-tile:hover img { opacity: 0.88; transform: scale(1.04); }
.v43-wp-tile-scrim {
    position: absolute;
    inset: 0;
    background: linear-gradient(180deg, rgba(0,0,0,0.08) 10%, rgba(0,0,0,0.84) 100%);
    display: flex;
    flex-direction: column;
    justify-content: flex-end;
    padding: 11px 12px;
    color: #ffffff;
}
.v43-theme-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(210px, 1fr));
    gap: 12px;
}
.v43-theme-card {
    border-radius: 14px;
    border: 1px solid rgba(255, 255, 255, 0.14);
    background: rgba(255, 255, 255, 0.03);
    padding: 12px;
    cursor: pointer;
    text-align: left;
    color: inherit;
    display: flex;
    flex-direction: column;
    gap: 10px;
    transition: transform 0.18s, border-color 0.18s, background 0.18s;
}
.v43-theme-card:hover { transform: translateY(-2px); border-color: rgba(255, 255, 255, 0.38); }
.v43-theme-card.selected { border: 2px solid currentColor; background: rgba(255, 255, 255, 0.07); }
html[data-aura-theme="white"] .v43-theme-card { border-color: rgba(0,0,0,0.14); background: #ffffff; }
.v43-theme-mini {
    height: 62px;
    border-radius: 9px;
    border: 1px solid rgba(128, 128, 128, 0.24);
    display: flex;
    overflow: hidden;
}
.v43-key-panel {
    border-radius: 16px;
    border: 1px solid rgba(255, 255, 255, 0.14);
    background: rgba(255, 255, 255, 0.03);
    padding: 20px 22px;
    display: flex;
    flex-direction: column;
    gap: 14px;
}
html[data-aura-theme="white"] .v43-key-panel { border-color: rgba(0,0,0,0.12); background: #ffffff; }
.v43-nav-bar {
    margin-top: 32px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
}
.v43-btn-next {
    height: 46px;
    padding: 0 26px;
    border-radius: 999px;
    border: 1px solid #ffffff;
    background: #ffffff;
    color: #09090b;
    font-size: 14px;
    font-weight: 700;
    letter-spacing: -0.01em;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    gap: 8px;
    transition: transform 0.15s, opacity 0.15s;
}
.v43-btn-next:hover { opacity: 0.92; transform: translateY(-1px); }
html[data-aura-theme="white"] .v43-btn-next { background: #111113; color: #ffffff; border-color: #111113; }
.v43-btn-back {
    height: 44px;
    padding: 0 18px;
    border-radius: 999px;
    border: 1px solid rgba(255, 255, 255, 0.16);
    background: transparent;
    color: inherit;
    font-size: 13.5px;
    font-weight: 600;
    cursor: pointer;
    opacity: 0.8;
    transition: opacity 0.15s, background 0.15s;
}
.v43-btn-back:hover { opacity: 1; background: rgba(255, 255, 255, 0.06); }
html[data-aura-theme="white"] .v43-btn-back { border-color: rgba(0,0,0,0.18); }

/* ===== INTERACTIVE WORKSPACE GUIDELINES & SHARED MODALS ===== */
.v40-backdrop {
    display: none;
    position: fixed;
    inset: 0;
    background: rgba(5, 5, 7, 0.82);
    backdrop-filter: blur(18px);
    -webkit-backdrop-filter: blur(18px);
    z-index: 1320;
    align-items: center;
    justify-content: center;
    padding: 18px;
}
.v40-backdrop.open { display: flex; }
.v40-modal {
    width: min(820px, 96vw);
    max-height: 90vh;
    background: #0b0b0e;
    color: #f4f4f5;
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 20px;
    box-shadow: 0 36px 110px rgba(0, 0, 0, 0.85);
    display: flex;
    flex-direction: column;
    overflow: hidden;
    font-family: var(--font-ui, Inter, system-ui, sans-serif);
}
.v40-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
    padding: 20px 24px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.08);
}
.v40-title { font-size: 16.5px; font-weight: 700; letter-spacing: -0.02em; }
.v40-sub { font-size: 12.5px; opacity: 0.64; margin-top: 3px; }
.v40-body { padding: 20px 24px 24px; overflow-y: auto; display: flex; flex-direction: column; gap: 16px; }
.v40-grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 12px; }
.v40-card {
    background: rgba(255, 255, 255, 0.025);
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 14px;
    padding: 15px 16px;
    display: flex;
    flex-direction: column;
    gap: 8px;
    transition: border-color 0.18s, background 0.18s;
}
.v40-card:hover { border-color: rgba(255, 255, 255, 0.2); }
.v40-lbl { display: block; font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.07em; opacity: 0.64; margin-bottom: 6px; }
.v40-input, .v40-select {
    width: 100%;
    height: 38px;
    padding: 0 12px;
    border-radius: 10px;
    border: 1px solid rgba(255, 255, 255, 0.14);
    background: rgba(255, 255, 255, 0.04);
    color: #f4f4f5;
    font-size: 13px;
    box-sizing: border-box;
}
.v40-btn-pri, .v40-btn-ghost {
    height: 37px;
    padding: 0 16px;
    border-radius: 999px;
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
.v40-btn-pri { background: #f4f4f5; color: #09090b; border: 1px solid #f4f4f5; }
.v40-btn-pri:hover { opacity: 0.9; }
.v40-btn-ghost { background: rgba(255, 255, 255, 0.05); color: #e4e4e7; border: 1px solid rgba(255, 255, 255, 0.14); }
.v40-btn-ghost:hover { background: rgba(255, 255, 255, 0.1); }
.v40-badge {
    display: inline-flex;
    align-items: center;
    padding: 3px 9px;
    border-radius: 999px;
    font-size: 10.5px;
    font-weight: 600;
    font-family: var(--font-code, monospace);
    border: 1px solid rgba(255, 255, 255, 0.16);
    background: rgba(255, 255, 255, 0.05);
}
.v40-badge.live { border-color: rgba(255, 255, 255, 0.55); background: rgba(255, 255, 255, 0.14); }
.v40-tabs { display: flex; gap: 6px; flex-wrap: wrap; }
.v40-tab {
    padding: 6px 13px;
    border-radius: 999px;
    border: 1px solid rgba(255, 255, 255, 0.12);
    background: transparent;
    color: inherit;
    opacity: 0.72;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
}
.v40-tab.active { opacity: 1; background: rgba(255, 255, 255, 0.12); border-color: rgba(255, 255, 255, 0.36); }
.v40-out {
    font-family: var(--font-code, monospace);
    font-size: 11.5px;
    padding: 12px 14px;
    border-radius: 12px;
    border: 1px solid rgba(255, 255, 255, 0.12);
    background: rgba(0, 0, 0, 0.5);
    white-space: pre-wrap;
    word-break: break-word;
    max-height: 220px;
    overflow: auto;
}
.v40-chat-feed {
    display: flex;
    flex-direction: column;
    gap: 9px;
    min-height: 270px;
    max-height: 370px;
    overflow-y: auto;
    padding: 14px;
    border-radius: 14px;
    border: 1px solid rgba(255, 255, 255, 0.1);
    background: rgba(255, 255, 255, 0.02);
}
.v40-chat-bubble {
    max-width: 82%;
    padding: 10px 14px;
    border-radius: 14px;
    font-size: 13px;
    line-height: 1.5;
    border: 1px solid rgba(255, 255, 255, 0.12);
    word-break: break-word;
}
.v40-chat-bubble.me { align-self: flex-end; background: rgba(255, 255, 255, 0.12); }
.v40-chat-bubble.admin { align-self: flex-start; background: rgba(255, 255, 255, 0.04); }
.v40-chat-meta { font-size: 10px; opacity: 0.58; margin-top: 5px; font-family: var(--font-code, monospace); }
`;
        document.head.appendChild(st);
    }

    function applyFullAppTheme(themeId, persistToServer) {
        if (!themeId) return;
        let resolvedId = String(themeId).trim().toLowerCase();
        if (global.AuraThemeEngine && typeof global.AuraThemeEngine.apply === 'function') {
            const applied = global.AuraThemeEngine.apply(themeId, true);
            if (applied && applied.id) resolvedId = applied.id;
        } else {
            const t = THEMES_LIST.find(x => x.id === resolvedId) || THEMES_LIST[0];
            resolvedId = t.id;
            const root = document.documentElement;
            root.setAttribute('data-aura-theme', resolvedId);
            root.style.setProperty('--bg-primary', t.bg);
            root.style.setProperty('--bg-app', t.bg);
            root.style.setProperty('--bg-sidebar', t.side);
            root.style.setProperty('--bg-card', t.card);
            root.style.setProperty('--text-primary', t.fg);
            if (document.body) {
                document.body.style.backgroundColor = t.bg;
                document.body.style.color = t.fg;
            }
            try {
                localStorage.setItem('aura_v40_theme', resolvedId);
                localStorage.setItem('aura_theme_preset', resolvedId);
            } catch (_) {}
        }
        if (typeof global.syncThemeSwatchHighlight === 'function') {
            global.syncThemeSwatchHighlight(resolvedId);
        }
        if (persistToServer === true && global.currentUser && !global.currentUser.isGuest) {
            if (_v40Profile) _v40Profile.theme = resolvedId;
            if (_obDraft) _obDraft.theme = resolvedId;
            apiCall('/api/user/profile', 'POST', { theme: resolvedId }).catch(() => {});
        }
    }

    function syncSidebarProfileAvatar(prof) {
        const p = prof || _v40Profile || {};
        const avEl = document.getElementById('userAvatar');
        const nameEl = document.getElementById('userName');
        const fallbackName = (global.currentUser && (global.currentUser.display_name || global.currentUser.username)) || 'User';
        const displayName = (p.display_name && String(p.display_name).trim()) || fallbackName;
        if (nameEl && displayName) nameEl.textContent = displayName;
        if (!avEl) return;
        const avUrl = String(p.avatar_url || '').trim();
        const safeImg = avUrl && (avUrl.startsWith('data:image/') || avUrl === '/founder_ahmed.jpg');
        const bg = String(p.avatar_bg || '').trim();
        if (safeImg) {
            avEl.textContent = '';
            avEl.style.padding = '0';
            avEl.style.overflow = 'hidden';
            avEl.style.background = bg || '#1a2030';
            const img = document.createElement('img');
            img.src = avUrl;
            img.alt = displayName;
            img.style.cssText = 'width:100%;height:100%;object-fit:cover;border-radius:50%;display:block;';
            avEl.appendChild(img);
        } else if (p.avatar_emoji && String(p.avatar_emoji).trim()) {
            avEl.style.padding = '';
            avEl.style.overflow = '';
            avEl.style.background = bg || '#1a2030';
            avEl.textContent = String(p.avatar_emoji).trim().slice(0, 4);
        } else {
            avEl.style.padding = '';
            avEl.style.overflow = '';
            if (bg) avEl.style.background = bg;
            avEl.textContent = (displayName[0] || 'U').toUpperCase();
        }
    }

    // -----------------------------------------------------------------------
    // 1. FULL-VIEWPORT 1-QUESTION-PER-SCREEN NEW-MEMBER ONBOARDING (Q1..Q7)
    // -----------------------------------------------------------------------
    function ensureStage() {
        if (document.getElementById(ONBOARD_ID)) return;
        const el = document.createElement('div');
        el.id = ONBOARD_ID;
        el.className = 'v43-stage';
        el.setAttribute('role', 'dialog');
        el.setAttribute('aria-label', 'AURA New Member Onboarding');
        el.innerHTML =
            `<div class="v43-progress-track"><div class="v43-progress-fill" id="v43ProgFill"></div></div>` +
            `<div class="v43-topbar">` +
                `<div class="v43-brand-mark">` +
                    `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1"><polygon points="12 2 20 7 20 17 12 22 4 17 4 7 12 2"/><circle cx="12" cy="12" r="3"/></svg>` +
                    `<span>AURA BY LIBERTY</span>` +
                `</div>` +
                `<div style="display:flex;align-items:center;gap:14px;">` +
                    `<span class="v43-step-counter" id="v43StepCounter">01 / 07</span>` +
                    `<button type="button" class="v43-btn-back" style="height:32px;padding:0 13px;font-size:11.5px;" onclick="AuraV40.finishOnboarding(true)">Skip</button>` +
                `</div>` +
            `</div>` +
            `<div id="v43Center" class="v43-center"></div>`;
        document.body.appendChild(el);
    }

    function renderQuestion() {
        const fill = document.getElementById('v43ProgFill');
        const counter = document.getElementById('v43StepCounter');
        const center = document.getElementById('v43Center');
        if (!center) return;

        center.style.animation = 'none';
        void center.offsetWidth;
        center.style.animation = 'v43SlideIn 0.34s cubic-bezier(0.16, 1, 0.3, 1)';
        const stageEl = document.getElementById(ONBOARD_ID);

        if (_obMode === 'username') {
            if (fill) fill.style.width = '8%';
            if (counter) counter.textContent = 'HANDLE · @USERNAME';
            center.classList.remove('wide');
            if (stageEl) stageEl.classList.remove('preview-wall');
            const suggested = (_obDraft.username || '').replace(/^@+/, '');
            center.innerHTML =
                `<div class="v43-eyebrow">Account Handle · Step 00</div>` +
                `<h1 class="v43-q-title">Create your @username</h1>` +
                `<p class="v43-q-sub">Choose a unique handle for your isolated AURA profile and workspace vault.</p>` +
                `<div style="position:relative;display:flex;align-items:center;">` +
                    `<span style="position:absolute;left:18px;font-size:19px;font-weight:600;opacity:0.55;font-family:var(--font-code,monospace);">@</span>` +
                    `<input id="v43UsernameInput" class="v43-big-input" type="text" maxlength="32" autocomplete="off" spellcheck="false" autocapitalize="none" placeholder="your_handle" value="${esc(suggested)}" style="padding-left:42px;font-family:var(--font-code,monospace);" onkeydown="if(event.key==='Enter'){event.preventDefault();AuraV40.submitGoogleUsername();}">` +
                `</div>` +
                `<div class="v43-live-preview">3–32 characters: lowercase letters, numbers, underscores, dots, or hyphens.</div>` +
                `<div id="v43QErr" class="v43-error"></div>` +
                `<div class="v43-nav-bar">` +
                    `<span></span>` +
                    `<button type="button" class="v43-btn-next" id="v43SaveUnameBtn" onclick="AuraV40.submitGoogleUsername()">Claim @username &amp; Continue →</button>` +
                `</div>`;
            const uInp = document.getElementById('v43UsernameInput');
            if (uInp) setTimeout(() => uInp.focus(), 60);
            return;
        }

        if (_obMode === 'profile_setup') {
            if (fill) fill.style.width = '88%';
            if (counter) counter.textContent = 'PROFILE · SOCIAL & THEMES';
            center.classList.add('wide');
            if (stageEl) stageEl.classList.remove('preview-wall');
            const handle = ((global.currentUser && global.currentUser.username) || _obDraft.username || 'member').replace(/^@+/, '');
            const disp = _obDraft.display_name || (global.currentUser && global.currentUser.display_name) || handle;
            const initial = (disp[0] || 'A').toUpperCase();
            const selHl = Array.isArray(_obDraft.highlights) ? _obDraft.highlights : [];
            const banners = [
                { id: 'obsidian', name: 'Obsidian', css: 'linear-gradient(120deg,#0f172a,#1e293b)' },
                { id: 'midnight', name: 'Midnight', css: 'linear-gradient(120deg,#0b132b,#1c2541)' },
                { id: 'forest', name: 'Forest', css: 'linear-gradient(120deg,#071a14,#13382c)' },
                { id: 'charcoal', name: 'Charcoal', css: 'linear-gradient(120deg,#18181b,#27272a)' }
            ];
            const activeBanner = banners.find(b => b.id === (_obDraft.banner || 'obsidian')) || banners[0];
            const socials = _obDraft.socials || {};
            const avatarBg = _obDraft.avatar_bg || '#1a2030';
            const avatarEmoji = _obDraft.avatar_emoji || '';
            const avatarUrl = _obDraft.avatar_url || '';
            const avatarInner = avatarUrl
                ? `<img src="${esc(avatarUrl)}" alt="Avatar" style="width:100%;height:100%;object-fit:cover;border-radius:50%;">`
                : esc(avatarEmoji || initial);
            const emojiChoices = ['', String.fromCodePoint(0x1F680), '\u26A1', String.fromCodePoint(0x1F9E0), String.fromCodePoint(0x1F3A8), String.fromCodePoint(0x1F6E1), String.fromCodePoint(0x1F338), String.fromCodePoint(0x1F525), String.fromCodePoint(0x1F48E)];
            const bgChoices = ['#1a2030', '#ec4899', '#4f8cff', '#10b981', '#f59e0b', '#8b5cf6'];
            center.innerHTML =
                `<div class="v43-eyebrow">Full Builder Profile · Photo, Emojis, Social Links &amp; Themes</div>` +
                `<h1 class="v43-q-title">Your AURA Identity</h1>` +
                `<p class="v43-q-sub">Upload your photo or pick an optional emoji + background color, add social links, and set your workspace theme.</p>` +
                `<div class="v43-key-panel" style="gap:16px;padding:0;overflow:hidden;">` +
                    `<div style="height:86px;background:${activeBanner.css};position:relative;display:flex;align-items:flex-end;justify-content:flex-end;padding:10px 14px;gap:6px;">` +
                        banners.map(b => `<button type="button" onclick="AuraV40.setProfileField('banner','${b.id}',true)" style="padding:3px 9px;font-size:10px;border-radius:999px;border:1px solid rgba(255,255,255,0.28);background:${(_obDraft.banner || 'obsidian') === b.id ? 'rgba(255,255,255,0.22)' : 'rgba(0,0,0,0.35)'};color:#fff;cursor:pointer;">${esc(b.name)}</button>`).join('') +
                    `</div>` +
                    `<div style="padding:0 18px 18px;margin-top:-36px;display:flex;flex-direction:column;gap:15px;">` +
                        `<div style="display:flex;align-items:flex-end;gap:14px;flex-wrap:wrap;">` +
                            `<div style="width:74px;height:74px;border-radius:50%;border:3px solid #0e1118;background:${esc(avatarBg)};color:#fff;display:flex;align-items:center;justify-content:center;font-size:28px;font-weight:700;flex-shrink:0;overflow:hidden;">${avatarInner}</div>` +
                            `<div style="flex:1;min-width:200px;padding-top:24px;">` +
                                `<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">` +
                                    `<strong style="font-size:19px;letter-spacing:-0.02em;">${esc(disp)}</strong>` +
                                    `<span class="v40-badge">@${esc(handle)}</span>` +
                                    `<span class="v40-badge live">3-DAY FREE TRIAL</span>` +
                                `</div>` +
                                `<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-top:8px;">` +
                                    `<input type="file" id="v43AvatarFile" accept="image/*" style="display:none;" onchange="AuraV40.handleAvatarUpload(this)">` +
                                    `<button type="button" class="v40-btn-ghost" style="padding:4px 10px;font-size:11px;" onclick="document.getElementById('v43AvatarFile').click()">Upload Photo</button>` +
                                    (avatarUrl ? `<button type="button" class="v40-btn-ghost" style="padding:4px 10px;font-size:11px;" onclick="AuraV40.setProfileField('avatar_url','',true)">Remove Photo</button>` : '') +
                                    emojiChoices.map(em => `<button type="button" onclick="AuraV40.setProfileField('avatar_emoji','${em}',true)" style="padding:2px 6px;font-size:13px;border-radius:6px;border:${avatarEmoji === em ? '1.5px solid currentColor' : '1px solid rgba(128,128,128,0.22)'};background:transparent;color:inherit;cursor:pointer;">${em || 'Aa'}</button>`).join('') +
                                    bgChoices.map(bgc => `<button type="button" onclick="AuraV40.setProfileField('avatar_bg','${bgc}',true)" style="width:18px;height:18px;border-radius:50%;background:${bgc};border:${avatarBg === bgc ? '2px solid #fff' : '1px solid rgba(255,255,255,0.25)'};cursor:pointer;"></button>`).join('') +
                                `</div>` +
                            `</div>` +
                        `</div>` +
                        `<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px;">` +
                            `<div><label class="v40-lbl">Headline / Role (LinkedIn Style)</label><input id="v43ProfileHeadlineInput" class="v40-input" type="text" maxlength="90" placeholder="e.g. AI Founder &amp; Full-Stack Builder" value="${esc(_obDraft.headline || '')}" oninput="AuraV40.setProfileField('headline',this.value)"></div>` +
                            `<div><label class="v40-lbl">Location</label><input id="v43ProfileLocationInput" class="v40-input" type="text" maxlength="60" placeholder="e.g. Hyderabad, India" value="${esc(_obDraft.location || '')}" oninput="AuraV40.setProfileField('location',this.value)"></div>` +
                        `</div>` +
                        `<div>` +
                            `<label class="v40-lbl">Bio (Instagram / X Style)</label>` +
                            `<input id="v43ProfileBioInput" class="v40-input" type="text" maxlength="160" placeholder="Building autonomous systems, shipping fast, learning every day." value="${esc(_obDraft.bio || '')}" oninput="AuraV40.setDraftBio(this.value)">` +
                        `</div>` +
                        `<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:10px;">` +
                            `<div><label class="v40-lbl">GitHub URL / Handle</label><input id="v43SocGithub" class="v40-input" type="text" maxlength="120" placeholder="github.com/username" value="${esc(socials.github || '')}" oninput="AuraV40.setSocialField('github',this.value)"></div>` +
                            `<div><label class="v40-lbl">Website / Portfolio</label><input id="v43SocWeb" class="v40-input" type="text" maxlength="120" placeholder="https://your-site.com" value="${esc(socials.website || '')}" oninput="AuraV40.setSocialField('website',this.value)"></div>` +
                            `<div><label class="v40-lbl">X (Twitter) / Instagram</label><input id="v43SocX" class="v40-input" type="text" maxlength="80" placeholder="@handle" value="${esc(socials.x || '')}" oninput="AuraV40.setSocialField('x',this.value)"></div>` +
                            `<div><label class="v40-lbl">LinkedIn Profile</label><input id="v43SocLinkedin" class="v40-input" type="text" maxlength="120" placeholder="linkedin.com/in/username" value="${esc(socials.linkedin || '')}" oninput="AuraV40.setSocialField('linkedin',this.value)"></div>` +
                        `</div>` +
                        `<div>` +
                            `<label class="v40-lbl">Focus Highlights (Pick up to 4)</label>` +
                            `<div style="display:flex;gap:10px;flex-wrap:wrap;">` +
                                HIGHLIGHT_OPTIONS.map(h => {
                                    const on = selHl.includes(h.id);
                                    return `<button type="button" onclick="AuraV40.toggleHighlight('${h.id}')" style="display:flex;flex-direction:column;align-items:center;gap:5px;padding:9px 12px;border-radius:14px;border:${on ? '1.5px solid currentColor' : '1px solid rgba(128,128,128,0.22)'};background:${on ? 'rgba(128,128,128,0.14)' : 'transparent'};color:inherit;cursor:pointer;min-width:82px;transition:all 0.16s;">` +
                                        `<span style="width:30px;height:30px;border-radius:50%;border:1px solid rgba(128,128,128,0.35);display:inline-flex;align-items:center;justify-content:center;font-size:11px;font-weight:700;font-family:var(--font-code,monospace);">${esc(h.label.slice(0,2).toUpperCase())}</span>` +
                                        `<span style="font-size:12px;font-weight:600;">${esc(h.label)}</span>` +
                                    `</button>`;
                                }).join('') +
                            `</div>` +
                        `</div>` +
                        `<div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px;">` +
                            `<div>` +
                                `<label class="v40-lbl">Active Theme</label>` +
                                `<div style="display:flex;gap:8px;flex-wrap:wrap;">` +
                                    THEMES_LIST.map(t => (
                                        `<button type="button" class="v40-tab ${_obDraft.theme === t.id ? 'active' : ''}" onclick="AuraV40.pickObTheme('${t.id}')">` +
                                            `<span style="display:inline-block;width:9px;height:9px;border-radius:50%;background:${t.bg};border:1px solid rgba(128,128,128,0.5);margin-right:6px;vertical-align:middle;"></span>` +
                                            `${esc(t.name)}` +
                                        `</button>`
                                    )).join('') +
                                `</div>` +
                                `<div style="margin-top:10px;display:flex;align-items:center;gap:8px;flex-wrap:wrap;">` +
                                    `<input type="file" id="v43CustomWpFile" accept="image/*,video/*" style="display:none;" onchange="AuraV40.uploadCustomWallpaper(this)">` +
                                    `<button type="button" class="v40-btn-ghost" style="padding:5px 12px;font-size:11.5px;" onclick="document.getElementById('v43CustomWpFile').click()">Upload Custom Wallpaper (Image / Video)</button>` +
                                `</div>` +
                            `</div>` +
                            `<label style="display:flex;align-items:center;gap:8px;font-size:12px;cursor:pointer;">` +
                                `<input type="checkbox" ${_obDraft.public_card !== false ? 'checked' : ''} onchange="AuraV40.setProfileField('public_card',this.checked)"> Show Builder Card on Public Links` +
                            `</label>` +
                        `</div>` +
                    `</div>` +
                `</div>` +
                `<div id="v43QErr" class="v43-error"></div>` +
                `<div class="v43-nav-bar">` +
                    `<button type="button" class="v43-btn-back" onclick="AuraV40.backToQuestionsFromProfile()">← Back</button>` +
                    `<button type="button" class="v43-btn-next" onclick="AuraV40.saveProfileAndGoApiKey()">Save Profile &amp; API Key Setup →</button>` +
                `</div>`;
            return;
        }

        if (_obMode === 'apikey_setup') {
            if (fill) fill.style.width = '100%';
            if (counter) counter.textContent = 'FINAL · API KEY VAULT';
            center.classList.remove('wide');
            if (stageEl) stageEl.classList.remove('preview-wall');
            center.innerHTML =
                `<div class="v43-eyebrow">Final Step · 3-Day Free Trial &amp; Personal Key Vault</div>` +
                `<h1 class="v43-q-title">Connect your personal API key</h1>` +
                `<p class="v43-q-sub">Every new account includes a <strong>3-day (72-hour) free trial</strong>. After 3 days, chat locks until you attach your own free Gemini, Groq, or OpenRouter key — once attached, 100% of your requests run strictly on your own isolated key.</p>` +
                `<div class="v43-key-panel">` +
                    `<div style="font-size:13px;line-height:1.65;opacity:0.88;">` +
                        `<strong>1.</strong> Open a free official provider link below ($0 free tier, no credit card).<br>` +
                        `<strong>2.</strong> Click <strong>Create API Key</strong> and paste it below.<br>` +
                        `<strong>3.</strong> Encrypted per-account — shared server keys deactivate 100% for your account the moment your key is attached.` +
                    `</div>` +
                    `<div style="display:flex;gap:10px;flex-wrap:wrap;">` +
                        `<a href="https://aistudio.google.com/app/apikey" target="_blank" rel="noopener noreferrer" class="v40-btn-pri">Get Free Gemini Key ↗</a>` +
                        `<a href="https://console.groq.com/keys" target="_blank" rel="noopener noreferrer" class="v40-btn-ghost">Get Free Groq Key ↗</a>` +
                        `<a href="https://openrouter.ai/keys" target="_blank" rel="noopener noreferrer" class="v40-btn-ghost">OpenRouter Key ↗</a>` +
                    `</div>` +
                    `<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:4px;">` +
                        `<input id="v43ObKeyInput" class="v43-big-input" type="password" autocomplete="off" placeholder="Optional now: paste AIza..., gsk_..., or sk-or-..." style="height:46px;font-size:14px;flex:1;min-width:220px;">` +
                        `<button type="button" class="v40-btn-pri" style="height:46px;padding:0 20px;" onclick="AuraV40.saveKeyFromInput('v43ObKeyInput','v43ObKeyNote')">Encrypt &amp; Attach</button>` +
                    `</div>` +
                    `<div id="v43ObKeyNote" style="font-size:12px;font-family:var(--font-code,monospace);opacity:0.76;min-height:16px;">Or start your 3-day (72h) free trial now and add your key anytime from the sidebar countdown card.</div>` +
                `</div>` +
                `<div class="v43-nav-bar">` +
                    `<button type="button" class="v43-btn-back" onclick="AuraV40.openProfileThemesSetup()">← Profile</button>` +
                    `<button type="button" class="v43-btn-next" onclick="AuraV40.completeFinalOnboarding()">Enter AURA Workspace →</button>` +
                `</div>`;
            return;
        }

        if (fill) fill.style.width = `${Math.round((_obStep / TOTAL_Q) * 76)}%`;
        if (counter) counter.textContent = `${String(_obStep).padStart(2, '0')} / 0${TOTAL_Q}`;
        center.classList.toggle('wide', _obStep === 6 || _obStep === 7);
        if (stageEl) stageEl.classList.toggle('preview-wall', _obStep === 6);

        const navHtml = (nextLabel) => (
            `<div class="v43-nav-bar">` +
                `<button type="button" class="v43-btn-back" style="visibility:${_obStep > 1 ? 'visible' : 'hidden'};" onclick="AuraV40.obStep(-1)">← Back</button>` +
                `<button type="button" class="v43-btn-next" id="v43NextBtn" onclick="AuraV40.obStep(1)">${esc(nextLabel || 'Next →')}</button>` +
            `</div>`
        );

        if (_obStep === 1) {
            const gPrefix = timeGreetingPrefix();
            const curName = _obDraft.display_name || '';
            center.innerHTML =
                `<div class="v43-eyebrow">Question 01 · Identity</div>` +
                `<h1 class="v43-q-title">What should AURA call you?</h1>` +
                `<p class="v43-q-sub">Your name personalizes your home workspace greeting every day.</p>` +
                `<input id="v43QInput" class="v43-big-input" type="text" maxlength="48" autocomplete="name" placeholder="Enter your full name" value="${esc(curName)}" oninput="AuraV40.onNameType(this.value)" onkeydown="if(event.key==='Enter'){event.preventDefault();AuraV40.obStep(1);}">` +
                `<div id="v43NamePreview" class="v43-live-preview">${curName ? (gPrefix + ', ' + esc(curName)) : (gPrefix + ' — preview updates as you type')}</div>` +
                `<div id="v43QErr" class="v43-error"></div>` +
                navHtml('Next →');
        } else if (_obStep === 2) {
            center.innerHTML =
                `<div class="v43-eyebrow">Question 02 · Updates &amp; Briefings</div>` +
                `<h1 class="v43-q-title">What is your email address?</h1>` +
                `<p class="v43-q-sub">Used for AURA live updates, new plugin launches, and optional daily intelligence alerts.</p>` +
                `<input id="v43QInput" class="v43-big-input" type="email" maxlength="120" autocomplete="email" placeholder="you@example.com" value="${esc(_obDraft.email || '')}" onkeydown="if(event.key==='Enter'){event.preventDefault();AuraV40.obStep(1);}">` +
                `<label style="display:flex;align-items:center;gap:10px;margin-top:16px;font-size:13px;opacity:0.82;cursor:pointer;">` +
                    `<input id="v43EmailOpt" type="checkbox" ${_obDraft.email_updates_opt_in !== false ? 'checked' : ''} style="width:16px;height:16px;accent-color:#ffffff;">` +
                    `<span>Send me AURA updates &amp; automated briefings by email</span>` +
                `</label>` +
                `<div id="v43QErr" class="v43-error"></div>` +
                navHtml('Next →');
        } else if (_obStep === 3) {
            center.innerHTML =
                `<div class="v43-eyebrow">Question 03 · Personalization</div>` +
                `<h1 class="v43-q-title">How old are you?</h1>` +
                `<p class="v43-q-sub">Helps AURA tailor explanations, study guides, and engineering depth cleanly to you.</p>` +
                `<input id="v43QInput" class="v43-big-input" type="number" min="7" max="120" placeholder="Enter your age" value="${esc(_obDraft.age || '')}" onkeydown="if(event.key==='Enter'){event.preventDefault();AuraV40.obStep(1);}">` +
                `<div id="v43QErr" class="v43-error"></div>` +
                navHtml('Next →');
        } else if (_obStep === 4) {
            center.innerHTML =
                `<div class="v43-eyebrow">Question 04 · Profile</div>` +
                `<h1 class="v43-q-title">When is your date of birth?</h1>` +
                `<p class="v43-q-sub">Stored privately inside your isolated account profile.</p>` +
                `<input id="v43QInput" class="v43-big-input" type="date" value="${esc(_obDraft.dob || '')}" onkeydown="if(event.key==='Enter'){event.preventDefault();AuraV40.obStep(1);}">` +
                `<div id="v43QErr" class="v43-error"></div>` +
                navHtml('Next →');
        } else if (_obStep === 5) {
            const selHl = Array.isArray(_obDraft.highlights) ? _obDraft.highlights : [];
            center.innerHTML =
                `<div class="v43-eyebrow">Question 05 · Primary Craft</div>` +
                `<h1 class="v43-q-title">What will you use AURA for most?</h1>` +
                `<p class="v43-q-sub">Select up to 4 focus areas to configure your workspace profile highlights.</p>` +
                `<div class="v43-theme-grid">` + HIGHLIGHT_OPTIONS.map(h => {
                    const on = selHl.includes(h.id);
                    return `<button type="button" class="v43-theme-card ${on ? 'selected' : ''}" onclick="AuraV40.toggleHighlight('${h.id}')">` +
                        `<div style="display:flex;align-items:center;justify-content:space-between;">` +
                            `<strong style="font-size:14px;">${esc(h.label)}</strong>` +
                            `<span class="v40-badge">${on ? 'SELECTED' : 'SELECT'}</span>` +
                        `</div>` +
                        `<div style="font-size:12px;opacity:0.66;">${esc(h.sub)}</div>` +
                    `</button>`;
                }).join('') + `</div>` +
                `<div id="v43QErr" class="v43-error"></div>` +
                navHtml('Next →');
        } else if (_obStep === 6) {
            center.innerHTML =
                `<div class="v43-eyebrow">Question 06 · Atmosphere</div>` +
                `<h1 class="v43-q-title">Choose your starting Living Wallpaper</h1>` +
                `<p class="v43-q-sub">Defaults to NASA Rotating Earth. Click any world below to preview it live behind the glass — 71 worlds available anytime in Settings.</p>` +
                `<div class="v43-wp-grid">` + STARTER_WALLPAPERS.map(w => (
                    `<button type="button" class="v43-wp-tile ${_obDraft.wallpaper === w.id ? 'selected' : ''}" onclick="AuraV40.pickObWall('${w.id}')">` +
                        (w.img ? `<img src="${esc(w.img)}" alt="${esc(w.name)}" loading="lazy">` : `<div style="position:absolute;inset:0;background:linear-gradient(145deg,#09090b,#16161c);"></div>`) +
                        `<div class="v43-wp-tile-scrim">` +
                            `<div style="font-size:13px;font-weight:700;">${esc(w.name)}</div>` +
                            `<div style="font-size:11px;opacity:0.74;">${esc(w.sub)}</div>` +
                        `</div>` +
                    `</button>`
                )).join('') + `</div>` +
                navHtml('Next →');
        } else {
            center.innerHTML =
                `<div class="v43-eyebrow">Question 07 · Workspace Theme</div>` +
                `<h1 class="v43-q-title">Choose your workspace theme</h1>` +
                `<p class="v43-q-sub">Switch instantly between Obsidian Black, Alabaster White, Midnight Blue, Graphite, Forest, or Charcoal. Next: 60s AURA Demo, Clean Profile &amp; API Key Vault.</p>` +
                `<div class="v43-theme-grid">` + THEMES_LIST.map(t => (
                    `<button type="button" class="v43-theme-card ${_obDraft.theme === t.id ? 'selected' : ''}" onclick="AuraV40.pickObTheme('${t.id}')">` +
                        `<div class="v43-theme-mini" style="background:${t.bg};">` +
                            `<div style="width:28%;background:${t.side};border-right:1px solid rgba(128,128,128,0.18);padding:7px;display:flex;flex-direction:column;gap:4px;">` +
                                `<span style="height:4px;width:70%;border-radius:4px;background:${t.fg};opacity:0.55;"></span>` +
                                `<span style="height:3px;width:55%;border-radius:4px;background:${t.fg};opacity:0.25;"></span>` +
                                `<span style="height:3px;width:80%;border-radius:4px;background:${t.fg};opacity:0.25;"></span>` +
                            `</div>` +
                            `<div style="flex:1;padding:9px;display:flex;flex-direction:column;justify-content:space-between;">` +
                                `<span style="height:5px;width:48%;border-radius:4px;background:${t.fg};opacity:0.7;"></span>` +
                                `<span style="height:14px;width:100%;border-radius:6px;background:${t.card};border:1px solid rgba(128,128,128,0.22);"></span>` +
                            `</div>` +
                        `</div>` +
                        `<div style="display:flex;align-items:center;justify-content:space-between;">` +
                            `<strong style="font-size:13.5px;">${esc(t.name)}</strong>` +
                            `<span class="v40-badge">${_obDraft.theme === t.id ? 'ACTIVE' : 'PICK'}</span>` +
                        `</div>` +
                        `<div style="font-size:11.5px;opacity:0.64;">${esc(t.desc)}</div>` +
                    `</button>`
                )).join('') + `</div>` +
                navHtml(_obPlayVideoAfter ? 'Watch AURA Demo Video →' : 'Continue to Profile →');
        }

        const inp = document.getElementById('v43QInput');
        if (inp) setTimeout(() => inp.focus(), 60);
    }

    function captureCurrentStep() {
        const err = document.getElementById('v43QErr');
        const setErr = (m) => { if (err) err.textContent = m || ''; };
        if (_obStep === 1) {
            const v = (document.getElementById('v43QInput')?.value || '').trim();
            if (!v) { setErr('Please enter your name so AURA can greet you personally.'); return false; }
            _obDraft.display_name = v.slice(0, 48);
        } else if (_obStep === 2) {
            const v = (document.getElementById('v43QInput')?.value || '').trim();
            if (v && (!v.includes('@') || !v.split('@').pop().includes('.'))) {
                setErr('Please enter a valid email address (or leave blank to skip).');
                return false;
            }
            _obDraft.email = v.slice(0, 120);
            _obDraft.email_updates_opt_in = Boolean(document.getElementById('v43EmailOpt')?.checked);
        } else if (_obStep === 3) {
            const v = (document.getElementById('v43QInput')?.value || '').trim();
            if (v) {
                const n = Number(v);
                if (!Number.isFinite(n) || n < 7 || n > 120) {
                    setErr('Please enter a valid age between 7 and 120.');
                    return false;
                }
            }
            _obDraft.age = v;
        } else if (_obStep === 4) {
            _obDraft.dob = (document.getElementById('v43QInput')?.value || '').trim();
        }
        setErr('');
        return true;
    }

    async function obStep(delta) {
        if (delta > 0 && !captureCurrentStep()) return;
        const next = _obStep + delta;
        if (next < 1) return;
        if (next > TOTAL_Q) {
            await finishOnboarding(false);
            return;
        }
        _obStep = next;
        renderQuestion();
    }

    async function saveProfileDraftToServer(markDone) {
        const payload = {
            display_name: _obDraft.display_name || undefined,
            email: _obDraft.email || undefined,
            email_updates_opt_in: _obDraft.email_updates_opt_in,
            age: _obDraft.age || undefined,
            dob: _obDraft.dob || undefined,
            bio: _obDraft.bio !== undefined ? _obDraft.bio : undefined,
            headline: _obDraft.headline !== undefined ? _obDraft.headline : undefined,
            location: _obDraft.location !== undefined ? _obDraft.location : undefined,
            banner: _obDraft.banner || undefined,
            avatar_emoji: _obDraft.avatar_emoji !== undefined ? _obDraft.avatar_emoji : undefined,
            avatar_bg: _obDraft.avatar_bg || undefined,
            avatar_url: _obDraft.avatar_url !== undefined ? _obDraft.avatar_url : undefined,
            socials: _obDraft.socials && typeof _obDraft.socials === 'object' ? _obDraft.socials : undefined,
            public_card: _obDraft.public_card !== undefined ? Boolean(_obDraft.public_card) : undefined,
            highlights: Array.isArray(_obDraft.highlights) ? _obDraft.highlights : undefined,
            theme: _obDraft.theme || 'obsidian',
            onboarding_completed: Boolean(markDone),
        };
        if (global.currentUser) {
            const r = await apiCall('/api/user/profile', 'POST', payload);
            if (r.ok && r.data && r.data.profile) {
                _v40Profile = r.data.profile;
                if (_v40Profile.display_name) global.currentUser.display_name = _v40Profile.display_name;
                if (typeof global.updateUserUI === 'function') global.updateUserUI(global.currentUser);
                syncSidebarProfileAvatar(_v40Profile);
                if (typeof global.updateTimeGreeting === 'function') global.updateTimeGreeting();
            }
        }
    }

    function openProfileThemesSetup() {
        injectStyles();
        ensureStage();
        if (_v40Profile && typeof _v40Profile === 'object') {
            ['display_name','bio','headline','location','banner','avatar_emoji','avatar_bg','avatar_url','socials','public_card','highlights','theme'].forEach(k => {
                if (_v40Profile[k] !== undefined && _obDraft[k] === undefined) _obDraft[k] = _v40Profile[k];
            });
        }
        _obMode = 'profile_setup';
        renderQuestion();
        document.getElementById(ONBOARD_ID).classList.add('open');
    }

    function openApiKeyOnboardingStep() {
        injectStyles();
        ensureStage();
        _obMode = 'apikey_setup';
        renderQuestion();
        document.getElementById(ONBOARD_ID).classList.add('open');
    }

    async function saveProfileAndGoApiKey() {
        const bioEl = document.getElementById('v43ProfileBioInput');
        if (bioEl) _obDraft.bio = bioEl.value.trim().slice(0, 160);
        await saveProfileDraftToServer(true);
        openApiKeyOnboardingStep();
    }

    async function completeFinalOnboarding() {
        const keyInp = document.getElementById('v43ObKeyInput');
        if (keyInp && keyInp.value.trim()) {
            const ok = await saveKeyFromInput('v43ObKeyInput', 'v43ObKeyNote');
            if (!ok) return;
        }
        const stage = document.getElementById(ONBOARD_ID);
        if (stage) stage.classList.remove('open');
        try { localStorage.setItem('aura_v40_onboard_done', '1'); } catch (_) {}
        openWorkspaceGuide();
    }

    async function finishOnboarding(skipped) {
        const stage = document.getElementById(ONBOARD_ID);
        if (skipped) {
            if (stage) stage.classList.remove('open');
            try { localStorage.setItem('aura_v40_onboard_done', '1'); } catch (_) {}
            await saveProfileDraftToServer(true);
            return;
        }

        // Exact Founder Flow: Q1..Q7 -> Demo Video -> Profile/Themes Setup -> API Key Setup!
        await saveProfileDraftToServer(false);
        const shouldPlayVideo = _obPlayVideoAfter;
        _obPlayVideoAfter = false;
        const greetName = (_obDraft.display_name || (global.currentUser && (global.currentUser.display_name || global.currentUser.username)) || '');

        if (shouldPlayVideo && global.AuraCinematicIntro && typeof global.AuraCinematicIntro.play === 'function') {
            if (stage) stage.classList.remove('open');
            global.AuraCinematicIntro.play({
                username: greetName,
                onFinish: function () { openProfileThemesSetup(); },
            });
        } else {
            openProfileThemesSetup();
        }
    }

    async function submitGoogleUsername() {
        const inp = document.getElementById('v43UsernameInput');
        const err = document.getElementById('v43QErr');
        const btn = document.getElementById('v43SaveUnameBtn');
        const raw = (inp && inp.value || '').trim().toLowerCase().replace(/^@+/, '');
        if (!raw || raw.length < 3 || raw.length > 32 || !/^[a-z0-9_.-]+$/.test(raw)) {
            if (err) err.textContent = 'Enter 3–32 characters using lowercase letters, numbers, underscores, dots, or hyphens.';
            return;
        }
        if (raw.startsWith('google_') || raw.startsWith('guest_')) {
            if (err) err.textContent = 'Choose a personal @username handle (not starting with google_ or guest_).';
            return;
        }
        if (btn) { btn.disabled = true; btn.textContent = 'Claiming @' + raw + '...'; }
        if (err) err.textContent = '';
        const r = await apiCall('/api/auth/set_username', 'POST', { username: raw });
        if (!r.ok || !r.data || !r.data.success) {
            if (err) err.textContent = (r.data && r.data.error) || 'Could not claim @username. Try another handle.';
            if (btn) { btn.disabled = false; btn.textContent = 'Claim @username & Continue →'; }
            return;
        }
        if (r.data.token) {
            global.authToken = r.data.token;
            try {
                sessionStorage.setItem('aura_auth_token', r.data.token);
            } catch (_) {}
        }
        if (r.data.csrf_token) {
            global.csrfToken = r.data.csrf_token;
            try { localStorage.setItem('aura_csrf_token', r.data.csrf_token); } catch (_) {}
        }
        if (global.currentUser) {
            global.currentUser.username = r.data.username || raw;
            global.currentUser.needs_username_setup = false;
            if (r.data.account_proof && typeof global.saveAccountProof === 'function') {
                global.saveAccountProof(global.currentUser.username, r.data.account_proof);
            }
            if (typeof global.updateUserUI === 'function') global.updateUserUI(global.currentUser);
        }
        _obDraft.username = r.data.username || raw;
        _obMode = 'questions';
        _obStep = 1;
        _obPlayVideoAfter = true;
        renderQuestion();
    }

    function startGoogleNewMemberFlow(user, needsUsername) {
        injectStyles();
        ensureStage();
        const u = user || global.currentUser || {};
        const baseSuggestion = String(u.display_name || (u.email ? u.email.split('@')[0] : '') || '')
            .toLowerCase()
            .replace(/[^a-z0-9_.-]+/g, '_')
            .replace(/^_+|_+$/g, '')
            .slice(0, 24);
        _obDraft = {
            username: (!String(u.username || '').startsWith('google_') && u.username) ? u.username : (baseSuggestion.length >= 3 ? baseSuggestion : ''),
            display_name: u.display_name || (_v40Profile && _v40Profile.display_name) || '',
            email: u.email || (_v40Profile && _v40Profile.email) || '',
            email_updates_opt_in: true,
            age: (_v40Profile && _v40Profile.age) ? String(_v40Profile.age) : '',
            dob: (_v40Profile && _v40Profile.dob) || '',
            bio: (_v40Profile && _v40Profile.bio) || '',
            highlights: (_v40Profile && Array.isArray(_v40Profile.highlights) && _v40Profile.highlights.length) ? _v40Profile.highlights.slice(0, 4) : ['Code', 'Research', 'Security'],
            wallpaper: localStorage.getItem('aura_active_wallpaper_id') || 'space_rot_01',
            theme: localStorage.getItem('aura_v40_theme') || 'obsidian',
        };
        _obMode = needsUsername ? 'username' : 'questions';
        _obStep = 1;
        _obPlayVideoAfter = true;
        if (typeof global.applyCuratedWallpaper === 'function') {
            global.applyCuratedWallpaper(_obDraft.wallpaper);
        }
        renderQuestion();
        document.getElementById(ONBOARD_ID).classList.add('open');
    }

    function startNewMemberJourney() {
        injectStyles();
        ensureStage();
        const u = global.currentUser || {};
        _obMode = 'questions';
        _obStep = 1;
        _obPlayVideoAfter = true;
        _obDraft = {
            username: u.username || '',
            display_name: (_v40Profile && _v40Profile.display_name) || u.display_name || '',
            email: (_v40Profile && _v40Profile.email) || u.email || '',
            email_updates_opt_in: true,
            age: (_v40Profile && _v40Profile.age) ? String(_v40Profile.age) : '',
            dob: (_v40Profile && _v40Profile.dob) || '',
            bio: (_v40Profile && _v40Profile.bio) || '',
            highlights: (_v40Profile && Array.isArray(_v40Profile.highlights) && _v40Profile.highlights.length) ? _v40Profile.highlights.slice(0, 4) : ['Code', 'Research', 'Security'],
            wallpaper: localStorage.getItem('aura_active_wallpaper_id') || 'space_rot_01',
            theme: localStorage.getItem('aura_v40_theme') || 'obsidian',
        };
        if (typeof global.applyCuratedWallpaper === 'function') {
            global.applyCuratedWallpaper(_obDraft.wallpaper);
        }
        renderQuestion();
        document.getElementById(ONBOARD_ID).classList.add('open');
    }

    function openOnboarding(startStep) {
        injectStyles();
        ensureStage();
        _obMode = 'questions';
        _obStep = Math.max(1, Math.min(TOTAL_Q, Number(startStep || 1)));
        _obPlayVideoAfter = (_obStep === 1);
        _obDraft = Object.assign(_obDraft, {
            display_name: (_v40Profile && _v40Profile.display_name) || _obDraft.display_name || '',
            email: (_v40Profile && _v40Profile.email) || _obDraft.email || '',
            age: (_v40Profile && _v40Profile.age) ? String(_v40Profile.age) : (_obDraft.age || ''),
            dob: (_v40Profile && _v40Profile.dob) || _obDraft.dob || '',
            bio: (_v40Profile && _v40Profile.bio) || _obDraft.bio || '',
            highlights: (_v40Profile && Array.isArray(_v40Profile.highlights) && _v40Profile.highlights.length) ? _v40Profile.highlights.slice(0, 4) : (_obDraft.highlights || ['Code', 'Research', 'Security']),
            theme: (_v40Profile && _v40Profile.theme) || localStorage.getItem('aura_v40_theme') || 'obsidian',
        });
        renderQuestion();
        document.getElementById(ONBOARD_ID).classList.add('open');
    }

    // -----------------------------------------------------------------------
    // 2. POST-VIDEO INTERACTIVE WORKSPACE GUIDELINES & LOCATION MAP
    // -----------------------------------------------------------------------
    function openWorkspaceGuide() {
        injectStyles();
        let el = document.getElementById(GUIDE_ID);
        if (!el) {
            el = document.createElement('div');
            el.id = GUIDE_ID;
            el.className = 'v40-backdrop';
            el.setAttribute('role', 'dialog');
            el.setAttribute('aria-label', 'AURA Workspace Guidelines and Map');
            el.addEventListener('click', function (e) { if (e.target === el) closeWorkspaceGuide(); });
            document.body.appendChild(el);
        }
        const gName = (_v40Profile && _v40Profile.display_name) || _obDraft.display_name || '';
        el.innerHTML =
            `<div class="v40-modal" style="width:min(860px,96vw);">` +
                `<div class="v40-head">` +
                    `<div>` +
                        `<div class="v40-title">${gName ? ('Welcome to Your Workspace, ' + esc(gName)) : 'AURA Workspace Guide & Map'}</div>` +
                        `<div class="v40-sub">Everything is organized cleanly in one monochrome interface — here is where each tool lives.</div>` +
                    `</div>` +
                    `<button type="button" class="v40-btn-ghost" style="height:32px;padding:0 12px;font-size:11.5px;" onclick="AuraV40.closeWorkspaceGuide()">ESC</button>` +
                `</div>` +
                `<div class="v40-body">` +
                    `<div class="v40-grid-2">` +
                        `<div class="v40-card"><span class="v40-badge" style="align-self:flex-start;">01 · BOTTOM COMPOSER</span><strong>Chat Box &amp; Flagship Modes</strong><div style="font-size:12.5px;opacity:0.74;line-height:1.55;">Switch AURA 2.0 / 2.3 / 2.6, turn on Live Web Citations, Liberty Council, <strong>Arena 2x</strong> (Plus+), <strong>Swarm 4x</strong> (Ultra), or tap VOX for live voice conversation.</div></div>` +
                        `<div class="v40-card"><span class="v40-badge" style="align-self:flex-start;">02 · LEFT SIDEBAR -> WALLPAPERS</span><strong>71 Living Worlds &amp; 10 Themes</strong><div style="font-size:12.5px;opacity:0.74;line-height:1.55;">Starts on NASA Rotating Earth. Open <strong>Wallpapers</strong> or <strong>Settings -> Appearance</strong> anytime to switch worlds or toggle all 10 signature themes (Black, White, Blue, Graphite, Forest, Charcoal, Rose Pink, Royal Plum, Indigo &amp; Sunset).</div></div>` +
                        `<div class="v40-card"><span class="v40-badge" style="align-self:flex-start;">03 · SIDEBAR &amp; CHAT BAR -> PLUGINS</span><strong>Universal Real Plugins Hub</strong><div style="font-size:12.5px;opacity:0.74;line-height:1.55;">Plug real Gmail/Email, GitHub, Discord, Slack, Telegram, Notion, Vercel, Weather, RSS, or build custom connectors for ANY HTTPS API in the world.</div></div>` +
                        `<div class="v40-card"><span class="v40-badge" style="align-self:flex-start;">04 · SETTINGS -> DESKTOP APP</span><strong>Official Safe Desktop App</strong><div style="font-size:12.5px;opacity:0.74;line-height:1.55;">Install AURA straight onto your Desktop &amp; Start Menu as a verified standalone window — 100% virus-free, zero source code downloaded.</div></div>` +
                        `<div class="v40-card"><span class="v40-badge" style="align-self:flex-start;">05 · SIDEBAR -> API KEYS</span><strong>3-Day Free Trial &amp; Isolated Vault</strong><div style="font-size:12.5px;opacity:0.74;line-height:1.55;">Attach your own free Google AI Studio, Groq, or OpenRouter key within 3 days (72h) for unlimited free answers — 100% isolated to your account with shared server keys deactivated.</div></div>` +
                        `<div class="v40-card"><span class="v40-badge" style="align-self:flex-start;">06 · SIDEBAR -> CHAT WITH ADMIN</span><strong>Direct Founder Support &amp; Plans</strong><div style="font-size:12.5px;opacity:0.74;line-height:1.55;">Message the AURA Founder privately inside the app anytime to request Plus / Pro / Ultra keys, renewals, or priority help.</div></div>` +
                    `</div>` +
                    `<div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;padding-top:6px;">` +
                        `<button type="button" class="v40-btn-ghost" onclick="AuraV40.closeWorkspaceGuide(); AuraV40.openOnboarding(1);">Edit My Setup Answers</button>` +
                        `<button type="button" class="v43-btn-next" style="height:42px;padding:0 24px;" onclick="AuraV40.closeWorkspaceGuide()">Enter My AURA Workspace →</button>` +
                    `</div>` +
                `</div>` +
            `</div>`;
        el.classList.add('open');
    }

    function closeWorkspaceGuide() {
        const el = document.getElementById(GUIDE_ID);
        if (el) el.classList.remove('open');
    }

    // -----------------------------------------------------------------------
    // 3. UNIVERSAL REAL PLUGINS MARKETPLACE & CUSTOM API BUILDER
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
            `<div class="v40-modal" style="width:min(900px,96vw);">` +
                `<div class="v40-head">` +
                    `<div>` +
                        `<div class="v40-title">AURA Universal Plugins Hub</div>` +
                        `<div class="v40-sub">Plug real services (Gmail, GitHub, Discord, Slack, Telegram, Notion, Weather, RSS) or connect ANY HTTPS API / Webhook in the world.</div>` +
                    `</div>` +
                    `<div style="display:flex;align-items:center;gap:8px;">` +
                        `<span id="v40PluginsQuotaBadge" class="v40-badge">0 Active</span>` +
                        `<button type="button" class="v40-btn-ghost" style="height:30px;padding:0 11px;font-size:11px;" onclick="AuraV40.closePluginsModal()">ESC</button>` +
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
        injectStyles();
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
                        `<div style="font-size:12px;opacity:0.72;">AURA encrypts your secret per-account, verifies live HTTPS reachability, and lets you invoke it by keyword or @plugin_name right in chat.</div>` +
                        `<div class="v40-grid-2">` +
                            `<div><label class="v40-lbl">Plugin Name</label><input id="v40CpName" class="v40-input" placeholder="e.g. Store Orders or My CRM"></div>` +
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
        const filtered = _v40ActivePluginCategory === 'All' ? all : all.filter(p => p.category === _v40ActivePluginCategory);
        grid.innerHTML = filtered.map(renderPluginCard).join('');
    }

    function renderPluginCard(p) {
        const isConn = Boolean(p.connected);
        return (
            `<div class="v40-card">` +
                `<div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">` +
                    `<strong style="font-size:13.5px;">${esc(p.name)}</strong>` +
                    `<span class="v40-badge ${isConn ? 'live' : ''}">${isConn ? (p.verified ? 'LIVE' : 'PLUGGED') : esc(p.category)}</span>` +
                `</div>` +
                `<div style="font-size:12px;opacity:0.72;line-height:1.48;">${esc(p.tagline || '')}</div>` +
                (p.status_note ? `<div style="font-size:11px;font-family:var(--font-code,monospace);opacity:0.7;">${esc(p.status_note)}</div>` : '') +
                `<div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:auto;padding-top:6px;">` +
                    (p.is_custom
                        ? `<button type="button" class="v40-btn-pri" style="height:31px;font-size:11.5px;" onclick="AuraV40.runPlugin('${esc(p.id)}','run')">Run Live</button>` +
                          `<button type="button" class="v40-btn-ghost" style="height:31px;font-size:11.5px;" onclick="AuraV40.unplug('${esc(p.id)}')">Unplug</button>`
                        : (isConn
                            ? `<button type="button" class="v40-btn-pri" style="height:31px;font-size:11.5px;" onclick="AuraV40.runPlugin('${esc(p.id)}','${esc((p.actions && p.actions[0]) || 'test')}')">Run Live</button>` +
                              `<button type="button" class="v40-btn-ghost" style="height:31px;font-size:11.5px;" onclick="AuraV40.openPluginConfig('${esc(p.id)}')">Configure</button>` +
                              `<button type="button" class="v40-btn-ghost" style="height:31px;font-size:11.5px;" onclick="AuraV40.unplug('${esc(p.id)}')">Unplug</button>`
                            : `<button type="button" class="v40-btn-pri" style="height:31px;font-size:11.5px;" onclick="AuraV40.openPluginConfig('${esc(p.id)}')">${p.auth_mode === 'none' ? 'Plug Live (1-Click)' : 'Connect &amp; Plug'}</button>`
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
                    `<strong style="font-size:14px;">Connect ${esc(spec.name)}</strong>` +
                    `<div style="display:flex;gap:6px;">` +
                        (spec.docs_url ? `<a href="${esc(spec.docs_url)}" target="_blank" rel="noopener noreferrer" class="v40-btn-ghost" style="height:29px;font-size:11px;">${esc(spec.docs_label || 'Setup Guide')} ↗</a>` : '') +
                        `<button type="button" class="v40-btn-ghost" style="height:29px;font-size:11px;" onclick="AuraV40.cancelPluginConfig()">Cancel</button>` +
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
    // 4. BUILT-IN "CHAT WITH ADMIN" LIVE SUPPORT DRAWER (ZERO PHONE NUMBERS!)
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
            `<div class="v40-modal" style="width:min(600px,96vw);">` +
                `<div class="v40-head">` +
                    `<div>` +
                        `<div class="v40-title">Chat with AURA Admin</div>` +
                        `<div class="v40-sub">Direct private conversation with the AURA team for plans, keys, renewals &amp; support.</div>` +
                    `</div>` +
                    `<button type="button" class="v40-btn-ghost" style="height:30px;padding:0 11px;font-size:11px;" onclick="AuraV40.closeAdminChat()">ESC</button>` +
                `</div>` +
                `<div class="v40-body">` +
                    `<div style="display:flex;gap:6px;flex-wrap:wrap;">` +
                        `<button type="button" class="v40-tab" onclick="AuraV40.prefillAdminChat('Hi Admin, I would like to request an AURA Plus / Pro / Ultra subscription key.')">Request Plan Key</button>` +
                        `<button type="button" class="v40-tab" onclick="AuraV40.prefillAdminChat('Hi Admin, I would like to renew my subscription key.')">Renew Key</button>` +
                        `<button type="button" class="v40-tab" onclick="AuraV40.prefillAdminChat('Hi Admin, I need help with my AURA workspace or plugins.')">Get Support</button>` +
                    `</div>` +
                    `<div id="v40AdminChatFeed" class="v40-chat-feed"><div style="font-size:12.5px;opacity:0.65;margin:auto;">Loading conversation...</div></div>` +
                    `<form onsubmit="event.preventDefault(); AuraV40.sendAdminChat();" style="display:flex;gap:8px;">` +
                        `<input id="v40AdminChatInput" class="v40-input" type="text" maxlength="1900" placeholder="Write a message directly to AURA Admin..." style="flex:1;height:42px;">` +
                        `<button type="submit" class="v40-btn-pri" style="height:42px;padding:0 20px;">Send</button>` +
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
            feed.innerHTML = '<div style="font-size:12.5px;opacity:0.68;margin:auto;text-align:center;">No messages yet. Say hello or choose a topic above — AURA Admin replies right here.</div>';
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
        injectStyles();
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
        if (r.ok && r.data.success) loadAdminChatHistory();
    }

    // -----------------------------------------------------------------------
    // 5. PERSONAL FREE API KEY SAVE & 5-DAY TRIAL LOCK MODAL
    // -----------------------------------------------------------------------
    async function saveKeyFromInput(inputId, noteId) {
        const inp = document.getElementById(inputId);
        const note = document.getElementById(noteId);
        const rawKey = (inp && inp.value || '').trim();
        if (!rawKey) {
            if (note) note.textContent = 'Paste a valid Google AI Studio (AIza...) or Groq (gsk_...) key first.';
            return false;
        }
        const provider = rawKey.startsWith('gsk_') ? 'groq' : (rawKey.startsWith('sk-or-') ? 'openrouter' : 'gemini');
        if (note) note.textContent = 'Encrypting & saving strictly to your private account vault...';
        const r = await apiCall('/api/user/keys', 'POST', { provider: provider, api_key: rawKey, preferred_provider: provider });
        if (!r.ok || !r.data.success) {
            if (note) note.textContent = (r.data && r.data.error) || 'Could not save key. Check key format.';
            return false;
        }
        if (r.data.byok_envelope) {
            try { localStorage.setItem('aura_byok_vault_envelope', r.data.byok_envelope); } catch (_) {}
        }
        if (r.data.trial) {
            _v40Trial = r.data.trial;
            updateCreditMeter(_v40Trial);
        }
        if (inp) inp.value = '';
        if (note) note.textContent = `Encrypted & active (${provider.toUpperCase()}). Your account is unlocked forever with zero trial lock.`;
        return true;
    }

    function formatCountdownHMS(sec) {
        const s = Math.max(0, Math.floor(Number(sec) || 0));
        const hh = String(Math.floor(s / 3600)).padStart(2, '0');
        const mm = String(Math.floor((s % 3600) / 60)).padStart(2, '0');
        const ss = String(s % 60).padStart(2, '0');
        return `${hh}:${mm}:${ss}`;
    }

    function renderSidebarTrialCountdown() {
        const card = document.getElementById('sidebarTrialCountdownCard');
        const titleEl = document.getElementById('sidebarTrialTitle');
        const timerEl = document.getElementById('sidebarTrialTimer');
        const metaEl = document.getElementById('sidebarTrialMeta');
        if (!card || !_v40Trial || !global.currentUser || global.currentUser.isGuest) {
            if (card) card.style.display = 'none';
            return;
        }
        const t = _v40Trial;
        const cr = t.credits || {};
        if (t.exempt || cr.unlimited || t.time_exempt) {
            if (t.has_personal_key || cr.unlimited_reason === 'personal_key') {
                card.style.display = 'block';
                card.style.borderColor = 'rgba(255,255,255,0.16)';
                if (titleEl) titleEl.textContent = 'Personal Key Active';
                if (timerEl) timerEl.textContent = 'UNLIMITED';
                if (metaEl) metaEl.textContent = '100% isolated personal key · Server keys off';
            } else {
                card.style.display = 'none';
            }
            return;
        }

        card.style.display = 'block';
        const nowSec = Date.now() / 1000;
        const exp = Number(t.expires_at || 0);
        const remSec = exp > 0 ? Math.max(0, Math.floor(exp - nowSec)) : Math.max(0, Number(t.remaining_seconds || 0));
        if (remSec <= 0 || t.locked) {
            t.locked = true;
            if (!t.lock_reason) t.lock_reason = 'byok_trial_expired';
            card.style.borderColor = 'rgba(248,113,113,0.48)';
            if (titleEl) titleEl.textContent = '3-Day Trial Ended';
            if (timerEl) timerEl.textContent = '00:00:00';
            if (metaEl) metaEl.textContent = 'Chat locked — tap to attach free personal key';
        } else {
            card.style.borderColor = remSec < 3600 ? 'rgba(229,193,123,0.5)' : 'rgba(255,255,255,0.14)';
            if (titleEl) titleEl.textContent = '3-Day Free Trial';
            if (timerEl) timerEl.textContent = formatCountdownHMS(remSec);
            const crRem = typeof cr.remaining === 'number' ? cr.remaining : 100;
            if (metaEl) metaEl.textContent = `${crRem} shared credits · Add personal key anytime`;
        }
    }

    function ensureSidebarTrialTicker() {
        if (_v40TrialTicker) clearInterval(_v40TrialTicker);
        renderSidebarTrialCountdown();
        _v40TrialTicker = setInterval(renderSidebarTrialCountdown, 1000);
    }

    function isTrialLocked() {
        if (!_v40Trial || !global.currentUser || global.currentUser.isGuest) return false;
        if (_v40Trial.exempt || _v40Trial.time_exempt || _v40Trial.has_personal_key) return false;
        const cr = _v40Trial.credits || {};
        if (cr.unlimited) return false;
        const exp = Number(_v40Trial.expires_at || 0);
        if (exp > 0 && (Date.now() / 1000) >= exp) {
            _v40Trial.locked = true;
            _v40Trial.lock_reason = 'byok_trial_expired';
            return true;
        }
        return Boolean(_v40Trial.locked);
    }

    function updateCreditMeter(trial, creditCharge) {
        if (trial) _v40Trial = trial;
        ensureSidebarTrialTicker();
        const t = _v40Trial;
        const badge = document.getElementById('auraV44CreditBadge');
        const txt = document.getElementById('auraV44CreditTxt');
        if (!badge || !txt || !t) return;
        const cr = t.credits || {};
        if (cr.unlimited) {
            const isOwner = cr.unlimited_reason === 'owner' || t.exempt_reason === 'owner';
            txt.textContent = isOwner ? 'Owner · Unlimited' : 'Personal Key · ∞';
            badge.title = isOwner
                ? 'Owner (@ig.ahmed.irl): 100% unlimited shared & personal compute.'
                : 'Your own encrypted personal API key is active — 100% isolated compute, server keys disabled.';
            badge.style.borderColor = 'rgba(255,255,255,0.22)';
            return;
        }
        const rem = typeof cr.remaining === 'number' ? cr.remaining : 0;
        const tot = typeof cr.total_limit === 'number' ? cr.total_limit : 100;
        const dRem = typeof cr.daily_remaining === 'number' ? cr.daily_remaining : 0;
        const dCap = typeof cr.daily_cap === 'number' ? cr.daily_cap : 35;
        const hrs = typeof t.hours_left === 'number' ? t.hours_left : 72;
        const lastInfo = (creditCharge && creditCharge.cost)
            ? ` · Last turn: -${creditCharge.cost} cr (${creditCharge.tier_label || 'Q'})`
            : '';
        txt.textContent = `Credits: ${rem}/${tot}`;
        badge.title = `Shared Compute Pool: ${rem}/${tot} total · Today left: ${dRem}/${dCap} · 3-Day Trial: ${hrs}h left${lastInfo}. Click to attach your own $0 free API key for unlimited use.`;
        badge.style.borderColor = rem <= 15 ? 'rgba(255,255,255,0.58)' : 'rgba(255,255,255,0.16)';
    }

    function openByokRequiredModal(trial, message) {
        injectStyles();
        if (trial) updateCreditMeter(trial);
        let el = document.getElementById(BYOK_GATE_ID);
        if (!el) {
            el = document.createElement('div');
            el.id = BYOK_GATE_ID;
            el.className = 'v40-backdrop';
            el.setAttribute('role', 'dialog');
            el.setAttribute('aria-label', 'Add Your Free Personal API Key');
            document.body.appendChild(el);
        }
        const t = trial || _v40Trial || {};
        const cr = t.credits || {};
        const isCreditCap = (t.lock_reason === 'byok_quota_exhausted') || Boolean(cr.exhausted) || (typeof cr.remaining === 'number' && cr.remaining <= 0);
        const modalSub = isCreditCap
            ? `Shared compute credits used (${cr.used_total || cr.total_limit || 100}/${cr.total_limit || 100}) — connect your $0 free personal key for unlimited access forever.`
            : 'Connect your $0 free personal Google AI Studio or Groq key in 30 seconds to unlock unlimited AURA compute forever.';
        el.innerHTML =
            `<div class="v40-modal" style="width:min(580px,95vw);">` +
                `<div class="v40-head">` +
                    `<div>` +
                        `<div class="v40-title">Connect Your Free Personal API Key</div>` +
                        `<div class="v40-sub">${esc(modalSub)}</div>` +
                    `</div>` +
                    `<button type="button" class="v40-btn-ghost" style="height:30px;padding:0 11px;font-size:11px;" onclick="document.getElementById('${BYOK_GATE_ID}').classList.remove('open')">Close</button>` +
                `</div>` +
                `<div class="v40-body">` +
                    `<div class="v40-card" style="font-size:13px;line-height:1.58;">${esc(message || 'Your shared compute allowance has reached its limit (heavier prompts, web research, and coding tasks use more credits). Paste your own free Google AI Studio or Groq API key below — encrypted privately to your account only.')}</div>` +
                    `<div style="display:flex;gap:8px;flex-wrap:wrap;">` +
                        `<a href="https://aistudio.google.com/app/apikey" target="_blank" rel="noopener noreferrer" class="v40-btn-pri">Get Free Google AI Studio Key ↗</a>` +
                        `<a href="https://console.groq.com/keys" target="_blank" rel="noopener noreferrer" class="v40-btn-ghost">Get Free Groq Key ↗</a>` +
                    `</div>` +
                    `<div style="display:flex;gap:8px;flex-wrap:wrap;">` +
                        `<input id="v40GateKeyInput" class="v40-input" type="password" autocomplete="off" placeholder="Paste AIza... or gsk_..." style="flex:1;min-width:210px;height:42px;">` +
                        `<button type="button" class="v40-btn-pri" style="height:42px;" onclick="AuraV40.saveKeyFromInput('v40GateKeyInput','v40GateKeyNote').then(ok=>{if(ok) setTimeout(()=>document.getElementById('${BYOK_GATE_ID}').classList.remove('open'),900);})">Unlock Now</button>` +
                    `</div>` +
                    `<div id="v40GateKeyNote" style="font-size:11.5px;font-family:var(--font-code,monospace);opacity:0.78;min-height:16px;">Zero leaks: stored with per-user Encrypt-then-MAC encryption.</div>` +
                `</div>` +
            `</div>`;
        el.classList.add('open');
    }

    // -----------------------------------------------------------------------
    // 6. OFFICIAL 100% SAFE STANDALONE DESKTOP APP INSTALLER (ZERO CODE EXPOSED)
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
            setMsg('You are already running the official installed AURA Desktop App.');
            return;
        }
        if (global._auraDeferredInstallPrompt) {
            try {
                global._auraDeferredInstallPrompt.prompt();
                const choice = await global._auraDeferredInstallPrompt.userChoice;
                if (choice && choice.outcome === 'accepted') {
                    setMsg('Installing AURA onto your Desktop & Start Menu... Double-click the AURA icon anytime.');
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
            setMsg('On phone: Tap Browser Menu -> "Add to Home Screen", OR tap "Copy Laptop Link" to install on your PC/Laptop.');
        } else if (isMac) {
            setMsg('In Chrome/Edge: click the Install icon in the address bar (or File -> Add to Dock in Safari) to place AURA on your Desktop.');
        } else {
            setMsg('In Chrome/Edge: click the Install App icon on the right side of the address bar (or Menu -> Install AURA) to place the official AURA icon directly on your Desktop.');
        }
    }

    function copyLaptopInstallLink() {
        const link = 'https://www.aura-agent.xyz/?install=desktop';
        const note = document.getElementById('desktopOsModalNote');
        const note2 = document.getElementById('laptopCompanionNote');
        const done = function () {
            const msg = 'Copied laptop install link: ' + link + ' — Open it in Chrome/Edge on your PC and click Install.';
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
            box.innerHTML = `<div>Captured Safely via Browser Permission (${canvas.width}x${canvas.height})</div><img class="aura-os-shot-img" src="${dataUrl}" alt="Captured Screen">`;
        } catch (_) {
            box.textContent = 'Screen capture cancelled by user.';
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
        syncSidebarProfileAvatar(_v40Profile);
        const savedTheme = _v40Profile.theme || localStorage.getItem('aura_v40_theme') || 'obsidian';
        applyFullAppTheme(savedTheme, false);
        if (_v40Trial) updateCreditMeter(_v40Trial);
        if (authData.user.needs_username_setup) {
            startGoogleNewMemberFlow(authData.user, true);
        }
    }

    injectStyles();
    try {
        const initTheme = localStorage.getItem('aura_v40_theme');
        if (initTheme) applyFullAppTheme(initTheme);
        const params = new URLSearchParams(global.location.search || '');
        if (params.get('install') === 'desktop') {
            setTimeout(function () {
                if (typeof global.openAuraDesktopOsModal === 'function') global.openAuraDesktopOsModal();
            }, 900);
        }
    } catch (_) {}

    document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape') {
            closeWorkspaceGuide();
            closePluginsModal();
            closeAdminChat();
            const g = document.getElementById(BYOK_GATE_ID);
            if (g) g.classList.remove('open');
        }
    });

    global.AuraV40 = {
        onAuthReady: onAuthReady,
        startNewMemberJourney: startNewMemberJourney,
        startGoogleNewMemberFlow: startGoogleNewMemberFlow,
        submitGoogleUsername: submitGoogleUsername,
        openProfileThemesSetup: openProfileThemesSetup,
        openApiKeyOnboardingStep: openApiKeyOnboardingStep,
        saveProfileAndGoApiKey: saveProfileAndGoApiKey,
        completeFinalOnboarding: completeFinalOnboarding,
        backToQuestionsFromProfile: function () { _obMode = 'questions'; _obStep = TOTAL_Q; renderQuestion(); },
        setDraftBio: function (v) { _obDraft.bio = String(v || '').slice(0, 160); },
        setProfileField: function (k, v, rerender) {
            _obDraft[k] = typeof v === 'string' ? v.slice(0, 160) : v;
            if (rerender) renderQuestion();
        },
        handleAvatarUpload: function (input) {
            const file = input && input.files && input.files[0];
            if (!file) return;
            if (!file.type || !file.type.startsWith('image/') || file.size > 5 * 1024 * 1024) {
                alert('Please select an image file under 5 MB.');
                return;
            }
            const reader = new FileReader();
            reader.onload = function (ev) {
                _obDraft.avatar_url = String((ev && ev.target && ev.target.result) || '');
                try { localStorage.setItem('aura_v40_avatar_url', _obDraft.avatar_url); } catch (_) {}
                renderQuestion();
            };
            reader.readAsDataURL(file);
        },
        uploadCustomWallpaper: function (input) {
            const file = input && input.files && input.files[0];
            if (!file) return;
            const isImg = file.type && file.type.startsWith('image/');
            const isVid = file.type && file.type.startsWith('video/');
            if ((!isImg && !isVid) || file.size > (isVid ? 15 : 5) * 1024 * 1024) {
                alert('Please select an image (<= 5 MB) or video (<= 15 MB).');
                return;
            }
            const url = URL.createObjectURL(file);
            let host = document.getElementById('auraCustomWpHost');
            if (!host) {
                host = document.createElement('div');
                host.id = 'auraCustomWpHost';
                host.style.cssText = 'position:fixed;inset:0;z-index:-1;pointer-events:none;overflow:hidden;';
                document.body.prepend(host);
            }
            if (file.type && file.type.startsWith('video/')) {
                host.innerHTML = `<video src="${url}" autoplay loop muted playsinline style="width:100%;height:100%;object-fit:cover;opacity:0.42;"></video>`;
            } else {
                host.innerHTML = `<img src="${url}" alt="Custom Wallpaper" style="width:100%;height:100%;object-fit:cover;opacity:0.42;">`;
            }
        },
        setSocialField: function (k, v) {
            if (!_obDraft.socials || typeof _obDraft.socials !== 'object') _obDraft.socials = {};
            _obDraft.socials[k] = String(v || '').slice(0, 120);
        },
        toggleHighlight: function (hid) {
            const cur = Array.isArray(_obDraft.highlights) ? _obDraft.highlights.slice() : [];
            const idx = cur.indexOf(hid);
            if (idx >= 0) cur.splice(idx, 1);
            else if (cur.length < 4) cur.push(hid);
            _obDraft.highlights = cur;
            renderQuestion();
        },
        isTrialLocked: isTrialLocked,
        renderSidebarTrialCountdown: renderSidebarTrialCountdown,
        openOnboarding: openOnboarding,
        finishOnboarding: finishOnboarding,
        obStep: obStep,
        onNameType: function (val) {
            const p = document.getElementById('v43NamePreview');
            const clean = String(val || '').trim();
            if (p) p.textContent = clean ? `${timeGreetingPrefix()}, ${clean}` : `${timeGreetingPrefix()} — preview updates as you type`;
        },
        pickObTheme: function (tid) { _obDraft.theme = tid; applyFullAppTheme(tid); renderQuestion(); },
        pickObWall: function (wid) {
            _obDraft.wallpaper = wid;
            if (typeof global.applyCuratedWallpaper === 'function') global.applyCuratedWallpaper(wid);
            renderQuestion();
        },
        openWorkspaceGuide: openWorkspaceGuide,
        closeWorkspaceGuide: closeWorkspaceGuide,
        openTour: openWorkspaceGuide,
        applyTheme: applyFullAppTheme,
        syncSidebarAvatar: syncSidebarProfileAvatar,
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
        updateCreditMeter: updateCreditMeter,
        openByokRequiredModal: openByokRequiredModal,
        installDesktopApp: installDesktopApp,
        copyLaptopInstallLink: copyLaptopInstallLink,
        shareLaptopInstallLink: shareLaptopInstallLink,
        runSafeDeviceInfo: runSafeDeviceInfo,
        runSafeBrowserScreenCapture: runSafeBrowserScreenCapture,
    };

    global.openAdminSupportChat = openAdminChat;
    global.openUniversalPluginsHub = openPluginsModal;
    try { const _savedTheme = localStorage.getItem('aura_v40_theme'); if (_savedTheme) applyFullAppTheme(_savedTheme, false); } catch (_) {}
})(window);
