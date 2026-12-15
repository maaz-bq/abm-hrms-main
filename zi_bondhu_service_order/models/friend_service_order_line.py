# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools.translate import _


class FriendServiceOrderLine(models.Model):
    _name = "friend.service.order.line"
    _description = "Friend Service Order Line"
    _order = "sequence, id"

    order_id = fields.Many2one(
        "friend.service.order",
        string="Service Order",
        required=True,
        ondelete="cascade",
        index=True,
    )
    sequence = fields.Integer(string="Sequence", default=10)
    company_id = fields.Many2one(
        related="order_id.company_id",
        store=True,
        readonly=True,
    )
    currency_id = fields.Many2one(
        related="order_id.currency_id",
        store=True,
        readonly=True,
    )
    partner_id = fields.Many2one(
        related="order_id.partner_id",
        store=True,
        readonly=True,
    )
    product_id = fields.Many2one(
        "product.product",
        string="Product",
        required=True,
        check_company=True,
    )
    name = fields.Char(
        string="Description",
        required=True,
    )
    quantity = fields.Float(
        string="Quantity",
        default=1.0,
        required=True,
    )
    price_unit = fields.Float(
        string="Unit Price",
        required=True,
        digits="Product Price",
    )
    tax_ids = fields.Many2many(
        comodel_name="account.tax",
        relation="friend_service_order_line_tax_rel",
        column1="line_id",
        column2="tax_id",
        string="Taxes",
        context={"active_test": False},
        check_company=True,
    )
    price_subtotal = fields.Monetary(
        string="Subtotal",
        compute="_compute_amount",
        store=True,
        currency_field="currency_id",
    )
    price_tax = fields.Float(
        string="Total Tax",
        compute="_compute_amount",
        store=True,
    )
    price_total = fields.Monetary(
        string="Total",
        compute="_compute_amount",
        store=True,
        currency_field="currency_id",
    )
    line_type = fields.Selection(
        selection=[
            ("service_fee", "Service Fee"),
            ("paid_spare_part", "Paid Spare Part"),
            ("other", "Other"),
        ],
        string="Line Type",
        default="other",
        required=True,
    )
    is_service_fee = fields.Boolean(
        string="Is Service Fee",
        default=False,
        help="Auto-added category service fee; cannot be removed from the app.",
    )

    @api.depends("quantity", "price_unit", "tax_ids", "currency_id", "partner_id", "product_id")
    def _compute_amount(self):
        AccountTax = self.env["account.tax"]
        for line in self:
            if not line.order_id:
                line.price_subtotal = line.quantity * line.price_unit
                line.price_total = line.price_subtotal
                line.price_tax = 0.0
                continue
            base_line = line._prepare_base_line_for_taxes_computation()
            AccountTax._add_tax_details_in_base_line(base_line, line.company_id)
            line.price_subtotal = base_line["tax_details"]["raw_total_excluded_currency"]
            line.price_total = base_line["tax_details"]["raw_total_included_currency"]
            line.price_tax = line.price_total - line.price_subtotal

    def _prepare_base_line_for_taxes_computation(self, **kwargs):
        """Tax base-line shape compatible with account.tax helpers."""
        self.ensure_one()
        return self.env["account.tax"]._prepare_base_line_for_taxes_computation(
            self,
            **{
                "tax_ids": self.tax_ids,
                "quantity": self.quantity,
                "partner_id": self.partner_id,
                "currency_id": self.currency_id
                or self.company_id.currency_id,
                "product_id": self.product_id,
                "price_unit": self.price_unit,
                **kwargs,
            },
        )

    def _get_product_taxes(self):
        self.ensure_one()
        if not self.product_id:
            return self.env["account.tax"]
        company = self.company_id or self.env.company
        taxes = self.product_id.taxes_id
        if hasattr(taxes, "_filter_taxes_by_company"):
            return taxes._filter_taxes_by_company(company)
        return taxes.filtered(
            lambda tax: tax.company_id == company
            or not tax.company_id
            or tax.company_id in company.parent_ids
        )

    @api.onchange("product_id")
    def _onchange_product_id(self):
        for line in self:
            if not line.product_id:
                continue
            line.name = line.product_id.display_name
            line.price_unit = line.product_id.lst_price
            line.tax_ids = line._get_product_taxes()
            if line.is_service_fee or line.line_type == "service_order":
                line.line_type = "service_fee"
            elif line.line_type == "other":
                line.line_type = "paid_spare_part"

    @api.model_create_multi
    def create(self, vals_list):
        charge_product_ids = set(
            self.env["helpdesk.ticket.category"]._friend_service_order_product_ids()
        )
        for vals in vals_list:
            product_id = vals.get("product_id")
            if product_id and product_id in charge_product_ids:
                vals["is_service_fee"] = True
                vals["line_type"] = "service_fee"
            order = self.env["friend.service.order"].browse(vals.get("order_id"))
            if (
                order
                and order.payer_type == "company"
                and vals.get("line_type") != "service_fee"
            ):
                raise UserError(
                    _("A company service order can only contain the service fee.")
                )
            product = (
                self.env["product.product"].browse(product_id) if product_id else False
            )
            if not vals.get("name") and product:
                vals["name"] = product.display_name
            if vals.get("price_unit") is None and product:
                vals["price_unit"] = product.lst_price
            if "tax_ids" not in vals and product:
                company = self.env.company
                charge = self.env["friend.service.order"].browse(
                    vals.get("order_id")
                )
                if charge:
                    company = charge.company_id or company
                taxes = product.taxes_id
                if hasattr(taxes, "_filter_taxes_by_company"):
                    taxes = taxes._filter_taxes_by_company(company)
                else:
                    taxes = taxes.filtered(
                        lambda tax, company=company: tax.company_id == company
                        or not tax.company_id
                    )
                if taxes:
                    vals["tax_ids"] = [(6, 0, taxes.ids)]
        lines = super().create(vals_list)
        for line in lines:
            if line.order_id.state != "draft":
                raise UserError(
                    _("You can only add lines on a draft service order.")
                )
        return lines

    def write(self, vals):
        if self.mapped("order_id").filtered(lambda c: c.state != "draft"):
            raise UserError(
                _("You can only change lines on a draft service order.")
            )
        return super().write(vals)

    def unlink(self):
        if self.filtered("is_service_fee"):
            raise UserError(
                _("The technician service fee cannot be removed.")
            )
        if self.mapped("order_id").filtered(lambda c: c.state != "draft"):
            raise UserError(
                _("You can only remove lines on a draft service order.")
            )
        return super().unlink()
