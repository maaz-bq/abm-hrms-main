# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class HelpdeskTicketStage(models.Model):
    _inherit = "helpdesk.ticket.stage"

    send_sms = fields.Boolean(
        string="Send SMS",
        help="Send an SMS when a ticket reaches this stage.",
    )
    sms_template_id = fields.Many2one(
        comodel_name="sms.template",
        string="SMS Template",
        domain=[("model", "=", "helpdesk.ticket")],
        help="SMS template rendered and sent when a ticket reaches this stage.",
    )
    send_sms_assigned_user = fields.Boolean(
        string="Send SMS to Assigned User",
        help="Send the SMS to the ticket's assigned user mobile number.",
    )
    send_sms_contact = fields.Boolean(
        string="Send SMS to Contact",
        help="Send the SMS to the ticket contact's mobile number.",
    )
    is_payment_requested_stage = fields.Boolean(
        string="Payment Requested Stage",
        help="Marks the stage where payment is requested from the customer.",
    )

    @api.onchange("send_sms")
    def _onchange_send_sms(self):
        if not self.send_sms:
            self.sms_template_id = False
            self.send_sms_assigned_user = False
            self.send_sms_contact = False

    @api.constrains("send_sms", "sms_template_id", "send_sms_assigned_user", "send_sms_contact")
    def _check_send_sms_configuration(self):
        for stage in self:
            if not stage.send_sms:
                continue
            if not stage.sms_template_id:
                raise ValidationError(
                    _("Stage '%s': SMS Template is required when Send SMS is enabled.")
                    % stage.name
                )
            if not stage.send_sms_assigned_user and not stage.send_sms_contact:
                raise ValidationError(
                    _(
                        "Stage '%s': enable at least one recipient "
                        "(Assigned User and/or Contact) when Send SMS is enabled."
                    )
                    % stage.name
                )

    @api.constrains("is_payment_requested_stage", "active")
    def _check_payment_requested_stage(self):
        for stage in self:
            if not (stage.active and stage.is_payment_requested_stage):
                continue
            other = self.search(
                [("is_payment_requested_stage", "=", True), ("id", "!=", stage.id)],
                limit=1,
            )
            if other:
                raise ValidationError(
                    _("'Payment Requested Stage' is already set on stage '%s'.")
                    % other.name
                )
