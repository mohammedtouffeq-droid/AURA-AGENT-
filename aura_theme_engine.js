/**
 * AURA Unified Theme Engine (Single Source of Truth)
 * Eliminates conflicts between index.html presets, aura_v40_launch.js, and wallpaper overlays.
 */
(function (global) {
    'use strict';

    const THEMES = {
        obsidian:  { id: 'obsidian',  name: 'Obsidian Black',  bg: '#09090b', side: '#111114', card: '#18181c', fg: '#f4f4f5', border: 'rgba(255,255,255,0.22)', wpFilter: 'brightness(0.84) contrast(1.04)' },
        white:     { id: 'white',     name: 'Alabaster White', bg: '#f6f6f7', side: '#e9e9ec', card: '#ffffff', fg: '#111113', border: 'rgba(0,0,0,0.22)',       wpFilter: 'brightness(1.08) contrast(0.92)' },
        blue:      { id: 'blue',      name: 'Midnight Blue',   bg: '#070e1a', side: '#0c1629', card: '#111e35', fg: '#e2e8f0', border: 'rgba(147,197,253,0.28)', wpFilter: 'hue-rotate(195deg) saturate(1.15) brightness(0.85)' },
        graphite:  { id: 'graphite',  name: 'Graphite Slate',  bg: '#131417', side: '#1b1c21', card: '#22242a', fg: '#f4f4f5', border: 'rgba(255,255,255,0.22)', wpFilter: 'grayscale(0.35) brightness(0.86)' },
        emerald:   { id: 'emerald',   name: 'Deep Forest',     bg: '#060f0b', side: '#0b1812', card: '#11221a', fg: '#ecfdf5', border: 'rgba(110,231,183,0.28)', wpFilter: 'hue-rotate(120deg) saturate(1.15) brightness(0.84)' },
        champagne: { id: 'champagne', name: 'Warm Charcoal',   bg: '#0e0d0c', side: '#161412', card: '#1f1c19', fg: '#f5f2eb', border: 'rgba(253,230,138,0.24)', wpFilter: 'sepia(0.25) brightness(0.88)' },
        rose:      { id: 'rose',      name: 'Rose Pink',       bg: '#1a0b12', side: '#241019', card: '#2f1522', fg: '#fdf2f8', border: 'rgba(244,114,182,0.34)', wpFilter: 'hue-rotate(305deg) saturate(1.25) brightness(0.86)' },
        plum:      { id: 'plum',      name: 'Royal Plum',      bg: '#140b1a', side: '#1c1026', card: '#261633', fg: '#faf5ff', border: 'rgba(192,132,252,0.34)', wpFilter: 'hue-rotate(255deg) saturate(1.2) brightness(0.84)' },
        indigo:    { id: 'indigo',    name: 'Cyber Indigo',    bg: '#090b1a', side: '#101329', card: '#171c3b', fg: '#eef2ff', border: 'rgba(129,140,248,0.34)', wpFilter: 'hue-rotate(220deg) saturate(1.25) brightness(0.85)' },
        sunset:    { id: 'sunset',    name: 'Amber Sunset',    bg: '#180e08', side: '#24150c', card: '#301c10', fg: '#fff7ed', border: 'rgba(251,146,60,0.34)',  wpFilter: 'sepia(0.45) saturate(1.35) brightness(0.88)' }
    };

    const ALIAS = { matte: 'obsidian', cyan: 'blue' };

    function resolve(id) {
        const key = ALIAS[id] || id;
        return THEMES[key] || THEMES.obsidian;
    }

    function apply(themeId, persist) {
        if (!themeId) return null;
        const t = resolve(String(themeId).trim().toLowerCase());
        const root = document.documentElement;
        root.setAttribute('data-aura-theme', t.id);
        root.style.setProperty('--bg-primary', t.bg);
        root.style.setProperty('--bg-app', t.bg);
        root.style.setProperty('--bg-sidebar', t.side);
        root.style.setProperty('--bg-card', t.card);
        root.style.setProperty('--text-primary', t.fg);
        root.style.setProperty('--accent-gold', t.fg);
        root.style.setProperty('--border-focus', t.border);

        let st = document.getElementById('auraUnifiedThemeCss');
        if (!st) {
            st = document.createElement('style');
            st.id = 'auraUnifiedThemeCss';
            document.head.appendChild(st);
        }
        st.textContent = `
            html, body, .main-workspace { background-color: ${t.bg} !important; color: ${t.fg} !important; }
            .main-chat-viewport, #chatContainer { background-color: transparent !important; color: ${t.fg} !important; }
            .aura-wallpaper-layer::after { background: ${t.bg} !important; opacity: 0.42 !important; }
            .sidebar, aside.sidebar { background-color: ${t.side} !important; color: ${t.fg} !important; }
            .input-dock-card, .hero-chip, .composer-pill-btn { background-color: ${t.card}; color: ${t.fg}; }
        `;

        if (document.body) {
            document.body.style.backgroundColor = t.bg;
            document.body.style.color = t.fg;
        }
        const stage = document.getElementById('v43OnboardStage');
        if (stage) {
            stage.style.background = t.bg;
            stage.style.color = t.fg;
        }
        const wpLayer = document.querySelector('.aura-wallpaper-layer, #auraCustomWpHost');
        if (wpLayer) {
            wpLayer.style.filter = t.wpFilter;
        }

        if (persist !== false) {
            try {
                localStorage.setItem('aura_v40_theme', t.id);
                localStorage.setItem('aura_theme_preset', t.id);
            } catch (_) {}
        }
        return t;
    }

    function restoreSaved() {
        try {
            const saved = localStorage.getItem('aura_v40_theme') || localStorage.getItem('aura_theme_preset');
            if (saved && saved !== 'matte') {
                apply(saved, false);
            } else {
                document.documentElement.setAttribute('data-aura-theme', 'obsidian');
            }
        } catch (_) {
            document.documentElement.setAttribute('data-aura-theme', 'obsidian');
        }
    }

    global.AuraThemeEngine = {
        THEMES: THEMES,
        resolve: resolve,
        apply: apply,
        restoreSaved: restoreSaved
    };

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', restoreSaved);
    } else {
        restoreSaved();
    }
})(window);
