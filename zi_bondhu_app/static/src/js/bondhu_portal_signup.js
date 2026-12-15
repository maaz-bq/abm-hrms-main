/* global window, document, fetch, localStorage, crypto, FileReader, URLSearchParams, BondhuPortalI18n */

(function () {
    "use strict";

    const MAX_IMAGE_BYTES = 5 * 1024 * 1024;

    let companySelect;
    let divisionSelect;
    let districtSelect;
    let upazilaSelect;
    let postcodeSelect;

    const ASCII_PRINTABLE_RE = /^[\x00-\x7F]*$/;
    const ASCII_EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    const ASCII_PHONE_RE = /^[0-9+\s\-()]+$/;
    const ASCII_NID_RE = /^\d{10}$|^\d{13}$|^\d{17}$/;

    function isAsciiPrintable(value) {
        return ASCII_PRINTABLE_RE.test(value);
    }

    function validateAsciiEmail(email) {
        if (!email) {
            return "";
        }
        if (!isAsciiPrintable(email)) {
            return t("error_email_ascii_only");
        }
        if (!ASCII_EMAIL_RE.test(email)) {
            return t("error_email_invalid");
        }
        return "";
    }

    function validateAsciiPhone(phone, requiredMessage) {
        if (!phone) {
            return requiredMessage || "";
        }
        if (!isAsciiPrintable(phone)) {
            return t("error_phone_ascii_only");
        }
        if (!ASCII_PHONE_RE.test(phone)) {
            return t("error_phone_digits_only");
        }
        const digits = phone.replace(/\D/g, "");
        if (digits.length < 10) {
            return t("error_phone_invalid");
        }
        return "";
    }

    function validateAsciiNid(nid, requiredMessage, lengthMessage) {
        if (!nid) {
            return requiredMessage || t("error_nid_required");
        }
        if (!isAsciiPrintable(nid)) {
            return t("error_nid_ascii_only");
        }
        if (!ASCII_NID_RE.test(nid)) {
            return lengthMessage || t("error_nid_invalid_length");
        }
        return "";
    }

    function qs(selector, root) {
        return (root || document).querySelector(selector);
    }

    function qsa(selector, root) {
        return Array.from((root || document).querySelectorAll(selector));
    }

    function currentLang() {
        return BondhuPortalI18n ? BondhuPortalI18n.getLang() : "en";
    }

    function t(key) {
        return BondhuPortalI18n ? BondhuPortalI18n.text(currentLang(), key) : "";
    }

    function showAlert(message) {
        const alert = qs("#bondhu-alert");
        if (!alert) {
            return;
        }
        alert.textContent = message;
        alert.className = "bondhu-alert error";
        alert.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }

    function clearAlert() {
        const alert = qs("#bondhu-alert");
        if (!alert) {
            return;
        }
        alert.textContent = "";
        alert.className = "bondhu-alert";
    }

    function refreshActiveAlert() {
        const alert = qs("#bondhu-alert");
        if (!alert || !alert.classList.contains("error") || !alert.textContent) {
            return;
        }
        const error = validateForm();
        if (error) {
            showAlert(error);
        } else {
            clearAlert();
        }
    }

    function getWebDeviceId() {
        const key = "zi_bondhu_web_device_id";
        let deviceId = localStorage.getItem(key);
        if (!deviceId) {
            deviceId = "web-portal-" + (crypto.randomUUID ? crypto.randomUUID() : String(Date.now()));
            localStorage.setItem(key, deviceId);
        }
        return deviceId;
    }

    async function fetchLocations(path, params) {
        const query = new URLSearchParams(params || {});
        query.set("lang", currentLang());
        const url = path + "?" + query.toString();
        const response = await fetch(url, {
            method: "GET",
            headers: { Accept: "application/json" },
        });
        if (!response.ok) {
            throw new Error("Could not load locations.");
        }
        const rows = await response.json();
        if (!Array.isArray(rows)) {
            throw new Error("Could not load locations.");
        }
        return rows;
    }

    function setSelectOptions(select, rows, placeholder) {
        select.innerHTML = "";
        const empty = document.createElement("option");
        empty.value = "";
        empty.textContent = placeholder;
        select.appendChild(empty);
        rows.forEach((row) => {
            const option = document.createElement("option");
            option.value = String(row.id);
            option.textContent = row.name;
            select.appendChild(option);
        });
    }

    function readFileAsBase64(file) {
        return new Promise((resolve, reject) => {
            if (!file) {
                resolve(false);
                return;
            }
            if (file.size > MAX_IMAGE_BYTES) {
                reject(new Error(t("error_file_too_large")));
                return;
            }
            const reader = new FileReader();
            reader.onload = () => {
                const result = reader.result || "";
                const base64 = String(result).split(",")[1] || "";
                resolve(base64);
            };
            reader.onerror = () => reject(new Error(t("error_file_read")));
            reader.readAsDataURL(file);
        });
    }

    function ensureLightbox() {
        let lightbox = qs("#bondhu-lightbox");
        if (lightbox) {
            return lightbox;
        }
        lightbox = document.createElement("div");
        lightbox.id = "bondhu-lightbox";
        lightbox.className = "bondhu-lightbox";
        lightbox.setAttribute("role", "dialog");
        lightbox.setAttribute("aria-modal", "true");
        lightbox.innerHTML =
            '<div class="bondhu-lightbox-dialog">' +
            '<button type="button" class="bondhu-lightbox-close" aria-label="' +
            t("lightbox_close") +
            '">×</button>' +
            '<img alt=""/>' +
            "</div>";
        document.body.appendChild(lightbox);

        function closeLightbox() {
            lightbox.classList.remove("open");
            const img = qs("img", lightbox);
            if (img) {
                img.removeAttribute("src");
            }
        }

        lightbox.addEventListener("click", (event) => {
            if (event.target === lightbox) {
                closeLightbox();
            }
        });
        qs(".bondhu-lightbox-close", lightbox).addEventListener("click", closeLightbox);
        document.addEventListener("keydown", (event) => {
            if (event.key === "Escape" && lightbox.classList.contains("open")) {
                closeLightbox();
            }
        });
        return lightbox;
    }

    function openLightbox(imageUrl) {
        if (!imageUrl) {
            return;
        }
        const lightbox = ensureLightbox();
        const img = qs("img", lightbox);
        const closeBtn = qs(".bondhu-lightbox-close", lightbox);
        img.src = imageUrl;
        if (closeBtn) {
            closeBtn.setAttribute("aria-label", t("lightbox_close"));
        }
        lightbox.classList.add("open");
    }

    function ensureUploadActions(box) {
        let actions = qs(".bondhu-upload-actions", box);
        if (actions) {
            return actions;
        }
        actions = document.createElement("div");
        actions.className = "bondhu-upload-actions";

        const previewBtn = document.createElement("button");
        previewBtn.type = "button";
        previewBtn.className = "bondhu-upload-btn bondhu-upload-preview-btn";
        previewBtn.setAttribute("data-i18n", "upload_preview");
        previewBtn.textContent = t("upload_preview");

        const changeBtn = document.createElement("button");
        changeBtn.type = "button";
        changeBtn.className = "bondhu-upload-btn bondhu-upload-change-btn";
        changeBtn.setAttribute("data-i18n", "upload_change");
        changeBtn.textContent = t("upload_change");

        actions.appendChild(previewBtn);
        actions.appendChild(changeBtn);
        box.appendChild(actions);
        return actions;
    }

    function syncUploadActionLabels(box) {
        const previewBtn = qs(".bondhu-upload-preview-btn", box);
        const changeBtn = qs(".bondhu-upload-change-btn", box);
        if (previewBtn) {
            previewBtn.textContent = t("upload_preview");
        }
        if (changeBtn) {
            changeBtn.textContent = t("upload_change");
        }
    }

    function setupProfileUpload() {
        const box = qs("#bondhu-profile-box");
        const input = qs("#bondhu-profile");
        const preview = qs("#bondhu-profile-preview");
        const placeholder = qs("#bondhu-profile-placeholder");
        if (!box || !input) {
            return;
        }
        const actions = ensureUploadActions(box);
        const previewBtn = qs(".bondhu-upload-preview-btn", actions);
        const changeBtn = qs(".bondhu-upload-change-btn", actions);

        box.addEventListener("click", (event) => {
            if (event.target.closest(".bondhu-upload-btn")) {
                return;
            }
            input.click();
        });
        previewBtn.addEventListener("click", (event) => {
            event.preventDefault();
            event.stopPropagation();
            openLightbox(preview && preview.getAttribute("src"));
        });
        changeBtn.addEventListener("click", (event) => {
            event.preventDefault();
            event.stopPropagation();
            input.click();
        });
        input.addEventListener("change", () => {
            const file = input.files && input.files[0];
            if (!file) {
                box.classList.remove("has-file");
                preview.style.display = "none";
                placeholder.style.display = "";
                preview.removeAttribute("src");
                return;
            }
            box.classList.add("has-file");
            preview.src = URL.createObjectURL(file);
            preview.style.display = "block";
            placeholder.style.display = "none";
            syncUploadActionLabels(box);
        });
    }

    function setupUploadBoxes() {
        qsa(".bondhu-upload:not(.bondhu-profile-upload)").forEach((box) => {
            const input = qs("input[type=file]", box);
            if (!input) {
                return;
            }
            let preview = qs(".bondhu-upload-preview", box);
            const actions = ensureUploadActions(box);
            const previewBtn = qs(".bondhu-upload-preview-btn", actions);
            const changeBtn = qs(".bondhu-upload-change-btn", actions);

            box.addEventListener("click", (event) => {
                if (event.target.closest(".bondhu-upload-btn")) {
                    return;
                }
                input.click();
            });
            previewBtn.addEventListener("click", (event) => {
                event.preventDefault();
                event.stopPropagation();
                const img = qs(".bondhu-upload-preview", box);
                openLightbox(img && img.getAttribute("src"));
            });
            changeBtn.addEventListener("click", (event) => {
                event.preventDefault();
                event.stopPropagation();
                input.click();
            });
            input.addEventListener("change", () => {
                const file = input.files && input.files[0];
                if (!file) {
                    box.classList.remove("has-file");
                    if (preview) {
                        preview.remove();
                        preview = null;
                    }
                    return;
                }
                box.classList.add("has-file");
                if (!preview) {
                    preview = document.createElement("img");
                    preview.className = "bondhu-upload-preview";
                    box.insertBefore(preview, actions);
                }
                preview.src = URL.createObjectURL(file);
                syncUploadActionLabels(box);
            });
        });
    }

    function getSelectedRoles() {
        return qsa('input[name="friend_role"]:checked').map((input) => input.value);
    }

    function syncRoleCards() {
        qsa(".bondhu-role-card").forEach((card) => {
            const input = qs('input[type="checkbox"]', card);
            card.classList.toggle("selected", Boolean(input && input.checked));
        });
    }

    function setupRoleCards() {
        qsa('input[name="friend_role"]').forEach((input) => {
            input.addEventListener("change", syncRoleCards);
        });
        syncRoleCards();
    }

    function fieldValue(id) {
        const field = qs("#" + id);
        return field ? field.value.trim() : "";
    }

    function validateForm() {
        if (!getSelectedRoles().length) {
            return t("error_role_required");
        }
        if (!fieldValue("bondhu-name")) {
            return t("error_name_required");
        }
        const email = fieldValue("bondhu-email");
        const phone = fieldValue("bondhu-phone");
        if (!email && !phone) {
            return t("error_email_or_phone_required");
        }
        const emailError = validateAsciiEmail(email);
        if (emailError) {
            return emailError;
        }
        const phoneError = validateAsciiPhone(phone);
        if (phoneError) {
            return phoneError;
        }
        const password = fieldValue("bondhu-password");
        const confirm = fieldValue("bondhu-password-confirm");
        if (password.length < 8) {
            return t("error_password_length");
        }
        if (password !== confirm) {
            return t("error_password_mismatch");
        }

        const nidError = validateAsciiNid(fieldValue("bondhu-nid"));
        if (nidError) {
            return nidError;
        }
        const requiredUploads = [
            "bondhu-nid-front",
            "bondhu-nid-back",
            "bondhu-nominee-nid-front",
            "bondhu-nominee-nid-back",
        ];
        for (const uploadId of requiredUploads) {
            const input = qs("#" + uploadId);
            if (!input || !input.files || !input.files[0]) {
                return t("error_nid_photos_required");
            }
        }

        if (!fieldValue("bondhu-nominee-name")) {
            return t("error_nominee_name_required");
        }
        const nomineePhone = fieldValue("bondhu-nominee-phone");
        if (nomineePhone) {
            const nomineePhoneError = validateAsciiPhone(nomineePhone);
            if (nomineePhoneError) {
                return nomineePhoneError;
            }
        }
        const nomineeNid = fieldValue("bondhu-nominee-nid");
        if (nomineeNid) {
            const nomineeNidError = validateAsciiNid(
                nomineeNid,
                t("error_nominee_nid_required"),
                t("error_nominee_nid_invalid_length")
            );
            if (nomineeNidError) {
                return nomineeNidError;
            }
        }

        if (!fieldValue("bondhu-company")) {
            return t("error_company_required");
        }
        if (!fieldValue("bondhu-division")) {
            return t("error_division_required");
        }
        if (!fieldValue("bondhu-district")) {
            return t("error_district_required");
        }
        if (!fieldValue("bondhu-upazila")) {
            return t("error_upazila_required");
        }

        const consent = qs("#bondhu-consent");
        if (!consent || !consent.checked) {
            highlightConsentRequired();
            return t("error_consent_required");
        }
        clearConsentHighlight();
        return "";
    }

    function clearConsentHighlight() {
        const label = qs(".bondhu-consent");
        if (label) {
            label.classList.remove("bondhu-consent-highlight");
        }
    }

    function highlightConsentRequired() {
        const consent = qs("#bondhu-consent");
        const label = consent ? consent.closest(".bondhu-consent") : null;
        if (label) {
            label.classList.add("bondhu-consent-highlight");
            label.scrollIntoView({ behavior: "smooth", block: "center" });
        }
    }

    function setupConsentCheckbox() {
        const consent = qs("#bondhu-consent");
        if (!consent) {
            return;
        }
        consent.addEventListener("change", () => {
            if (consent.checked) {
                clearConsentHighlight();
                if (!validateForm()) {
                    clearAlert();
                }
            }
        });
    }

    async function collectPayload() {
        const roles = getSelectedRoles();
        const email = fieldValue("bondhu-email");
        const phone = fieldValue("bondhu-phone");
        const payload = {
            is_technician: roles.includes("technician"),
            is_plumber: roles.includes("plumber"),
            name: fieldValue("bondhu-name"),
            password: fieldValue("bondhu-password"),
            phone: phone,
            login: email || phone,
            nid_number: fieldValue("bondhu-nid"),
            nominee_name: fieldValue("bondhu-nominee-name"),
            nominee_phone: fieldValue("bondhu-nominee-phone"),
            nominee_relation: fieldValue("bondhu-nominee-relation"),
            nominee_nid_number: fieldValue("bondhu-nominee-nid"),
            company_id: Number(fieldValue("bondhu-company")),
            division_id: Number(fieldValue("bondhu-division")),
            district_id: Number(fieldValue("bondhu-district")),
            upazila_id: Number(fieldValue("bondhu-upazila")),
            firebase_device_id: getWebDeviceId(),
            nid_front: await readFileAsBase64(qs("#bondhu-nid-front").files[0]),
            nid_back: await readFileAsBase64(qs("#bondhu-nid-back").files[0]),
            nominee_nid_front: await readFileAsBase64(qs("#bondhu-nominee-nid-front").files[0]),
            nominee_nid_back: await readFileAsBase64(qs("#bondhu-nominee-nid-back").files[0]),
        };
        const postcode = fieldValue("bondhu-postcode");
        if (postcode) {
            payload.postcode_id = Number(postcode);
        }
        const profileInput = qs("#bondhu-profile");
        if (profileInput && profileInput.files && profileInput.files[0]) {
            payload.image_1920 = await readFileAsBase64(profileInput.files[0]);
        }
        return payload;
    }

    async function submitForm() {
        const error = validateForm();
        if (error) {
            showAlert(error);
            return;
        }
        const submitBtn = qs("#bondhu-submit");
        submitBtn.disabled = true;
        submitBtn.textContent = t("btn_submitting");
        try {
            const payload = await collectPayload();
            const response = await fetch("/bondhu/register/submit", {
                method: "POST",
                headers: { "Content-Type": "application/json", Accept: "application/json" },
                body: JSON.stringify(payload),
            });
            const result = await response.json();
            if (!response.ok || !result.success) {
                throw new Error(result.error || "Registration failed.");
            }
            if (result.application_pdf_url) {
                sessionStorage.setItem(
                    "zi_bondhu_application_pdf_url",
                    result.application_pdf_url
                );
                sessionStorage.setItem(
                    "zi_bondhu_application_pdf_filename",
                    result.application_pdf_filename || "ZI-Bondhu-Application.pdf"
                );
            } else {
                sessionStorage.removeItem("zi_bondhu_application_pdf_url");
                sessionStorage.removeItem("zi_bondhu_application_pdf_filename");
            }
            window.location.href = "/bondhu/register/success";
        } catch (err) {
            showAlert(err.message || t("error_registration_failed"));
            submitBtn.disabled = false;
            submitBtn.textContent = t("btn_submit");
        }
    }

    function updatePostcodeState() {
        postcodeSelect.disabled = !upazilaSelect.value;
        if (!upazilaSelect.value) {
            setSelectOptions(postcodeSelect, [], t("select_postcode"));
        }
    }

    async function loadDistricts(divisionId, selectedId) {
        districtSelect.disabled = !divisionId;
        upazilaSelect.disabled = true;
        postcodeSelect.disabled = true;
        const rows = divisionId
            ? await fetchLocations("/bondhu/register/data/districts", {
                  division_id: divisionId,
              })
            : [];
        setSelectOptions(districtSelect, rows, t("select_district"));
        if (selectedId) {
            districtSelect.value = String(selectedId);
        }
        setSelectOptions(upazilaSelect, [], t("select_upazila"));
        setSelectOptions(postcodeSelect, [], t("select_postcode"));
    }

    async function loadUpazilas(districtId, selectedId) {
        upazilaSelect.disabled = !districtId;
        postcodeSelect.disabled = true;
        const rows = districtId
            ? await fetchLocations("/bondhu/register/data/upazilas", {
                  district_id: districtId,
              })
            : [];
        setSelectOptions(upazilaSelect, rows, t("select_upazila"));
        if (selectedId) {
            upazilaSelect.value = String(selectedId);
        }
        setSelectOptions(postcodeSelect, [], t("select_postcode"));
    }

    async function loadPostcodes(upazilaId, selectedId) {
        updatePostcodeState();
        const rows = upazilaId
            ? await fetchLocations("/bondhu/register/data/postcodes", {
                  thana_id: upazilaId,
              })
            : [];
        setSelectOptions(postcodeSelect, rows, t("select_postcode"));
        if (selectedId) {
            postcodeSelect.value = String(selectedId);
        }
        updatePostcodeState();
    }

    async function reloadLocationsForLanguage() {
        const companyId = companySelect.value;
        const divisionId = divisionSelect.value;
        const districtId = districtSelect.value;
        const upazilaId = upazilaSelect.value;
        const postcodeId = postcodeSelect.value;

        const companies = await fetchLocations("/bondhu/register/data/companies");
        setSelectOptions(companySelect, companies, t("select_company"));
        if (companyId) {
            companySelect.value = companyId;
        }

        const divisions = await fetchLocations("/bondhu/register/data/divisions");
        setSelectOptions(divisionSelect, divisions, t("select_division"));
        if (divisionId) {
            divisionSelect.value = divisionId;
            await loadDistricts(divisionId, districtId);
            if (districtId) {
                await loadUpazilas(districtId, upazilaId);
                if (upazilaId) {
                    await loadPostcodes(upazilaId, postcodeId);
                }
            }
        } else {
            await loadDistricts("", null);
        }
    }

    async function initLocations() {
        companySelect = qs("#bondhu-company");
        divisionSelect = qs("#bondhu-division");
        districtSelect = qs("#bondhu-district");
        upazilaSelect = qs("#bondhu-upazila");
        postcodeSelect = qs("#bondhu-postcode");

        const companies = await fetchLocations("/bondhu/register/data/companies");
        setSelectOptions(companySelect, companies, t("select_company"));

        const divisions = await fetchLocations("/bondhu/register/data/divisions");
        setSelectOptions(divisionSelect, divisions, t("select_division"));
        setSelectOptions(districtSelect, [], t("select_district"));
        setSelectOptions(upazilaSelect, [], t("select_upazila"));
        setSelectOptions(postcodeSelect, [], t("select_postcode"));
        districtSelect.disabled = true;
        upazilaSelect.disabled = true;
        postcodeSelect.disabled = true;

        divisionSelect.addEventListener("change", async () => {
            upazilaSelect.value = "";
            postcodeSelect.value = "";
            await loadDistricts(divisionSelect.value, null);
        });

        districtSelect.addEventListener("change", async () => {
            postcodeSelect.value = "";
            await loadUpazilas(districtSelect.value, null);
        });

        upazilaSelect.addEventListener("change", async () => {
            postcodeSelect.value = "";
            await loadPostcodes(upazilaSelect.value, null);
        });
    }

    function bindSubmit() {
        qs("#bondhu-submit").addEventListener("click", submitForm);
    }

    function init() {
        const form = qs("#bondhu-form");
        if (!form) {
            return;
        }

        const lang = BondhuPortalI18n.getLang();
        BondhuPortalI18n.applyLanguage(lang, { skipAnimation: true });
        BondhuPortalI18n.initLangSwitcher(() => {
            refreshActiveAlert();
            qsa(".bondhu-upload").forEach(syncUploadActionLabels);
            const closeBtn = qs("#bondhu-lightbox .bondhu-lightbox-close");
            if (closeBtn) {
                closeBtn.setAttribute("aria-label", t("lightbox_close"));
            }
            reloadLocationsForLanguage().catch(() => {
                showAlert(t("error_location_reload"));
            });
        });

        setupRoleCards();
        setupConsentCheckbox();
        setupProfileUpload();
        setupUploadBoxes();
        bindSubmit();
        initLocations().catch(() => {
            showAlert(t("error_location_load"));
        });
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", init);
    } else {
        init();
    }
})();
