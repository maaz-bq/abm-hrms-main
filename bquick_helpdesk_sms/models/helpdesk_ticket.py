# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import logging

from markupsafe import Markup

from odoo import api, fields, models
from odoo.tools import html_escape

_logger = logging.getLogger(__name__)

SMS_PAYMENT_LINK = (
    "https://invoice.sslcommerz.com/invoice-form?refer=68636924CB24E"
)


class HelpdeskTicket(models.Model):
    _inherit = "helpdesk.ticket"

    send_payment_sms = fields.Boolean(
        string="Send Payment SMS",
        default=True,
        tracking=True,
        help="Send the payment SMS to the contact on the Payment Requested "
        "stage. When off, only the assigned user still receives that stage's SMS.",
    )
    sms_payment_amount = fields.Float(
        string="SMS Payment Amount",
        compute="_compute_sms_payment_info",
        help="Payable total for payment SMS (from service order records when installed).",
    )
    sms_payment_link = fields.Char(
        string="SMS Payment Link",
        compute="_compute_sms_payment_info",
        help="Payment URL for SMS templates.",
    )
    sms_payment_ticket_number = fields.Char(
        string="SMS Payment Ticket Number",
        compute="_compute_sms_payment_info",
        help="Ticket reference shown in payment SMS (CRM number when set).",
    )
    sms_payment_invoice_number = fields.Char(
        string="SMS Payment Invoice Number",
        compute="_compute_sms_payment_info",
        help="Invoice / service order reference shown in payment SMS.",
    )

    @api.depends(
        "number",
        "partner_id",
        "user_id",
    )
    def _compute_sms_payment_info(self):
        Order = self.env.get("friend.service.order")
        for ticket in self:
            ticket.sms_payment_amount = 0.0
            ticket.sms_payment_link = SMS_PAYMENT_LINK
            crm_number = False
            if "crm_ticket_number" in ticket._fields:
                crm_number = ticket.crm_ticket_number or False
            ticket.sms_payment_ticket_number = crm_number or ticket.number or False
            ticket.sms_payment_invoice_number = False
            if Order is None:
                continue
            order = Order.sudo().search(
                [("ticket_id", "=", ticket.id)],
                order="id desc",
                limit=1,
            )
            if order:
                ticket.sms_payment_amount = order.amount_total or 0.0
                ticket.sms_payment_invoice_number = order.name or False

    def _moved_to_sms_stage(self, previous_stage):
        self.ensure_one()
        stage = self.stage_id
        if not stage or not stage.send_sms or not stage.sms_template_id:
            return False
        if previous_stage and previous_stage.id == stage.id:
            return False
        return True

    def _helpdesk_sms_newly_assigned(self, previous_user, vals):
        new_user_id = vals.get("user_id")
        if "user_id" not in vals or not new_user_id:
            return False
        if previous_user and previous_user.id == new_user_id:
            return False
        return True

    def _helpdesk_sms_should_send(self, previous_stage, previous_user, vals):
        self.ensure_one()
        stage = self.stage_id
        if not stage or not stage.send_sms or not stage.sms_template_id:
            return False
        if not previous_stage or previous_stage.id != stage.id:
            return True
        # Stage unchanged — still notify when a user is newly assigned (e.g.
        # assign_to_me while ticket is already on Assigned from CRM/back office).
        if not self._helpdesk_sms_newly_assigned(previous_user, vals):
            return False
        return stage.send_sms_contact or stage.send_sms_assigned_user

    def _helpdesk_sms_log_note(self, body):
        self.ensure_one()
        subtype = self.env.ref("mail.mt_note", raise_if_not_found=False)
        self.sudo().message_post(
            body=Markup(body),
            message_type="comment",
            subtype_id=subtype.id if subtype else False,
        )

    def _helpdesk_contact_sms_switched_off(self, stage):
        self.ensure_one()
        return stage.is_payment_requested_stage and not self.send_payment_sms

    def _helpdesk_sms_recipients(self):
        self.ensure_one()
        # Portal technicians trigger this via assign_to_me; partner phone fields
        # are not readable under portal ACLs.
        ticket = self.sudo()
        stage = ticket.stage_id
        partners = self.env["res.partner"]
        extra_numbers = []
        if stage.send_sms_assigned_user and ticket.user_id:
            partners |= ticket.user_id.partner_id
        if stage.send_sms_contact and not ticket._helpdesk_contact_sms_switched_off(
            stage
        ):
            contact_number = getattr(ticket, "contact_person_number", None)
            if ticket.partner_id and (
                ticket.partner_id.mobile or ticket.partner_id.phone
            ):
                partners |= ticket.partner_id
            elif contact_number:
                extra_numbers.append(contact_number)
            elif ticket.partner_id:
                partners |= ticket.partner_id
        return partners.ids, extra_numbers

    def _send_helpdesk_stage_sms(self):
        for ticket in self.sudo():
            stage = ticket.stage_id
            if not stage.send_sms or not stage.sms_template_id:
                ticket._helpdesk_sms_log_note(
                    "<p><b>Helpdesk SMS skipped</b>: stage "
                    f"<em>{html_escape(stage.name or '')}</em> has Send SMS disabled "
                    "or no SMS template configured.</p>"
                )
                continue
            contact_disabled = (
                stage.send_sms_contact
                and ticket._helpdesk_contact_sms_switched_off(stage)
            )
            if contact_disabled:
                ticket._helpdesk_sms_log_note(
                    "<p><b>Helpdesk SMS to contact skipped</b>: "
                    f"<em>{html_escape(ticket._fields['send_payment_sms'].string)}</em> "
                    "is off on this ticket "
                    f"(stage <em>{html_escape(stage.name or '')}</em>).</p>"
                )
            partner_ids, sms_numbers = ticket._helpdesk_sms_recipients()
            if not partner_ids and not sms_numbers and contact_disabled:
                continue
            if not partner_ids and not sms_numbers:
                _logger.info(
                    "helpdesk_sms: skip ticket %s — no SMS recipients configured",
                    ticket.number,
                )
                ticket._helpdesk_sms_log_note(
                    "<p><b>Helpdesk SMS skipped</b>: no recipient phone number found "
                    f"for stage <em>{html_escape(stage.name)}</em>. "
                    "Check contact mobile, contact person number, or assigned user mobile.</p>"
                )
                continue
            try:
                ticket._message_sms_with_template(
                    template=stage.sms_template_id,
                    partner_ids=partner_ids or False,
                    sms_numbers=sms_numbers or None,
                )
                _logger.info(
                    "helpdesk_sms: queued SMS for ticket %s (stage=%s, partners=%s, numbers=%s)",
                    ticket.number,
                    stage.name,
                    partner_ids,
                    sms_numbers,
                )
            except Exception as exc:
                _logger.exception(
                    "helpdesk_sms: failed to send SMS for ticket %s", ticket.number
                )
                ticket._helpdesk_sms_log_note(
                    "<p><b>Helpdesk SMS failed</b>: "
                    f"{html_escape(str(exc))}</p>"
                )

    @api.model_create_multi
    def create(self, vals_list):
        tickets = super().create(vals_list)
        to_send = tickets.filtered(
            lambda ticket: ticket.stage_id.send_sms and ticket.stage_id.sms_template_id
        )
        if to_send:
            to_send._send_helpdesk_stage_sms()
        return tickets

    def write(self, vals):
        # user_id writes can change stage indirectly (e.g. zi_bondhu_app
        # assign_to_me / CRM assign) after this module's write() runs in MRO.
        track_sms = bool({"stage_id", "user_id"} & set(vals))
        previous = (
            {
                ticket.id: (ticket.stage_id, ticket.user_id)
                for ticket in self
            }
            if track_sms
            else {}
        )
        res = super().write(vals)
        if not previous:
            return res
        to_send = self.env["helpdesk.ticket"]
        for ticket in self:
            prev_stage, prev_user = previous.get(
                ticket.id, (self.env["helpdesk.ticket.stage"], self.env["res.users"])
            )
            if ticket._helpdesk_sms_should_send(prev_stage, prev_user, vals):
                to_send |= ticket
        if to_send:
            to_send._send_helpdesk_stage_sms()
        return res
