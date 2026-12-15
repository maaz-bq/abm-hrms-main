# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import base64
import hashlib
import json
import logging
import os

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

_logger = logging.getLogger(__name__)

try:
    from cryptography.fernet import Fernet, InvalidToken
except ImportError:
    Fernet = None
    InvalidToken = Exception


class BquickFirebaseConfig(models.Model):
    _name = "bquick.firebase.config"
    _description = "Firebase configuration (secured credentials)"
    _rec_name = "project_id"

    active = fields.Boolean(
        string="Enabled",
        default=False,
        help="Master switch for Firebase Cloud Messaging.",
    )
    project_id = fields.Char(string="Firebase project ID")
    credential_storage = fields.Selection(
        selection=[
            ("file", "JSON file on server (recommended)"),
            ("encrypted", "Encrypted in database"),
        ],
        string="Credential storage",
        default="file",
        required=True,
    )
    service_account_path = fields.Char(
        string="Service account file path",
        help="Absolute path to the Firebase service account JSON file on the "
        "Odoo server (e.g. /etc/odoo/firebase-service-account.json). "
        "Restrict file permissions (chmod 600). Not stored in the database.",
    )
    service_account_ciphertext = fields.Binary(
        string="Encrypted service account",
        attachment=False,
        groups="bquick_firebase.group_bquick_firebase_manager",
    )
    credentials_configured = fields.Boolean(
        string="Credentials configured",
        compute="_compute_credentials_configured",
    )
    credentials_hint = fields.Char(
        string="Credentials status",
        compute="_compute_credentials_configured",
    )

    @api.depends(
        "credential_storage",
        "service_account_path",
        "service_account_ciphertext",
    )
    def _compute_credentials_configured(self):
        for rec in self:
            if rec.credential_storage == "file":
                path = rec._resolved_file_path()
                rec.credentials_configured = bool(
                    path and os.path.isfile(path)
                )
                rec.credentials_hint = (
                    "File found at %s" % path
                    if rec.credentials_configured
                    else "File missing or path not set"
                )
            else:
                rec.credentials_configured = bool(rec.service_account_ciphertext)
                rec.credentials_hint = (
                    "Encrypted credentials stored"
                    if rec.credentials_configured
                    else "No encrypted credentials yet"
                )

    @api.model
    def _get_fernet(self):
        if Fernet is None:
            raise UserError(
                _(
                    "Python package 'cryptography' is required for encrypted "
                    "Firebase credentials (pip install cryptography)."
                )
            )
        secret = (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("database.secret")
        )
        if not secret:
            raise UserError(
                _(
                    "database.secret is not set; cannot encrypt Firebase "
                    "credentials. Restart Odoo or set database.secret first."
                )
            )
        digest = hashlib.sha256(secret.encode()).digest()
        key = base64.urlsafe_b64encode(digest)
        return Fernet(key)

    @api.model
    def get_singleton(self):
        """Return the single Firebase config row (create if missing)."""
        rec = self.search([], limit=1)
        if not rec:
            rec = self.create({})
        return rec

    def _resolved_file_path(self):
        self.ensure_one()
        env_path = os.environ.get("BQUICK_FIREBASE_SERVICE_ACCOUNT_PATH", "").strip()
        if env_path:
            return env_path
        return (self.service_account_path or "").strip()

    @api.model
    def _load_json_from_file(self, path):
        try:
            with open(path, encoding="utf-8") as handle:
                return json.load(handle)
        except OSError as exc:
            raise UserError(
                _("Cannot read Firebase service account file at %s: %s")
                % (path, exc)
            ) from exc
        except json.JSONDecodeError as exc:
            raise UserError(
                _("Invalid JSON in Firebase service account file at %s: %s")
                % (path, exc)
            ) from exc

    def _load_service_account_info(self):
        self.ensure_one()
        if self.credential_storage == "file":
            path = self._resolved_file_path()
            if not path:
                return None
            if not os.path.isfile(path):
                _logger.warning(
                    "bquick_firebase: service account file not found at %s",
                    path,
                )
                return None
            return self._load_json_from_file(path)
        if not self.service_account_ciphertext:
            return None
        try:
            fernet = self._get_fernet()
            plaintext = fernet.decrypt(self.service_account_ciphertext)
            return json.loads(plaintext.decode("utf-8"))
        except InvalidToken:
            _logger.error(
                "bquick_firebase: cannot decrypt credentials (wrong database.secret?)"
            )
            return None
        except json.JSONDecodeError:
            _logger.error("bquick_firebase: decrypted credentials are not valid JSON")
            return None

    def set_encrypted_service_account_json(self, json_text):
        """Store service account JSON encrypted (admin only)."""
        self.ensure_one()
        if not self.env.user.has_group(
            "bquick_firebase.group_bquick_firebase_manager"
        ):
            raise AccessError(
                _("Only Firebase administrators can update credentials.")
            )
        json_text = (json_text or "").strip()
        if not json_text:
            return
        try:
            payload = json.loads(json_text)
        except json.JSONDecodeError as exc:
            raise UserError(_("Invalid service account JSON: %s") % exc) from exc
        fernet = self._get_fernet()
        token = fernet.encrypt(json.dumps(payload).encode("utf-8"))
        self.write({"service_account_ciphertext": token})
        _logger.info(
            "bquick_firebase: encrypted service account stored for project %s",
            payload.get("project_id") or self.project_id or "?",
        )

    def clear_encrypted_credentials(self):
        self.ensure_one()
        if not self.env.user.has_group(
            "bquick_firebase.group_bquick_firebase_manager"
        ):
            raise AccessError(
                _("Only Firebase administrators can clear credentials.")
            )
        self.write({"service_account_ciphertext": False})
        _logger.info("bquick_firebase: encrypted credentials cleared")
