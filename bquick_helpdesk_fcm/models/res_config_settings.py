# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo import _, api, fields, models
from odoo.exceptions import UserError

ICP_FCM_STAGE_IDS = "helpdesk_fcm.stage_ids"
ICP_FCM_DATA_ONLY = "helpdesk_fcm.data_only"
DEFAULT_AWAITING_XMLID = "helpdesk_mgmt.helpdesk_ticket_stage_awaiting"


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    helpdesk_fcm_enabled = fields.Boolean(
        string="FCM on ticket stage change",
        config_parameter="helpdesk_fcm.enabled",
        help="Send Firebase push when a ticket moves into one of the selected stages. "
        "Requires Bquick Firebase to be enabled and configured.",
    )
    helpdesk_fcm_notify_stage_ids = fields.Many2many(
        comodel_name="helpdesk.ticket.stage",
        string="Notify on stages",
        help="Push is sent when a ticket moves into any of these stages "
        "(assignee and team members with a device token).",
    )
    helpdesk_fcm_sync_send = fields.Boolean(
        string="Send immediately (no queue)",
        config_parameter="helpdesk_fcm.sync_send",
        help="For development: send in the same HTTP request instead of queue_job.",
    )
    helpdesk_fcm_data_only = fields.Boolean(
        string="Data-only FCM payload",
        config_parameter=ICP_FCM_DATA_ONLY,
        default=True,
        help="Send only the data block (no FCM notification block). Required for "
        "Flutter/Android background and terminated handlers to receive ticket_id "
        "and other fields. The app must show a local notification from data.title "
        "and data.body.",
    )

    @api.model
    def _default_notify_stage_ids(self):
        awaiting = self.env.ref(DEFAULT_AWAITING_XMLID, raise_if_not_found=False)
        return awaiting.ids if awaiting else []

    @api.model
    def _parse_stage_ids_param(self, raw):
        if not raw:
            return []
        return [int(part) for part in raw.split(",") if part.strip().isdigit()]

    def get_values(self):
        res = super().get_values()
        icp = self.env["ir.config_parameter"].sudo()
        raw = icp.get_param(ICP_FCM_STAGE_IDS, "")
        stage_ids = self._parse_stage_ids_param(raw)
        if not stage_ids:
            stage_ids = self._default_notify_stage_ids()
        res["helpdesk_fcm_notify_stage_ids"] = [(6, 0, stage_ids)]
        return res

    def set_values(self):
        super().set_values()
        icp = self.env["ir.config_parameter"].sudo()
        if self.helpdesk_fcm_enabled and not self.helpdesk_fcm_notify_stage_ids:
            raise UserError(
                _("Select at least one helpdesk stage for Firebase push notifications.")
            )
        icp.set_param(
            ICP_FCM_STAGE_IDS,
            ",".join(str(stage.id) for stage in self.helpdesk_fcm_notify_stage_ids),
        )

    def action_run_pending_helpdesk_fcm_jobs(self):
        self.ensure_one()
        if "queue.job" not in self.env:
            raise UserError(
                _("queue_job is not installed. Enable “Send immediately” or install queue_job.")
            )
        result = self.env["bquick.firebase.service"].run_queue_jobs(
            [
                ("model_name", "=", "helpdesk.ticket"),
                ("method_name", "=", "job_send_fcm_awaiting_push"),
            ]
        )
        if not result["done"] and not result["failed"]:
            raise UserError(_("No pending Helpdesk FCM queue jobs found."))
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Helpdesk FCM jobs"),
                "message": _(
                    "Finished: %(done)s succeeded, %(failed)s failed. "
                    "Check logs for bquick_firebase: and helpdesk_fcm:.",
                    done=result["done"],
                    failed=result["failed"],
                ),
                "type": "success" if not result["failed"] else "warning",
                "sticky": False,
            },
        }
