'use strict';

(function () {
    function initMobileNav() {
        const toggleBtn = document.getElementById('pm-menu-toggle');
        const drawer = document.getElementById('pm-mobile-drawer');
        const backdrop = document.getElementById('pm-drawer-backdrop');
        if (!toggleBtn || !drawer) {
            return;
        }

        function setOpen(open) {
            toggleBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
            toggleBtn.classList.toggle('is-open', open);
            drawer.classList.toggle('is-open', open);
            drawer.setAttribute('aria-hidden', open ? 'false' : 'true');
            if ('inert' in drawer) {
                drawer.inert = !open;
            }
            if (backdrop) {
                backdrop.classList.toggle('is-open', open);
            }
        }

        setOpen(false);

        toggleBtn.addEventListener('click', function (event) {
            event.stopPropagation();
            const isOpen = toggleBtn.getAttribute('aria-expanded') === 'true';
            setOpen(!isOpen);
        });

        if (backdrop) {
            backdrop.addEventListener('click', function () {
                setOpen(false);
            });
        }

        drawer.querySelectorAll('a').forEach(function (link) {
            link.addEventListener('click', function () {
                setOpen(false);
            });
        });

        document.addEventListener('click', function (event) {
            if (!drawer.classList.contains('is-open')) {
                return;
            }
            const header = document.getElementById('header');
            if (header && !header.contains(event.target)) {
                setOpen(false);
            }
        });

        document.addEventListener('keydown', function (event) {
            if (event.key === 'Escape' && drawer.classList.contains('is-open')) {
                setOpen(false);
                toggleBtn.focus();
            }
        });

        window.addEventListener('resize', function () {
            if (window.innerWidth > 1180 && drawer.classList.contains('is-open')) {
                setOpen(false);
            }
        });
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initMobileNav);
    } else {
        initMobileNav();
    }
})();
