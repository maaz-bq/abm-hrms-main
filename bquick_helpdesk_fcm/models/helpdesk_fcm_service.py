# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import logging

from odoo import models

from .res_config_settings import ICP_FCM_DATA_ONLY

_logger = logging.getLogger(__name__)


class HelpdeskFcmService(models.AbstractModel):
    """Prepare helpdesk FCM message payloads; delivery is bquick.firebase.service."""

    _name = "helpdesk.fcm.service"
    _description = "Helpdesk FCM notification preparation"

    def _helpdesk_fcm_data_only_enabled(self):
        return (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param(ICP_FCM_DATA_ONLY, "True")
            == "True"
        )

    def _send_ticket_stage_fcm(self, recipients, message):
        """Hand off a prepared stage message to Firebase."""
        return self.env["bquick.firebase.service"].send_notifications_to_users(
            recipients,
            title=message["title"],
            body=message["body"],
            data=message["data"],
            data_only=self._helpdesk_fcm_data_only_enabled(),
        )

    def _ticket_stage_notification_data(self, ticket, title, body, **extra):
        """FCM data payload. ticket_id is always the Odoo database id (not number)."""
        stage = ticket.stage_id
        stage_name = stage.name if stage else ""
        data = {
            "event": "helpdesk.ticket.stage_notify",
            "ticket_id": str(ticket.id),
            "number": ticket.number or "",
            "title": title,
            "body": body,
            "stage": stage_name,
            "stage_id": str(stage.id) if stage else "",
        }
        for key, value in extra.items():
            data[key] = "" if value is None else str(value)
        return data

    def prepare_ticket_stage_notification(self, ticket):
        """Build title, body, and data for a ticket stage-change push."""
        ticket.ensure_one()
        stage = ticket.stage_id
        stage_name = stage.name if stage else ""
        title = ticket.name or "Helpdesk ticket"
        body = "Ticket %s moved to stage: %s." % (
            ticket.number or ticket.id,
            stage_name,
        )
        return {
            "title": title,
            "body": body,
            "data": self._ticket_stage_notification_data(ticket, title, body),
        }

    def get_ticket_recipient_users(self, ticket):
        """Users to notify: assignee and team members with a device token."""
        ticket.ensure_one()
        users = self.env["res.users"]
        if ticket.user_id:
            users |= ticket.user_id
        if ticket.team_id:
            users |= ticket.team_id.user_ids
        if not users:
            _logger.info(
                "helpdesk_fcm: ticket %s has no assignee or team users",
                ticket.number,
            )
            return self.env["res.users"]
        recipients = users.sudo().filtered(
            lambda u: (u.firebase_device_token or "").strip()
        )
        without_token = users - recipients
        if without_token:
            _logger.info(
                "helpdesk_fcm: ticket %s — user(s) without firebase_device_token: %s",
                ticket.number,
                ", ".join(without_token.mapped("name")) or "<none>",
            )
        if recipients:
            _logger.info(
                "helpdesk_fcm: ticket %s — recipient(s): %s",
                ticket.number,
                ", ".join(recipients.mapped("name")),
            )
        return recipients

    def send_ticket_stage_notifications(self, tickets):
        """Prepare messages and hand off delivery to bquick.firebase.service."""
        totals = {"sent": 0, "failed": 0, "skipped": 0}
        for ticket in tickets:
            if not ticket._is_on_notify_stage():
                _logger.info(
                    "helpdesk_fcm: ticket %s not on a notify stage (now %s); skip",
                    ticket.number,
                    ticket.stage_id.name,
                )
                totals["skipped"] += 1
                continue
            recipients = self.get_ticket_recipient_users(ticket)
            if not recipients:
                _logger.warning(
                    "helpdesk_fcm: ticket %s — no firebase_device_token on "
                    "assignee/team users",
                    ticket.number,
                )
                totals["skipped"] += 1
                continue
            message = self.prepare_ticket_stage_notification(ticket)
            result = self._send_ticket_stage_fcm(recipients, message)
            totals["sent"] += result["sent"]
            totals["failed"] += result["failed"]
            _logger.info(
                "helpdesk_fcm: ticket %s push finished — sent=%s failed=%s",
                ticket.number,
                result["sent"],
                result["failed"],
            )
        return totals
