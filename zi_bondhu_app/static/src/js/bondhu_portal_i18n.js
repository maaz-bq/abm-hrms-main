/* global window, document, localStorage */
(function () {
    "use strict";

    const LANG_KEY = "zi_bondhu_portal_lang";
    const DEFAULT_LANG = "bn";
    const TRANSITION_MS = 240;

    function getStoredLang() {
        const stored = localStorage.getItem(LANG_KEY);
        if (stored === "en" || stored === "bn") {
            return stored;
        }
        return DEFAULT_LANG;
    }

    function setStoredLang(lang) {
        localStorage.setItem(LANG_KEY, lang);
    }

    function getContent(lang) {
        const packs = window.BONDHU_PORTAL_CONTENT || {};
        return packs[lang] || packs.en || {};
    }

    function text(lang, key) {
        const content = getContent(lang);
        if (content[key] !== undefined) {
            return content[key];
        }
        const fallback = getContent("en");
        return fallback[key] || "";
    }

    function applyLanguageContent(lang, options) {
        const content = getContent(lang);
        const opts = options || {};
        document.documentElement.lang = lang === "bn" ? "bn" : "en";

        const titleKey = opts.pageTitleKey || "page_title";
        if (content[titleKey]) {
            document.title = content[titleKey];
        }

        document.querySelectorAll("[data-i18n]").forEach((el) => {
            const key = el.getAttribute("data-i18n");
            const value = content[key];
            if (value === undefined) {
                return;
            }
            el.textContent = value;
        });

        document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
            const key = el.getAttribute("data-i18n-placeholder");
            const value = content[key];
            if (value !== undefined) {
                el.placeholder = value;
            }
        });

        document.querySelectorAll(".bondhu-lang-btn").forEach((btn) => {
            btn.classList.toggle("active", btn.dataset.lang === lang);
        });
    }

    function applyLanguage(lang, options) {
        const opts = options || {};
        const body = document.body;
        const canAnimate =
            !opts.skipAnimation &&
            body &&
            body.classList.contains("bondhu-portal-body");

        if (!canAnimate) {
            applyLanguageContent(lang, opts);
            if (opts.onComplete) {
                opts.onComplete(lang);
            }
            return;
        }

        body.classList.add("bondhu-lang-switching");
        window.setTimeout(() => {
            applyLanguageContent(lang, opts);
            body.classList.remove("bondhu-lang-switching");
            if (opts.onComplete) {
                opts.onComplete(lang);
            }
        }, TRANSITION_MS);
    }

    function initLangSwitcher(onChange) {
        document.querySelectorAll(".bondhu-lang-btn").forEach((btn) => {
            btn.addEventListener("click", () => {
                const lang = btn.dataset.lang;
                if (!lang || lang === getStoredLang()) {
                    return;
                }
                setStoredLang(lang);
                applyLanguage(lang, {
                    onComplete: () => {
                        if (onChange) {
                            onChange(lang);
                        }
                    },
                });
            });
        });
    }

    window.BondhuPortalI18n = {
        LANG_KEY,
        DEFAULT_LANG,
        TRANSITION_MS,
        getLang: getStoredLang,
        setLang: setStoredLang,
        text,
        applyLanguage,
        initLangSwitcher,
    };
})();
