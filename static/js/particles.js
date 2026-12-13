/**
 * BuildConnect Ambient Construction Particles
 * Lightweight, GPU-accelerated atmospheric particles for dashboard & internal pages.
 * Simulates micro-sparks, steel flecks, and mortar dust floating gently in 3D space.
 * Respects prefers-reduced-motion and tab visibility.
 */
(function () {
    'use strict';

    // Skip on landing page (handled by Three.js) or if reduced motion is requested
    if (document.body.classList.contains('landing-page')) return;
    if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;

    function initConstructionParticles() {
        const targetContainer = document.querySelector('.bc-main') || document.querySelector('.bc-auth-wrap') || document.body;
        if (!targetContainer) return;

        // Ensure container position relative
        const computedStyle = window.getComputedStyle(targetContainer);
        if (computedStyle.position === 'static') {
            targetContainer.style.position = 'relative';
        }

        // Particle canvas wrapper
        const wrap = document.createElement('div');
        wrap.className = 'bc-particles-wrap';
        wrap.setAttribute('aria-hidden', 'true');
        wrap.style.cssText = `
            position: absolute;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            min-height: 100vh;
            pointer-events: none;
            overflow: hidden;
            z-index: 0;
            opacity: 0.85;
        `;

        // Inject dynamic keyframes if not already present
        if (!document.getElementById('bc-particles-styles')) {
            const style = document.createElement('style');
            style.id = 'bc-particles-styles';
            style.textContent = `
                @keyframes bcFloatUp {
                    0% {
                        transform: translate3d(0, 0, 0) rotate(0deg);
                        opacity: 0;
                    }
                    15% {
                        opacity: var(--p-op);
                    }
                    85% {
                        opacity: var(--p-op);
                    }
                    100% {
                        transform: translate3d(var(--p-dx), var(--p-dy), 0) rotate(var(--p-rot));
                        opacity: 0;
                    }
                }
                .bc-particle-item {
                    position: absolute;
                    will-change: transform, opacity;
                    animation: bcFloatUp var(--p-dur) linear infinite;
                    animation-delay: var(--p-delay);
                }
            `;
            document.head.appendChild(style);
        }

        const particleCount = window.innerWidth < 768 ? 16 : 32;
        const fragment = document.createDocumentFragment();

        const colors = [
            'rgba(244, 119, 0, 0.28)',   // Vibrant orange spark
            'rgba(244, 119, 0, 0.16)',   // Muted orange
            'rgba(255, 170, 50, 0.22)',  // Warm amber fleck
            'rgba(148, 163, 184, 0.14)', // Steel / rebar sliver
            'rgba(226, 232, 240, 0.10)'  // Concrete dust
        ];

        for (let i = 0; i < particleCount; i++) {
            const p = document.createElement('div');
            p.className = 'bc-particle-item';

            const startX = Math.random() * 100;
            const startY = Math.random() * 100;
            const size = Math.random() < 0.25 ? Math.floor(Math.random() * 3 + 6) : Math.floor(Math.random() * 3 + 2); // 2-4px or 6-8px
            const isSliver = Math.random() < 0.2;
            const width = isSliver ? size * 0.4 : size;
            const height = isSliver ? size * 2.8 : size;
            const borderRadius = isSliver ? '1px' : (Math.random() < 0.5 ? '50%' : '1px');
            const color = colors[Math.floor(Math.random() * colors.length)];
            const duration = (Math.random() * 14 + 14).toFixed(1) + 's';
            const delay = (Math.random() * -20).toFixed(1) + 's';
            const dx = (Math.random() * 80 - 40).toFixed(0) + 'px';
            const dy = '-' + (Math.random() * 200 + 150).toFixed(0) + 'px';
            const rot = (Math.random() * 360 - 180).toFixed(0) + 'deg';
            const maxOp = (Math.random() * 0.4 + 0.3).toFixed(2);

            p.style.left = startX + '%';
            p.style.top = startY + '%';
            p.style.width = width + 'px';
            p.style.height = height + 'px';
            p.style.backgroundColor = color;
            p.style.borderRadius = borderRadius;
            if (color.includes('244, 119, 0')) {
                p.style.boxShadow = `0 0 6px ${color}`;
            }
            p.style.setProperty('--p-dur', duration);
            p.style.setProperty('--p-delay', delay);
            p.style.setProperty('--p-dx', dx);
            p.style.setProperty('--p-dy', dy);
            p.style.setProperty('--p-rot', rot);
            p.style.setProperty('--p-op', maxOp);

            fragment.appendChild(p);
        }

        wrap.appendChild(fragment);
        targetContainer.insertBefore(wrap, targetContainer.firstChild);

        // Pause animation when tab is inactive to preserve CPU / battery
        document.addEventListener('visibilitychange', function () {
            if (document.hidden) {
                wrap.style.animationPlayState = 'paused';
            } else {
                wrap.style.animationPlayState = 'running';
            }
        });
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initConstructionParticles);
    } else {
        initConstructionParticles();
    }
})();
