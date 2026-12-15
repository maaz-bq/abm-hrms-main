/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { SettingsPage } from "@web/webclient/settings_form_view/settings/settings_page";
import { useEffect } from "@odoo/owl";

/**
 * Odoo 18 settings tabs use <app> (SettingsApp) with per-tab visibility.
 * Older HR/payroll modules still inject <div class="app_settings_block"> without
 * that logic, so their blocks stay visible under every tab (e.g. Firebase).
 * Sync visibility here without modifying those modules.
 */
patch(SettingsPage.prototype, {
    setup() {
        super.setup(...arguments);
        useEffect(
            () => {
                this._bquickFirebaseSyncLegacySettingsBlocks();
            },
            () => [this.state.selectedTab, this.state.search.value]
        );
    },

    onSettingTabClick(key) {
        super.onSettingTabClick(...arguments);
        this._bquickFirebaseSyncLegacySettingsBlocks();
    },

    _bquickFirebaseSyncLegacySettingsBlocks() {
        const root = this.settingsRef?.el;
        if (!root) {
            return;
        }
        const selectedTab = this.state.selectedTab;
        const searchActive = Boolean(this.state.search?.value?.length);
        root.querySelectorAll(":scope > .app_settings_block").forEach((block) => {
            const key = block.getAttribute("data-key");
            const visible = searchActive || (key && key === selectedTab);
            block.classList.toggle("d-none", !visible);
        });
    },
});
