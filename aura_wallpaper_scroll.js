/**
 * AURA Scroll-Linked Living Wallpaper Engine (60fps Parallax + Depth Zoom)
 * Smoothly animates curated and custom uploaded image/video wallpapers as you scroll chats.
 */
(function (global) {
    'use strict';

    let targetProgress = 0;
    let currentProgress = 0;
    let rafId = null;

    function isReducedMotion() {
        return Boolean(global.matchMedia && global.matchMedia('(prefers-reduced-motion: reduce)').matches);
    }

    function getMotionStrength() {
        const rng = document.getElementById('wallpaperScrollMotionRange');
        const val = rng ? parseFloat(rng.value) : 1.0;
        return Number.isFinite(val) ? Math.max(0.2, Math.min(2.0, val)) : 1.0;
    }

    function tick() {
        const diff = targetProgress - currentProgress;
        currentProgress += diff * 0.12;

        const targets = document.querySelectorAll('.aura-wallpaper-layer, #auraCustomWpHost > img, #auraCustomWpHost > video');
        if (targets.length && !isReducedMotion()) {
            const strength = getMotionStrength();
            const shiftY = -(currentProgress * 28 * strength);
            const scale = 1.06 + (currentProgress * 0.05 * strength);
            const transform = `translate3d(0, ${shiftY.toFixed(2)}px, 0) scale(${scale.toFixed(4)})`;
            targets.forEach(el => {
                el.style.transform = transform;
                el.style.willChange = 'transform';
            });
        }

        if (Math.abs(diff) > 0.0008) {
            rafId = global.requestAnimationFrame(tick);
        } else {
            rafId = null;
        }
    }

    function onScroll() {
        const container = document.getElementById('chatContainer');
        if (!container) return;
        const maxScroll = Math.max(1, container.scrollHeight - container.clientHeight);
        targetProgress = Math.max(0, Math.min(1, container.scrollTop / maxScroll));
        if (!rafId) {
            rafId = global.requestAnimationFrame(tick);
        }
    }

    function init() {
        const container = document.getElementById('chatContainer');
        if (container && !container.dataset.auraScrollWpBound) {
            container.dataset.auraScrollWpBound = '1';
            container.addEventListener('scroll', onScroll, { passive: true });
        }
    }

    global.AuraWallpaperScroll = { init: init, refresh: onScroll };
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})(window);
