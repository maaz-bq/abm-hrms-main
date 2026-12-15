# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo import api, fields, models

from ..friend_constants import (
    ICP_EXTERNAL_CRM_AUTHORIZATION,
    ICP_EXTERNAL_CRM_BASE_URL,
    ICP_EXTERNAL_CRM_OUTBOUND_ENABLED,
    ICP_EXTERNAL_CRM_SYNC_SEND,
)


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    friend_external_crm_outbound_enabled = fields.Boolean(
        string="Push updates to external CRM",
        config_parameter=ICP_EXTERNAL_CRM_OUTBOUND_ENABLED,
        help="When enabled, Odoo notifies the external call-center CRM when ticket "
        "status, technician, serial number, or linked sale orders change.",
    )
    friend_external_crm_base_url = fields.Char(
        string="External CRM API base URL",
        config_parameter=ICP_EXTERNAL_CRM_BASE_URL,
        help="Example: https://greendot.example.com",
    )
    friend_external_crm_authorization = fields.Char(
        string="External CRM Authorization header",
        help="Sent as the HTTP Authorization header on outbound CRM requests. "
        "Leave empty to keep the currently stored value.",
    )
    friend_external_crm_authorization_set = fields.Boolean(
        string="Authorization configured",
        readonly=True,
    )
    friend_external_crm_sync_send = fields.Boolean(
        string="Send immediately (no queue)",
        config_parameter=ICP_EXTERNAL_CRM_SYNC_SEND,
        help="For development: call the external CRM API in the same request "
        "instead of queue_job.",
    )

    @api.model
    def get_values(self):
        res = super().get_values()
        stored = (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param(ICP_EXTERNAL_CRM_AUTHORIZATION)
            or ""
        ).strip()
        res.update(
            {
                # Never expose the stored secret in the settings form.
                "friend_external_crm_authorization": False,
                "friend_external_crm_authorization_set": bool(stored),
            }
        )
        return res

    def set_values(self):
        super().set_values()
        new_value = (self.friend_external_crm_authorization or "").strip()
        if new_value:
            self.env["ir.config_parameter"].sudo().set_param(
                ICP_EXTERNAL_CRM_AUTHORIZATION,
                new_value,
            )
