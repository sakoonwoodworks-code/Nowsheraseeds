/* ==========================================================================
   Nowshera Seeds Corporation — Public Website interactions
   ========================================================================== */
(function () {
    'use strict';

    var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    /* ---------------- Sticky header ---------------- */
    var header = document.querySelector('.site-header');
    var backToTop = document.querySelector('.float-btn--top');

    function onScroll() {
        var y = window.scrollY || window.pageYOffset;
        if (header) header.classList.toggle('is-scrolled', y > 12);
        if (backToTop) backToTop.classList.toggle('is-visible', y > 560);
    }
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();

    /* ---------------- Mobile navigation ---------------- */
    var navToggle = document.querySelector('.nav-toggle');
    var mobileNav = document.getElementById('mobileNav');

    function setMobileNav(open) {
        if (!navToggle || !mobileNav) return;
        mobileNav.classList.toggle('is-open', open);
        navToggle.setAttribute('aria-expanded', String(open));
        navToggle.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
        navToggle.querySelector('.icon use').setAttribute('href', open ? '#i-close' : '#i-menu');
    }

    if (navToggle && mobileNav) {
        navToggle.addEventListener('click', function () {
            setMobileNav(!mobileNav.classList.contains('is-open'));
        });

        mobileNav.querySelectorAll('a').forEach(function (link) {
            link.addEventListener('click', function () {
                setMobileNav(false);
            });
        });
    }

    /* ---------------- Account dropdown ---------------- */
    var account = document.querySelector('.account');
    var accountToggle = document.querySelector('.account__toggle');
    var accountMenu = document.querySelector('.account__menu');

    function setAccountMenu(open) {
        if (!accountMenu) return;
        accountMenu.classList.toggle('is-open', open);
        if (accountToggle) accountToggle.setAttribute('aria-expanded', String(open));
    }

    if (accountToggle && accountMenu) {
        accountToggle.addEventListener('click', function (event) {
            event.stopPropagation();
            setAccountMenu(!accountMenu.classList.contains('is-open'));
        });

        document.addEventListener('click', function (event) {
            if (account && !account.contains(event.target)) setAccountMenu(false);
        });
    }

    document.addEventListener('keydown', function (event) {
        if (event.key !== 'Escape') return;
        setAccountMenu(false);
        setMobileNav(false);
    });

    /* ---------------- Flash messages ---------------- */
    document.querySelectorAll('.flash__close').forEach(function (btn) {
        btn.addEventListener('click', function () {
            var flash = btn.closest('.flash');
            if (flash) flash.remove();
        });
    });

    /* ---------------- Scroll reveal ---------------- */
    var revealItems = document.querySelectorAll('[data-reveal]');
    if (revealItems.length) {
        if (reduceMotion || !('IntersectionObserver' in window)) {
            revealItems.forEach(function (el) { el.classList.add('is-revealed'); });
        } else {
            var revealObserver = new IntersectionObserver(function (entries) {
                entries.forEach(function (entry) {
                    if (!entry.isIntersecting) return;
                    var el = entry.target;
                    var delay = parseInt(el.getAttribute('data-reveal-delay') || '0', 10);
                    window.setTimeout(function () { el.classList.add('is-revealed'); }, delay);
                    revealObserver.unobserve(el);
                });
            }, { threshold: 0.12, rootMargin: '0px 0px -40px 0px' });

            revealItems.forEach(function (el) { revealObserver.observe(el); });
        }
    }

    /* ---------------- Scroll spy for nav ---------------- */
    var navLinks = document.querySelectorAll('.main-nav__link[href^="#"]');
    var spySections = [];
    navLinks.forEach(function (link) {
        var section = document.querySelector(link.getAttribute('href'));
        if (section) spySections.push(section);
    });

    if (spySections.length && 'IntersectionObserver' in window) {
        var spy = new IntersectionObserver(function (entries) {
            entries.forEach(function (entry) {
                if (!entry.isIntersecting) return;
                navLinks.forEach(function (link) {
                    link.classList.toggle(
                        'is-active',
                        link.getAttribute('href') === '#' + entry.target.id
                    );
                });
            });
        }, { rootMargin: '-45% 0px -50% 0px', threshold: 0 });

        spySections.forEach(function (section) { spy.observe(section); });
    }

    /* ---------------- Back to top ---------------- */
    if (backToTop) {
        backToTop.addEventListener('click', function () {
            window.scrollTo({ top: 0, behavior: reduceMotion ? 'auto' : 'smooth' });
        });
    }

    /* ---------------- Seed catalogue: filter, search, load more -------- */
    var catalog = document.getElementById('catalogGrid');
    if (catalog) {
        var items = Array.prototype.slice.call(catalog.querySelectorAll('.catalog-item'));
        var chips = document.querySelectorAll('.chip[data-filter]');
        var searchInput = document.getElementById('catalogSearch');
        var searchClear = document.querySelector('.search__clear');
        var countShown = document.getElementById('catalogShown');
        var countTotal = document.getElementById('catalogTotal');
        var moreWrap = document.getElementById('catalogMore');
        var moreBtn = document.getElementById('loadMoreBtn');
        var moreLabel = document.getElementById('loadMoreLabel');
        var emptyState = document.getElementById('catalogEmpty');
        var resetBtn = document.getElementById('catalogReset');
        var catalogSection = document.getElementById('seed-catalog');
        var cottonSubfilters = document.getElementById('cottonSubfilters');
        var subChips = document.querySelectorAll('.chip[data-subfilter]');
        var activeCategory = 'all';
        var activeSubfilter = 'all';
        var query = '';
        var limit = 12;
        var step = 12;

        if (countTotal) countTotal.textContent = String(items.length);

        function matches(item) {
            if (activeCategory !== 'all') {
                if (item.getAttribute('data-category') !== activeCategory) {
                    return false;
                }
                if (activeCategory === 'cotton' && activeSubfilter !== 'all') {
                    if (item.getAttribute('data-sub-type') !== activeSubfilter) {
                        return false;
                    }
                }
            }
            if (!query) return true;
            var haystack = (item.getAttribute('data-query') || item.getAttribute('data-search') || item.textContent || '').toLowerCase();
            return query.split(/\s+/).every(function (word) {
                return haystack.indexOf(word) !== -1;
            });
        }

        function applyFilters(keepLimit) {
            if (!keepLimit) limit = step;
            var matching = 0;
            var shown = 0;

            items.forEach(function (item) {
                var isMatch = matches(item);
                if (isMatch) {
                    matching += 1;
                    if (shown < limit) {
                        item.hidden = false;
                        shown += 1;
                    } else {
                        item.hidden = true;
                    }
                } else {
                    item.hidden = true;
                }
            });

            if (countShown) countShown.textContent = String(shown);

            if (emptyState) emptyState.classList.toggle('is-visible', matching === 0);
            if (moreWrap) moreWrap.style.display = matching > limit ? 'flex' : 'none';

            if (moreLabel && matching > limit) {
                var remaining = matching - shown;
                moreLabel.textContent = 'Show ' + Math.min(step, remaining) + ' more ' +
                    (remaining === 1 ? 'variety' : 'varieties');
            }
        }

        chips.forEach(function (chip) {
            chip.addEventListener('click', function () {
                activeCategory = chip.getAttribute('data-filter');
                chips.forEach(function (c) {
                    var selected = c === chip;
                    c.classList.toggle('is-active', selected);
                    c.setAttribute('aria-pressed', String(selected));
                });
                if (cottonSubfilters) {
                    cottonSubfilters.style.display = (activeCategory === 'cotton') ? 'flex' : 'none';
                    if (activeCategory !== 'cotton') {
                        activeSubfilter = 'all';
                        subChips.forEach(function (sc) {
                            var isAll = sc.getAttribute('data-subfilter') === 'all';
                            sc.classList.toggle('is-active', isAll);
                            sc.setAttribute('aria-pressed', String(isAll));
                        });
                    }
                }
                applyFilters(false);
            });
        });

        subChips.forEach(function (sc) {
            sc.addEventListener('click', function () {
                activeSubfilter = sc.getAttribute('data-subfilter');
                subChips.forEach(function (c) {
                    var selected = c === sc;
                    c.classList.toggle('is-active', selected);
                    c.setAttribute('aria-pressed', String(selected));
                });
                applyFilters(false);
            });
        });

        document.querySelectorAll('[data-catalog-filter]').forEach(function (card) {
            card.addEventListener('click', function (event) {
                event.preventDefault();
                var category = card.getAttribute('data-catalog-filter');
                var targetChip = document.querySelector('.chip[data-filter="' + category + '"]');
                if (targetChip) targetChip.click();
                if (catalogSection) {
                    catalogSection.scrollIntoView({
                        behavior: reduceMotion ? 'auto' : 'smooth',
                        block: 'start'
                    });
                }
            });
        });

        function setQuery(value) {
            query = (value || '').trim().toLowerCase();
            if (searchClear) searchClear.classList.toggle('is-visible', query.length > 0);
            applyFilters(false);
        }

        if (searchInput) {
            var searchTimer = null;
            searchInput.addEventListener('input', function () {
                window.clearTimeout(searchTimer);
                var value = searchInput.value;
                searchTimer = window.setTimeout(function () { setQuery(value); }, 140);
            });
        }

        if (searchClear) {
            searchClear.addEventListener('click', function () {
                if (searchInput) {
                    searchInput.value = '';
                    searchInput.focus();
                }
                setQuery('');
            });
        }

        if (moreBtn) {
            moreBtn.addEventListener('click', function () {
                limit += step;
                applyFilters(true);
            });
        }

        if (resetBtn) {
            resetBtn.addEventListener('click', function () {
                if (searchInput) searchInput.value = '';
                if (searchClear) searchClear.classList.remove('is-visible');
                query = '';
                activeCategory = 'all';
                activeSubfilter = 'all';
                chips.forEach(function (c) {
                    var selected = c.getAttribute('data-filter') === 'all';
                    c.classList.toggle('is-active', selected);
                    c.setAttribute('aria-pressed', String(selected));
                });
                subChips.forEach(function (sc) {
                    var isAll = sc.getAttribute('data-subfilter') === 'all';
                    sc.classList.toggle('is-active', isAll);
                    sc.setAttribute('aria-pressed', String(isAll));
                });
                if (cottonSubfilters) cottonSubfilters.style.display = 'none';
                applyFilters(false);
            });
        }

        applyFilters(false);
    }

    /* ---------------- Pre-fill the inquiry form ---------------- */
    window.setInquiryCrop = function (cropName, detail) {
        var select = document.getElementById('cropInterestSelect');
        if (!select) return;

        var value = detail ? cropName + ' (' + detail + ')' : cropName;
        var match = null;
        Array.prototype.forEach.call(select.options, function (option) {
            if (match) return;
            if (option.value.toLowerCase() === value.toLowerCase() ||
                option.value.toLowerCase().indexOf(cropName.toLowerCase()) !== -1) {
                match = option;
            }
        });

        if (!match) {
            match = new Option(value, value, true, true);
            var group = select.querySelector('optgroup[data-custom-group]');
            if (group) {
                group.appendChild(match);
            } else {
                select.add(match);
            }
        }
        select.value = match.value;

        var contact = document.getElementById('contact');
        if (contact) {
            contact.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' });
        }
        window.setTimeout(function () {
            var nameField = document.getElementById('inquiryName');
            if (nameField) nameField.focus({ preventScroll: true });
        }, reduceMotion ? 0 : 520);
    };

    document.querySelectorAll('[data-inquire]').forEach(function (btn) {
        btn.addEventListener('click', function () {
            window.setInquiryCrop(
                btn.getAttribute('data-inquire'),
                btn.getAttribute('data-inquire-detail') || ''
            );
        });
    });

    /* ---------------- FAQ: single open item ---------------- */
    var faqItems = document.querySelectorAll('.faq-item');
    faqItems.forEach(function (item) {
        item.addEventListener('toggle', function () {
            if (!item.open) return;
            faqItems.forEach(function (other) {
                if (other !== item) other.open = false;
            });
        });
    });

    /* ---------------- Simple form enhancements ---------------- */
    ['inquiryPhone', 'feedbackPhone'].forEach(function (id) {
        var phoneField = document.getElementById(id);
        if (!phoneField) return;
        phoneField.addEventListener('input', function () {
            var cleaned = phoneField.value.replace(/[^\d+\-\s()]/g, '');
            if (cleaned !== phoneField.value) phoneField.value = cleaned;
        });
    });

    /* ---------------- Star rating ---------------- */
    var ratingInputs = document.querySelectorAll('.rating-stars input[name="rating"]');
    var ratingHint = document.getElementById('ratingHint');

    function updateRatingHint(value) {
        if (ratingHint) ratingHint.textContent = value + ' out of 5';
    }

    ratingInputs.forEach(function (input) {
        input.addEventListener('change', function () {
            updateRatingHint(input.value);
        });
    });

    if (ratingInputs.length) {
        var checkedRating = document.querySelector('.rating-stars input[name="rating"]:checked');
        if (checkedRating) updateRatingHint(checkedRating.value);
    }

    /* ---------------- Theme Switcher (Dark / Light) ---------------- */
    var themeToggles = document.querySelectorAll('.theme-toggle');
    var themePillStatuses = document.querySelectorAll('.theme-toggle__status');

    function getPreferredTheme() {
        var saved = null;
        try {
            saved = localStorage.getItem('ns_theme');
        } catch (e) {}
        if (saved === 'dark' || saved === 'light') return saved;
        return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches
            ? 'dark'
            : 'light';
    }

    function applyTheme(theme, persist) {
        document.documentElement.setAttribute('data-theme', theme);
        if (persist) {
            try {
                localStorage.setItem('ns_theme', theme);
            } catch (e) {}
        }
        var isDark = theme === 'dark';
        themeToggles.forEach(function (btn) {
            var title = isDark ? 'Switch to light theme' : 'Switch to dark theme';
            btn.setAttribute('title', title);
            btn.setAttribute('aria-label', title);
            btn.setAttribute('aria-pressed', String(isDark));
        });
        themePillStatuses.forEach(function (statusEl) {
            statusEl.textContent = isDark ? 'Dark Mode' : 'Light Mode';
        });
    }

    var initialTheme = document.documentElement.getAttribute('data-theme') || getPreferredTheme();
    applyTheme(initialTheme, false);

    themeToggles.forEach(function (btn) {
        btn.addEventListener('click', function () {
            var currentTheme = document.documentElement.getAttribute('data-theme') || 'light';
            var nextTheme = currentTheme === 'dark' ? 'light' : 'dark';
            applyTheme(nextTheme, true);
        });
    });

    if (window.matchMedia) {
        try {
            window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', function (e) {
                var saved = null;
                try {
                    saved = localStorage.getItem('ns_theme');
                } catch (err) {}
                if (!saved) {
                    applyTheme(e.matches ? 'dark' : 'light', false);
                }
            });
        } catch (e) {}
    }
})();
