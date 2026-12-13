/**
 * BuildConnect — Core Application Client Interactions
 * Construction Materials Marketplace
 */

document.addEventListener('DOMContentLoaded', function () {
    initCompareBar();
    initCountdownTimers();
    initActiveNavHighlight();
});

/**
 * 1. Global Floating Compare Bar for Customers
 */
function initCompareBar() {
    const KEY = 'bc_compare_ids';

    function getCompareIds() {
        try {
            return JSON.parse(localStorage.getItem(KEY)) || [];
        } catch (e) {
            return [];
        }
    }

    function renderFloatingBar() {
        const ids = getCompareIds();
        let bar = document.getElementById('bc-floating-compare-bar');

        if (ids.length === 0) {
            if (bar) bar.remove();
            return;
        }

        if (!bar) {
            bar = document.createElement('div');
            bar.id = 'bc-floating-compare-bar';
            bar.className = 'position-fixed bottom-0 start-50 translate-middle-x mb-4 shadow-lg p-3 rounded-pill d-flex align-items-center gap-3 border border-warning';
            bar.style.cssText = 'z-index: 1090; background: #1e2328; color: #e2e8f0; backdrop-filter: blur(12px);';
            document.body.appendChild(bar);
        }

        bar.innerHTML = `
            <div class="d-flex align-items-center gap-2 ps-2">
                <span class="badge bg-warning text-dark fs-6 rounded-pill">${ids.length} / 3</span>
                <span class="fw-semibold small text-light">Items selected for comparison</span>
            </div>
            <div class="d-flex gap-2">
                <a href="/compare/?ids=${ids.join(',')}" class="btn btn-sm btn-orange rounded-pill px-3 fw-bold">
                    <i class="bi bi-layout-split me-1"></i>Compare Now
                </a>
                <button type="button" class="btn btn-sm btn-outline-secondary rounded-pill" id="bc-clear-compare">
                    <i class="bi bi-x-circle"></i> Clear
                </button>
            </div>
        `;

        document.getElementById('bc-clear-compare')?.addEventListener('click', function () {
            localStorage.removeItem(KEY);
            renderFloatingBar();
            document.querySelectorAll('.compare-btn').forEach(btn => {
                btn.classList.replace('btn-orange', 'btn-outline-secondary');
            });
            const link = document.getElementById('compare-link');
            if (link) link.classList.add('d-none');
        });
    }

    renderFloatingBar();
}

/**
 * 2. Real-time Countdown Timers for Active Reservations
 */
function initCountdownTimers() {
    const timers = document.querySelectorAll('[data-countdown-target]');
    if (!timers.length) return;

    function update() {
        const now = new Date().getTime();
        timers.forEach(timer => {
            const target = new Date(timer.getAttribute('data-countdown-target')).getTime();
            const diff = target - now;

            if (diff <= 0) {
                timer.innerHTML = '<span class="text-danger fw-bold">Expired</span>';
                return;
            }

            const hours = Math.floor(diff / (1000 * 60 * 60));
            const minutes = Math.floor((diff % (1000 * 60 * 60)) / (1000 * 60));
            const seconds = Math.floor((diff % (1000 * 60)) / 1000);

            timer.textContent = `${hours}h ${minutes}m ${seconds}s`;
        });
    }

    update();
    setInterval(update, 1000);
}

/**
 * 3. Highlights Active Sidebar Navigation Link
 */
function initActiveNavHighlight() {
    const currentPath = window.location.pathname;
    const navLinks = document.querySelectorAll('.bc-sidebar .nav-link');

    navLinks.forEach(link => {
        const href = link.getAttribute('href');
        if (href && (href === currentPath || (href !== '/' && currentPath.startsWith(href)))) {
            link.classList.add('active');
        }
    });
}
