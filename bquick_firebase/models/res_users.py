# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import logging

from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class ResUsers(models.Model):
    _inherit = "res.users"

    firebase_device_token = fields.Char(
        string="Firebase Device Token",
        copy=False,
        help="FCM registration token for mobile push notifications.",
    )
    firebase_device_id = fields.Char(
        string="Firebase Device ID",
        copy=False,
        help="Stable device identifier from the mobile app (separate from the FCM token).",
    )

    @api.model
    def set_firebase_device_token(self, firebase_device_token=False):
        """Register or clear the FCM token for the current user (call after login via RPC)."""
        token = (firebase_device_token or "").strip()
        self.env.user.write({"firebase_device_token": token or False})
        if token:
            _logger.info(
                "bquick_firebase: stored device token for user %s",
                self.env.user.login,
            )
        return True
