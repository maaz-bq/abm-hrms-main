# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo import api, fields, models
from odoo.tools.misc import formatLang

from odoo.addons.zi_bondhu_app.friend_constants import (
    HELPDESK_STAGE_CANCELLED_XMLID,
    HELPDESK_STAGE_DONE_XMLID,
    HELPDESK_STAGE_REVIEW_XMLID,
)


class HelpdeskTicket(models.Model):
    _inherit = "helpdesk.ticket"

    service_order_ids = fields.One2many(
        "friend.service.order",
        "ticket_id",
        string="Service Orders",
    )
    service_order_count = fields.Integer(
        string="Service Order Count",
        compute="_compute_service_order_totals",
    )
    service_order_total = fields.Monetary(
        string="Service Order Total",
        compute="_compute_service_order_totals",
        currency_field="currency_id",
    )
    service_order_customer_total = fields.Monetary(
        string="Customer Payable",
        compute="_compute_service_order_totals",
        currency_field="currency_id",
    )
    service_order_amount_label = fields.Char(
        string="Service Order Amounts",
        compute="_compute_service_order_totals",
    )
    currency_id = fields.Many2one(
        "res.currency",
        string="Currency",
        compute="_compute_service_order_totals",
    )

    @api.depends(
        "company_id",
        "company_id.currency_id",
        "service_order_ids",
        "service_order_ids.amount_total",
        "service_order_ids.payer_type",
        "service_order_ids.currency_id",
    )
    def _compute_service_order_totals(self):
        for ticket in self:
            orders = ticket.service_order_ids
            ticket.service_order_count = len(orders)
            currency = (
                orders[:1].currency_id
                or ticket.company_id.currency_id
                or ticket.env.company.currency_id
            )
            ticket.currency_id = currency
            ticket.service_order_total = sum(orders.mapped("amount_total"))
            customer_orders = orders.filtered(
                lambda order: order.payer_type == "customer"
            )
            ticket.service_order_customer_total = sum(
                customer_orders.mapped("amount_total")
            )
            payer_rank = {"customer": 0, "company": 1}
            ordered = orders.sorted(
                key=lambda order: (payer_rank.get(order.payer_type, 9), order.id)
            )
            ticket.service_order_amount_label = " | ".join(
                formatLang(ticket.env, order.amount_total, digits=2)
                for order in ordered
            ) or "0.00"

    @api.depends(
        "number",
        "service_order_ids",
        "service_order_ids.name",
        "service_order_ids.amount_total",
    )
    def _compute_sms_payment_info(self):
        """Fill payment SMS amount and invoice nos from the ticket service order."""
        super()._compute_sms_payment_info()
        for ticket in self:
            customer_orders = ticket.service_order_ids.filtered(
                lambda order: order.payer_type == "customer"
                and order.name
                and order.name != "New"
            )
            # Base SMS uses the newest order. The company fee is created later,
            # so it must not replace the customer payable.
            if customer_orders:
                ticket.sms_payment_amount = sum(customer_orders.mapped("amount_total"))
                ticket.sms_payment_invoice_number = ", ".join(
                    customer_orders.sorted("id").mapped("name")
                )
            elif ticket.service_order_ids:
                ticket.sms_payment_amount = 0.0
                ticket.sms_payment_invoice_number = False

    @api.model_create_multi
    def create(self, vals_list):
        tickets = super().create(vals_list)
        done = self.env.ref(HELPDESK_STAGE_DONE_XMLID, raise_if_not_found=False)
        if done:
            Order = self.env["friend.service.order"]
            for ticket in tickets:
                if ticket.stage_id == done:
                    Order._ensure_company_fee_on_done(ticket)
        return tickets

    def write(self, vals):
        done = self.env.ref(HELPDESK_STAGE_DONE_XMLID, raise_if_not_found=False)
        cancelled = self.env.ref(
            HELPDESK_STAGE_CANCELLED_XMLID, raise_if_not_found=False
        )
        review = self.env.ref(HELPDESK_STAGE_REVIEW_XMLID, raise_if_not_found=False)
        stage_id = vals.get("stage_id")
        becoming_done = done and stage_id == done.id
        reversing = stage_id in {
            stage.id
            for stage in (cancelled, review)
            if stage
        }
        result = super().write(vals)
        Order = self.env["friend.service.order"]
        if becoming_done:
            for ticket in self:
                if done and ticket.stage_id == done:
                    Order._ensure_company_fee_on_done(ticket)
        elif reversing:
            for ticket in self:
                if ticket.stage_id.id == stage_id:
                    Order._cancel_company_fee(ticket)
        return result

    def action_view_service_orders(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": "Service Orders",
            "res_model": "friend.service.order",
            "view_mode": "list,form",
            "domain": [("ticket_id", "=", self.id)],
            "context": {
                "default_ticket_id": self.id,
                "default_partner_id": self.partner_id.id,
                "default_technician_id": self.user_id.id,
                "default_company_id": self.company_id.id,
                "default_payer_type": "customer",
            },
        }
