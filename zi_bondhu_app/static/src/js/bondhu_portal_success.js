/* global window, document, sessionStorage */
(function () {
    "use strict";

    const PDF_URL_KEY = "zi_bondhu_application_pdf_url";
    const PDF_FILENAME_KEY = "zi_bondhu_application_pdf_filename";

    function t(key) {
        if (!window.BondhuPortalI18n) {
            return "";
        }
        return window.BondhuPortalI18n.text(window.BondhuPortalI18n.getLang(), key);
    }

    function normalizePdfUrl(url) {
        if (!url) {
            return "";
        }
        // Prefer same-origin path so web.base.url mismatches (IP vs domain) do not break downloads.
        try {
            const parsed = new URL(url, window.location.origin);
            if (parsed.origin === window.location.origin) {
                return parsed.pathname + parsed.search;
            }
            // Absolute URL pointed at another host — still try same path on this origin.
            if (parsed.pathname.indexOf("/friend/media/portal/signup/") === 0) {
                return parsed.pathname + parsed.search;
            }
            return parsed.href;
        } catch (_err) {
            return url;
        }
    }

    function showPdfError(message) {
        let alertBox = document.getElementById("bondhu-success-alert");
        if (!alertBox) {
            const actions = document.querySelector(".bondhu-success-actions");
            alertBox = document.createElement("div");
            alertBox.id = "bondhu-success-alert";
            alertBox.className = "bondhu-alert error";
            if (actions && actions.parentNode) {
                actions.parentNode.insertBefore(alertBox, actions);
            } else {
                document.body.appendChild(alertBox);
            }
        }
        alertBox.textContent = message || t("error_pdf_download") || "Could not download the PDF.";
        alertBox.classList.add("error");
    }

    async function downloadPdf(url, filename) {
        const response = await fetch(url, {
            method: "GET",
            credentials: "same-origin",
            headers: { Accept: "application/pdf" },
        });
        if (!response.ok) {
            const detail = (await response.text()) || response.statusText;
            throw new Error(detail || "Could not download the PDF.");
        }
        const blob = await response.blob();
        const objectUrl = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = objectUrl;
        link.setAttribute("download", filename || "ZI-Bondhu-Application.pdf");
        link.rel = "noopener";
        link.style.display = "none";
        document.body.appendChild(link);
        link.click();
        link.remove();
        setTimeout(function () {
            URL.revokeObjectURL(objectUrl);
        }, 1000);
    }

    function setupApplicationPdfDownload() {
        const rawUrl = sessionStorage.getItem(PDF_URL_KEY);
        if (!rawUrl) {
            return;
        }
        const url = normalizePdfUrl(rawUrl);
        const filename =
            sessionStorage.getItem(PDF_FILENAME_KEY) || "ZI-Bondhu-Application.pdf";
        const downloadLink = document.getElementById("bondhu-download-pdf");
        if (!downloadLink) {
            return;
        }

        downloadLink.href = url;
        downloadLink.setAttribute("download", filename);
        downloadLink.style.display = "";
        downloadLink.setAttribute("aria-busy", "false");

        let pending = false;
        downloadLink.addEventListener("click", function (event) {
            event.preventDefault();
            if (pending) {
                return;
            }
            pending = true;
            downloadLink.setAttribute("aria-busy", "true");
            downloadPdf(url, filename)
                .catch(function (err) {
                    showPdfError(err && err.message ? err.message : t("error_pdf_download"));
                })
                .finally(function () {
                    pending = false;
                    downloadLink.setAttribute("aria-busy", "false");
                });
        });
    }

    function init() {
        if (window.BondhuPortalI18n) {
            const lang = window.BondhuPortalI18n.getLang();
            window.BondhuPortalI18n.applyLanguage(lang, {
                pageTitleKey: "success_page_title",
                skipAnimation: true,
            });
            window.BondhuPortalI18n.initLangSwitcher();
        }
        setupApplicationPdfDownload();
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", init);
    } else {
        init();
    }
})();
