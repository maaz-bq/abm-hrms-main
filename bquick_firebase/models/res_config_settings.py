# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo import api, fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    bquick_firebase_enabled = fields.Boolean(
        string="Enable Firebase (FCM)",
    )
    bquick_firebase_project_id = fields.Char(string="Firebase project ID")
    bquick_firebase_credential_storage = fields.Selection(
        selection=[
            ("file", "JSON file on server (recommended)"),
            ("encrypted", "Encrypted in database"),
        ],
        string="Credential storage",
        default="file",
    )
    bquick_firebase_service_account_path = fields.Char(
        string="Service account file path",
    )
    bquick_firebase_credentials_configured = fields.Boolean(
        string="Credentials configured",
        readonly=True,
    )
    bquick_firebase_credentials_hint = fields.Char(
        string="Credentials status",
        readonly=True,
    )
    bquick_firebase_service_account_json_upload = fields.Text(
        string="Upload service account JSON",
        help="Paste the Firebase service account JSON once. It is stored encrypted "
        "and never shown again. Leave empty to keep existing credentials.",
    )
    bquick_firebase_clear_encrypted_credentials = fields.Boolean(
        string="Clear stored encrypted credentials",
        help="Check and save to remove encrypted credentials from the database.",
    )
    bquick_firebase_debug_trace = fields.Boolean(
        string="Verbose FCM trace logs (temporary)",
        config_parameter="bquick_firebase.debug_trace",
        default=True,
        help="Log each FCM step with [trace] in the server log. Disable after debugging.",
    )

    @api.model
    def _is_firebase_settings_manager(self):
        return self.env.user.has_group(
            "bquick_firebase.group_bquick_firebase_manager"
        )

    def get_values(self):
        res = super().get_values()
        if not self._is_firebase_settings_manager():
            return res
        config = self.env["bquick.firebase.config"].get_singleton()
        res.update(
            {
                "bquick_firebase_enabled": config.active,
                "bquick_firebase_project_id": config.project_id or "",
                "bquick_firebase_credential_storage": config.credential_storage
                or "file",
                "bquick_firebase_service_account_path": config.service_account_path
                or "",
                "bquick_firebase_credentials_configured": config.credentials_configured,
                "bquick_firebase_credentials_hint": config.credentials_hint or "",
                "bquick_firebase_service_account_json_upload": False,
                "bquick_firebase_clear_encrypted_credentials": False,
            }
        )
        return res

    def set_values(self):
        super().set_values()
        if not self._is_firebase_settings_manager():
            return
        config = self.env["bquick.firebase.config"].get_singleton()
        config.write(
            {
                "active": bool(self.bquick_firebase_enabled),
                "project_id": (self.bquick_firebase_project_id or "").strip(),
                "credential_storage": self.bquick_firebase_credential_storage
                or "file",
                "service_account_path": (
                    self.bquick_firebase_service_account_path or ""
                ).strip(),
            }
        )
        if self.bquick_firebase_clear_encrypted_credentials:
            config.clear_encrypted_credentials()
        elif (self.bquick_firebase_service_account_json_upload or "").strip():
            config.set_encrypted_service_account_json(
                self.bquick_firebase_service_account_json_upload
            )
        self._remove_legacy_plaintext_icp()

    @api.model
    def _remove_legacy_plaintext_icp(self):
        """Drop deprecated plaintext key from ir.config_parameter if present."""
        icp = self.env["ir.config_parameter"].sudo()
        if icp.get_param("bquick_firebase.service_account_json"):
            icp.set_param("bquick_firebase.service_account_json", False)
