'use strict';

(function () {
    function initMobileNav() {
        const toggleBtn = document.getElementById('pm-menu-toggle');
        const drawer = document.getElementById('pm-mobile-drawer');
        if (!toggleBtn || !drawer) {
            return;
        }

        function setOpen(open) {
            toggleBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
            toggleBtn.classList.toggle('is-open', open);
            drawer.hidden = !open;
        }

        toggleBtn.addEventListener('click', function (event) {
            event.stopPropagation();
            const isOpen = toggleBtn.getAttribute('aria-expanded') === 'true';
            setOpen(!isOpen);
        });

        document.addEventListener('click', function (event) {
            if (drawer.hidden) {
                return;
            }
            const header = document.getElementById('header');
            if (header && !header.contains(event.target)) {
                setOpen(false);
            }
        });

        document.addEventListener('keydown', function (event) {
            if (event.key === 'Escape' && !drawer.hidden) {
                setOpen(false);
                toggleBtn.focus();
            }
        });

        window.addEventListener('resize', function () {
            if (window.innerWidth > 1200 && !drawer.hidden) {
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
