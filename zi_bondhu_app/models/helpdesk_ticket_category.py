# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools.safe_eval import safe_eval
from odoo.tools.translate import _


class HelpdeskTicketCategory(models.Model):
    _name = "helpdesk.ticket.category"
    _inherit = ["helpdesk.ticket.category", "mail.thread", "mail.activity.mixin"]

    name = fields.Char(required=True, translate=True, tracking=True)
    sequence = fields.Integer(default=10, tracking=True)
    active = fields.Boolean(default=True, tracking=True)
    parent_id = fields.Many2one(
        "helpdesk.ticket.category",
        "Parent Category",
        index=True,
        ondelete="cascade",
        tracking=True,
    )
    company_id = fields.Many2one(
        comodel_name="res.company",
        string="Company",
        default=lambda self: self.env.company,
        tracking=True,
    )
    show_in_portal = fields.Boolean(default=True, tracking=True)
    service_fee_applicable = fields.Boolean(
        string="Service fee applicable",
        default=False,
        tracking=True,
        help="When enabled, Friend sale orders linked to tickets in this category "
        "automatically include the configured service order product.",
    )
    service_fee_product_id = fields.Many2one(
        "product.product",
        string="Service fee product",
        domain="[('sale_ok', '=', True)]",
        tracking=True,
        help="Product auto-added as the non-removable service order line on quotations. "
        "Does not need 'Can be Service' — technicians cannot add this product manually; "
        "only products with 'Can be Service' appear in the app catalog.",
    )
    service_fee_paid_by_company = fields.Boolean(
        string="Service fee paid by company",
        default=False,
        tracking=True,
        help="When the service fee applies, the company pays it on a separate "
        "service order created when the ticket reaches Done. The customer "
        "bill then has spare parts only.",
    )
    ticket_count = fields.Integer(compute="_compute_ticket_count")

    def _compute_ticket_count(self):
        ticket_data = self.env["helpdesk.ticket"]._read_group(
            [("category_id", "in", self.ids)],
            ["category_id"],
            ["__count"],
        )
        counts = {category.id: count for category, count in ticket_data}
        for category in self:
            category.ticket_count = counts.get(category.id, 0)

    def action_view_tickets(self):
        self.ensure_one()
        action = self.env["ir.actions.actions"]._for_xml_id(
            "helpdesk_mgmt.helpdesk_ticket_action"
        )
        action = dict(action)
        action["domain"] = [("category_id", "=", self.id)]
        context = action.get("context") or {}
        if isinstance(context, str):
            context = safe_eval(context)
        action["context"] = {
            **context,
            "default_category_id": self.id,
        }
        return action

    @api.onchange("service_fee_applicable")
    def _onchange_service_fee_applicable(self):
        if not self.service_fee_applicable:
            self.service_fee_paid_by_company = False

    @api.constrains(
        "service_fee_applicable",
        "service_fee_product_id",
        "service_fee_paid_by_company",
    )
    def _check_service_fee_product_required(self):
        for category in self:
            if category.service_fee_paid_by_company and not category.service_fee_applicable:
                raise ValidationError(
                    _(
                        "Category '%s' cannot be paid by the company "
                        "unless the service fee applies."
                    )
                    % category.display_name
                )
            if category.service_fee_applicable and not category.service_fee_product_id:
                raise ValidationError(
                    _(
                        "Select a service order product for category '%s' "
                        "or disable service order applicable."
                    )
                    % category.display_name
                )

    @api.ondelete(at_uninstall=False)
    def _unlink_if_used_on_tickets(self):
        used_categories = (
            self.env["helpdesk.ticket"]
            .search([("category_id", "in", self.ids)])
            .mapped("category_id")
        )
        if used_categories:
            raise UserError(
                _("Cannot delete category used on helpdesk tickets: %s")
                % ", ".join(used_categories.mapped("name"))
            )

    def _friend_service_order_product(self):
        """Return the product to auto-add for this category, if any."""
        self.ensure_one()
        if not self.service_fee_applicable or not self.service_fee_product_id:
            return self.env["product.product"]
        return self.service_fee_product_id

    @api.model
    def _friend_service_order_product_ids(self):
        return self.search(
            [
                ("service_fee_applicable", "=", True),
                ("service_fee_product_id", "!=", False),
            ]
        ).mapped("service_fee_product_id").ids

    @api.model
    def _friend_default_service_fee_product(self):
        template = self.env.ref(
            "zi_bondhu_app.product_template_technician_service_charge",
            raise_if_not_found=False,
        )
        return template.sudo().product_variant_id if template else self.env["product.product"]

    @api.model
    def sync_friend_standard_categories(self):
        """Ensure standard category xmlids exist without overwriting configuration."""
        product = self._friend_default_service_fee_product()
        specs = [
            ("zi_bondhu_app.helpdesk_ticket_category_service", "Service", 10, True),
            (
                "zi_bondhu_app.helpdesk_ticket_category_reinstallation",
                "Re-Installation",
                15,
                False,
            ),
            (
                "zi_bondhu_app.helpdesk_ticket_category_maintenance",
                "Maintenance",
                20,
                True,
            ),
        ]
        for xmlid, name, sequence, applicable in specs:
            if self.env.ref(xmlid, raise_if_not_found=False):
                continue
            existing = self.sudo().search([("name", "=", name)], limit=1)
            if existing:
                self.env["ir.model.data"]._update_xmlids(
                    [
                        {
                            "xml_id": xmlid,
                            "record": existing,
                            "noupdate": True,
                        }
                    ]
                )
                continue
            new_category = self.sudo().create(
                {
                    "name": name,
                    "sequence": sequence,
                    "show_in_portal": True,
                    "service_fee_applicable": applicable,
                    "service_fee_product_id": product.id
                    if applicable and product
                    else False,
                }
            )
            self.env["ir.model.data"]._update_xmlids(
                [
                    {
                        "xml_id": xmlid,
                        "record": new_category,
                        "noupdate": True,
                    }
                ]
            )
