# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import logging

from odoo import api, models
from odoo.tools.translate import _

from ..friend_constants import (
    FRIEND_USER_DOMAIN,
    HELPDESK_STAGE_AWAITING_XMLID,
)

_logger = logging.getLogger(__name__)


class HelpdeskFcmService(models.AbstractModel):
    _inherit = "helpdesk.fcm.service"

    def _friend_awaiting_stage(self):
        return self.env.ref(HELPDESK_STAGE_AWAITING_XMLID, raise_if_not_found=False)

    def _friend_ticket_notification_title(self, ticket):
        if "crm_ticket_number" in ticket._fields and ticket.crm_ticket_number:
            return ticket.crm_ticket_number
        return ticket.number or str(ticket.id)

    def _friend_ticket_notification_category(self, ticket):
        # sudo: category company rules block queue-job users outside that company
        # (same pattern as friend_helpdesk_api._friend_ticket_category_sudo).
        category = ticket.category_id.sudo() if ticket.category_id else False
        if category and category.name:
            return category.name
        return _("Service Request")

    def _friend_ticket_notification_address(self, ticket):
        # sudo: partner / geo masters may be company-restricted for the job user.
        partner = ticket.partner_id.sudo() if ticket.partner_id else False
        street = (partner.street or "").strip() if partner else ""
        if street:
            return street
        parts = []
        if ticket.upazila_id:
            parts.append(ticket.upazila_id.sudo().name)
        if ticket.district_id:
            parts.append(ticket.district_id.sudo().name)
        if ticket.division_id:
            parts.append(ticket.division_id.sudo().name)
        return ", ".join(parts)

    def prepare_ticket_stage_notification(self, ticket):
        """Awaiting: title=CRM/Odoo number, body=category + address."""
        ticket.ensure_one()
        awaiting = self._friend_awaiting_stage()
        if not awaiting or ticket.stage_id != awaiting:
            return super().prepare_ticket_stage_notification(ticket)

        title = self._friend_ticket_notification_title(ticket)
        category = self._friend_ticket_notification_category(ticket)
        address = self._friend_ticket_notification_address(ticket)
        body_lines = [category]
        if address:
            body_lines.append(address)
        body = "\n".join(body_lines)
        crm_number = ""
        if "crm_ticket_number" in ticket._fields and ticket.crm_ticket_number:
            crm_number = ticket.crm_ticket_number
        return {
            "title": title,
            "body": body,
            "data": self._ticket_stage_notification_data(
                ticket,
                title,
                body,
                crm_ticket_number=crm_number,
                category=category,
                address=address,
            ),
        }

    def _friend_fcm_user_domain(self):
        return FRIEND_USER_DOMAIN + [
            ("is_approved", "=", True),
            ("firebase_device_token", "!=", False),
        ]

    def _search_friend_fcm_users(self, extra_domain):
        users = self.env["res.users"].sudo().search(
            self._friend_fcm_user_domain() + extra_domain
        )
        return users.filtered(lambda user: (user.firebase_device_token or "").strip())

    @api.model
    def friend_upazila_ids_with_fcm_recipients(self):
        """Upazilas with at least one approved Friend user that can receive FCM."""
        users = self._search_friend_fcm_users([("upazila_id", "!=", False)])
        return users.mapped("upazila_id").ids

    def user_is_unassigned_ticket_location_match(self, user, ticket):
        """True when user would receive FCM for an unassigned ticket (geo rules)."""
        ticket.ensure_one()
        if ticket.user_id:
            return False
        recipients = self.get_ticket_recipient_users(ticket)
        return user in recipients

    def _post_fcm_skip_note(self, ticket):
        ticket.ensure_one()
        upazila = ticket.upazila_id.sudo().name if ticket.upazila_id else False
        district = ticket.district_id.sudo().name if ticket.district_id else False
        if not upazila and not district:
            body = _(
                "Firebase push skipped: ticket has no upazila or district, "
                "so no matching technicians/plumbers could be selected."
            )
        else:
            body = _(
                "Firebase push skipped: no approved technicians/plumbers with a "
                "device token were found in upazila %(upazila)s or district "
                "%(district)s.",
                upazila=upazila or _("(not set)"),
                district=district or _("(not set)"),
            )
        ticket.sudo().message_post(body=body, message_type="comment", subtype_xmlid="mail.mt_note")

    def get_ticket_recipient_users(self, ticket):
        """Approved Friend users by ticket location: upazila first, then district."""
        ticket.ensure_one()
        if ticket.upazila_id:
            recipients = self._search_friend_fcm_users(
                [("upazila_id", "=", ticket.upazila_id.id)]
            )
            if recipients:
                _logger.info(
                    "helpdesk_fcm: ticket %s — upazila %r recipient(s): %s",
                    ticket.number,
                    ticket.upazila_id.sudo().name,
                    ", ".join(recipients.mapped("name")),
                )
                return recipients

        if ticket.district_id:
            recipients = self._search_friend_fcm_users(
                [("district_id", "=", ticket.district_id.id)]
            )
            if recipients:
                _logger.info(
                    "helpdesk_fcm: ticket %s — district %r recipient(s): %s",
                    ticket.number,
                    ticket.district_id.sudo().name,
                    ", ".join(recipients.mapped("name")),
                )
                return recipients

        _logger.info(
            "helpdesk_fcm: ticket %s — no friend users with device token for "
            "upazila %r / district %r",
            ticket.number,
            ticket.upazila_id.sudo().name if ticket.upazila_id else None,
            ticket.district_id.sudo().name if ticket.district_id else None,
        )
        self._post_fcm_skip_note(ticket)
        return self.env["res.users"]

    def send_ticket_stage_notifications(self, tickets):
        """Deliver FCM; skip note is posted from get_ticket_recipient_users."""
        totals = {"sent": 0, "failed": 0, "skipped": 0}
        for ticket in tickets:
            # sudo: queue jobs often run as a user without the ticket company
            ticket = ticket.sudo()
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
