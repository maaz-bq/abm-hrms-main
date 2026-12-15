# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo import api, models


class FriendServiceOrder(models.Model):
    _inherit = "friend.service.order"

    def _friend_crm_should_push(self):
        if self.env.context.get("skip_friend_crm_push"):
            return False
        integration = self.env["friend.crm.integration"].sudo()
        if not integration._external_crm_outbound_enabled():
            return False
        return bool(integration._get_linked_crm_tickets_for_service_order(self))

    def _friend_crm_schedule_invoice_push(self):
        charges = self.filtered(lambda charge: charge._friend_crm_should_push())
        if not charges:
            return
        integration = self.env["friend.crm.integration"].sudo()
        if integration._external_crm_use_sync_send():
            charges.job_friend_crm_push_invoice()
            return
        for charge in charges:
            charge.with_delay(
                priority=10,
                channel="root.helpdesk",
                description="external CRM invoice %s" % charge.name,
            ).job_friend_crm_push_invoice()

    def job_friend_crm_push_invoice(self):
        integration = self.env["friend.crm.integration"].sudo()
        for charge in self:
            integration.push_invoice_to_external_crm(charge)

    @api.model_create_multi
    def create(self, vals_list):
        charges = super().create(vals_list)
        charges._friend_crm_schedule_invoice_push()
        return charges

    def write(self, vals):
        res = super().write(vals)
        push_fields = {
            "state",
            "line_ids",
            "partner_id",
            "technician_id",
            "ticket_id",
            "amount_total",
        }
        if push_fields & set(vals):
            self._friend_crm_schedule_invoice_push()
        return res
