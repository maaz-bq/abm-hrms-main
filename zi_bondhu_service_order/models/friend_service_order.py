# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools.translate import _

from odoo.addons.zi_bondhu_app.friend_constants import (
    HELPDESK_STAGE_DONE_XMLID,
    HELPDESK_STAGE_PAYMENT_REQUESTED_XMLID,
)


class FriendServiceOrder(models.Model):
    _name = "friend.service.order"
    _description = "Friend Service Order"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "id desc"
    _check_company_auto = True

    name = fields.Char(
        string="Reference",
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _("New"),
        tracking=True,
    )
    payer_type = fields.Selection(
        selection=[
            ("customer", "Customer"),
            ("company", "Company"),
        ],
        string="Payer",
        required=True,
        default="customer",
        tracking=True,
        index=True,
    )
    state = fields.Selection(
        selection=[
            ("draft", "Draft"),
            ("confirmed", "Confirmed"),
            ("pending_verification", "Pending Verification"),
            ("paid_to_portal", "Paid to Portal"),
            ("paid_to_technician", "Paid to Technician"),
            ("cancelled", "Cancelled"),
        ],
        string="Status",
        default="draft",
        required=True,
        tracking=True,
        copy=False,
        index=True,
    )
    ticket_id = fields.Many2one(
        "helpdesk.ticket",
        string="Ticket",
        required=True,
        ondelete="restrict",
        index=True,
        tracking=True,
        check_company=True,
    )
    ticket_number = fields.Char(
        related="ticket_id.number",
        string="Ticket Number",
        store=True,
        index=True,
    )
    partner_id = fields.Many2one(
        "res.partner",
        string="Customer",
        required=True,
        tracking=True,
        check_company=True,
    )
    technician_id = fields.Many2one(
        "res.users",
        string="Technician",
        required=True,
        tracking=True,
        index=True,
    )
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    line_ids = fields.One2many(
        "friend.service.order.line",
        "order_id",
        string="Lines",
        copy=True,
    )
    amount_untaxed = fields.Monetary(
        string="Untaxed Amount",
        compute="_compute_amounts",
        store=True,
        currency_field="currency_id",
    )
    amount_tax = fields.Monetary(
        string="Taxes",
        compute="_compute_amounts",
        store=True,
        currency_field="currency_id",
    )
    amount_total = fields.Monetary(
        string="Total",
        compute="_compute_amounts",
        store=True,
        currency_field="currency_id",
    )
    tax_totals = fields.Binary(
        string="Tax Totals",
        compute="_compute_tax_totals",
        exportable=False,
    )
    currency_id = fields.Many2one(
        "res.currency",
        string="Currency",
        related="company_id.currency_id",
        store=True,
        readonly=True,
    )
    tax_country_id = fields.Many2one(
        comodel_name="res.country",
        compute="_compute_tax_country_id",
    )
    portal_payment_reference = fields.Char(
        string="Portal Payment Reference",
        copy=False,
        tracking=True,
        index=True,
        help="Gateway transaction reference entered by the technician.",
    )
    portal_payment_date = fields.Date(
        string="Portal Payment Date",
        copy=False,
        tracking=True,
    )
    verified_by_id = fields.Many2one(
        "res.users",
        string="Verified By",
        copy=False,
        readonly=True,
        tracking=True,
    )
    verified_date = fields.Datetime(
        string="Verified On",
        copy=False,
        readonly=True,
        tracking=True,
    )
    notes = fields.Text(string="Notes")

    _sql_constraints = [
        (
            "friend_service_order_portal_ref_unique",
            "unique(portal_payment_reference)",
            "Portal payment reference must be unique.",
        ),
        (
            "friend_service_order_ticket_payer_unique",
            "unique(ticket_id, payer_type)",
            "Only one service order is allowed per ticket and payer.",
        ),
    ]

    @api.depends("company_id")
    def _compute_tax_country_id(self):
        for record in self:
            company = record.company_id
            record.tax_country_id = (
                company.account_fiscal_country_id.id
                if company and "account_fiscal_country_id" in company._fields
                else (company.country_id.id if company else False)
            )

    @api.depends(
        "line_ids.price_subtotal",
        "line_ids.price_tax",
        "line_ids.price_total",
        "line_ids.tax_ids",
        "currency_id",
        "company_id",
    )
    def _compute_amounts(self):
        AccountTax = self.env["account.tax"]
        for record in self:
            base_lines = [
                line._prepare_base_line_for_taxes_computation()
                for line in record.line_ids
            ]
            AccountTax._add_tax_details_in_base_lines(base_lines, record.company_id)
            AccountTax._round_base_lines_tax_details(base_lines, record.company_id)
            tax_totals = AccountTax._get_tax_totals_summary(
                base_lines=base_lines,
                currency=record.currency_id or record.company_id.currency_id,
                company=record.company_id,
            )
            record.amount_untaxed = tax_totals["base_amount_currency"]
            record.amount_tax = tax_totals["tax_amount_currency"]
            record.amount_total = tax_totals["total_amount_currency"]

    @api.depends_context("lang")
    @api.depends(
        "line_ids.price_subtotal",
        "line_ids.tax_ids",
        "currency_id",
        "company_id",
    )
    def _compute_tax_totals(self):
        AccountTax = self.env["account.tax"]
        for record in self:
            base_lines = [
                line._prepare_base_line_for_taxes_computation()
                for line in record.line_ids
            ]
            AccountTax._add_tax_details_in_base_lines(base_lines, record.company_id)
            AccountTax._round_base_lines_tax_details(base_lines, record.company_id)
            record.tax_totals = AccountTax._get_tax_totals_summary(
                base_lines=base_lines,
                currency=record.currency_id or record.company_id.currency_id,
                company=record.company_id,
            )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", _("New")) == _("New"):
                vals["name"] = (
                    self.env["ir.sequence"].next_by_code("friend.service.order")
                    or _("New")
                )
            ticket_id = vals.get("ticket_id")
            payer_type = vals.get("payer_type") or "customer"
            if ticket_id:
                existing = self.sudo().search(
                    [
                        ("ticket_id", "=", ticket_id),
                        ("payer_type", "=", payer_type),
                    ],
                    limit=1,
                )
                if existing:
                    raise ValidationError(
                        _(
                            "Ticket %s already has a %s service order (%s)."
                        )
                        % (
                            existing.ticket_id.display_name,
                            existing.payer_type,
                            existing.name,
                        )
                    )
            if ticket_id and not vals.get("partner_id"):
                ticket = self.env["helpdesk.ticket"].browse(ticket_id)
                vals["partner_id"] = ticket.partner_id.id
            if ticket_id and not vals.get("technician_id"):
                ticket = self.env["helpdesk.ticket"].browse(ticket_id)
                vals["technician_id"] = ticket.user_id.id or self.env.user.id
            if ticket_id and not vals.get("company_id"):
                # Always follow the ticket company. Friend technicians may belong to
                # another company (e.g. Green Dot) than the helpdesk ticket.
                ticket = self.env["helpdesk.ticket"].browse(ticket_id)
                vals["company_id"] = (
                    ticket.company_id.id or self.env.company.id
                )
        records = super().create(vals_list)
        for record in records.filtered(
            lambda rec: rec.payer_type == "customer" and rec.state == "draft"
        ):
            record._append_service_fee_line_if_needed()
        return records

    def write(self, vals):
        if "portal_payment_reference" in vals:
            ref = vals.get("portal_payment_reference")
            if ref is not None and not str(ref).strip():
                vals["portal_payment_reference"] = False
            elif ref:
                vals["portal_payment_reference"] = str(ref).strip()
                ref = vals["portal_payment_reference"]
                # Check before dirtying the field so flush does not hit the SQL
                # unique index before the Python constraint can raise.
                for record in self:
                    duplicate = self.sudo().search(
                        [
                            ("portal_payment_reference", "=", ref),
                            ("id", "!=", record.id),
                        ],
                        limit=1,
                    )
                    if duplicate:
                        raise ValidationError(
                            _(
                                "Portal payment reference '%s' is already used on %s."
                            )
                            % (ref, duplicate.name)
                        )
        return super().write(vals)

    @api.constrains("ticket_id")
    def _check_ticket_unique(self):
        for record in self:
            if not record.ticket_id:
                continue
            duplicate = self.sudo().search(
                [
                    ("ticket_id", "=", record.ticket_id.id),
                    ("payer_type", "=", record.payer_type),
                    ("id", "!=", record.id),
                ],
                limit=1,
            )
            if duplicate:
                raise ValidationError(
                    _(
                        "Ticket %s already has a %s service order (%s)."
                    )
                    % (
                        record.ticket_id.display_name,
                        record.payer_type,
                        duplicate.name,
                    )
                )

    @api.constrains("portal_payment_reference")
    def _check_portal_payment_reference_unique(self):
        for record in self:
            ref = record.portal_payment_reference
            if not ref:
                continue
            duplicate = self.sudo().search(
                [
                    ("portal_payment_reference", "=", ref),
                    ("id", "!=", record.id),
                ],
                limit=1,
            )
            if duplicate:
                raise ValidationError(
                    _("Portal payment reference '%s' is already used on %s.")
                    % (ref, duplicate.name)
                )

    def action_download_invoice_pdf(self):
        """Download the ZI Bondhu service order invoice PDF."""
        self.ensure_one()
        return self.env.ref(
            "zi_bondhu_service_order.action_report_friend_service_order_invoice"
        ).report_action(self)

    def _invoice_ticket_number(self):
        self.ensure_one()
        ticket = self.ticket_id
        if "crm_ticket_number" in ticket._fields and ticket.crm_ticket_number:
            return ticket.crm_ticket_number
        return ticket.number or self.ticket_number or ""

    def _invoice_customer_name(self):
        self.ensure_one()
        partner = self.partner_id.sudo() if self.partner_id else False
        if partner and partner.name:
            return partner.name
        ticket = self.ticket_id
        return ticket.partner_name or ""

    def _invoice_customer_phone(self):
        self.ensure_one()
        partner = self.partner_id.sudo() if self.partner_id else False
        if partner:
            phone = (partner.mobile or partner.phone or "").strip()
            if phone:
                return phone
        ticket = self.ticket_id
        if "contact_person_number" in ticket._fields:
            return (ticket.contact_person_number or "").strip()
        return ""

    def _invoice_customer_address(self):
        self.ensure_one()
        partner = self.partner_id.sudo() if self.partner_id else False
        ticket = self.ticket_id
        parts = []
        if partner and partner.street:
            parts.append(partner.street.strip())
        elif partner:
            for part in (partner.street2, partner.city):
                if part:
                    parts.append(part.strip())
        # Append ticket location hierarchy when not already present in street.
        for loc in (
            ticket.upazila_id.name if ticket.upazila_id else False,
            ticket.district_id.name if ticket.district_id else False,
        ):
            if not loc:
                continue
            label = loc.strip()
            if label and not any(label.lower() in (part or "").lower() for part in parts):
                parts.append(label)
        if parts:
            return ", ".join(parts)
        if partner and partner.zip:
            return partner.zip
        return ""

    def _invoice_line_name(self, line):
        """Product label without internal reference prefix (matches sample invoice)."""
        product = line.product_id
        if product:
            return product.with_context(display_default_code=False).display_name or line.name or ""
        name = (line.name or "").strip()
        if name.startswith("[") and "]" in name:
            return name.split("]", 1)[1].strip() or name
        return name

    def _invoice_line_taxes(self, line):
        """Comma-separated tax labels for the invoice line."""
        labels = []
        for tax in line.tax_ids:
            labels.append(tax.invoice_label or tax.name or "")
        return ", ".join(label for label in labels if label)

    def _invoice_warranty_label(self):
        """Warranty status line for the invoice (placeholder until warranty module)."""
        self.ensure_one()
        return _("Out of warranty")

    def _invoice_currency_label(self):
        self.ensure_one()
        currency = self.currency_id
        if currency and currency.name:
            return currency.name
        return "BDT"

    def _invoice_amount_display(self, amount):
        """Match sample invoice amounts: 'BDT 1500.00' (no thousands separators)."""
        self.ensure_one()
        return f"{self._invoice_currency_label()} {float(amount):.2f}"

    @api.model
    def friend_service_order_invoice_assets(self):
        """Embedded logo / helpline for the service order invoice PDF.

        Bengali webfont is intentionally not embedded: a full TTF as a data-URI
        bloats the HTML and can cause wkhtmltopdf to drop the footer/helpline.
        """
        import base64
        import os

        from odoo.tools.misc import file_path

        assets = {"bengali_font": False}
        for key, relpath in (
            ("logo", "zi_bondhu_service_order/static/img/zi_bondhu_invoice_logo.jpeg"),
            (
                "helpline",
                "zi_bondhu_service_order/static/img/zi_bondhu_invoice_helpline.jpeg",
            ),
        ):
            try:
                path = file_path(relpath)
            except FileNotFoundError:
                path = None
            if path and os.path.isfile(path):
                with open(path, "rb") as image_file:
                    assets[key] = base64.b64encode(image_file.read())
            else:
                assets[key] = False
        return assets

    def _fee_paid_by_company(self):
        """True when this ticket's category fee is paid by the company."""
        self.ensure_one()
        category = self.ticket_id.category_id
        return bool(
            category
            and category.service_fee_applicable
            and category.service_fee_paid_by_company
        )

    def _append_service_fee_line_if_needed(self):
        """Auto-add category service fee on the customer bill.

        Company-paid fees are posted on the company order when the ticket
        reaches Done, not on the customer bill.
        """
        self.ensure_one()
        if self.payer_type != "customer" or self._fee_paid_by_company():
            return
        category = self.ticket_id.category_id
        if not category:
            return
        product = category._friend_service_order_product()
        if not product:
            return
        if product.id in self.line_ids.mapped("product_id").ids:
            return
        self.write(
            {
                "line_ids": [
                    (
                        0,
                        0,
                        {
                            "product_id": product.id,
                            "quantity": 1.0,
                            "line_type": "service_fee",
                            "is_service_fee": True,
                        },
                    )
                ]
            }
        )

    def _ensure_draft(self):
        for record in self:
            if record.state != "draft":
                raise UserError(
                    _("Only draft service orders can be edited (%s).")
                    % record.name
                )

    @api.constrains("payer_type", "state", "line_ids", "line_ids.line_type")
    def _check_company_order_is_fee_only(self):
        for record in self:
            if record.payer_type != "company" or record.state == "draft":
                continue
            fee_lines = record.line_ids.filtered(
                lambda line: line.line_type == "service_fee" or line.is_service_fee
            )
            if len(record.line_ids) != 1 or len(fee_lines) != 1:
                raise ValidationError(
                    _(
                        "Company service order %s must contain exactly one "
                        "service fee line."
                    )
                    % record.name
                )

    def action_confirm(self):
        """Confirm this record (Draft → Confirmed). Prefer confirm_visit_billing."""
        for record in self:
            if record.state != "draft":
                raise UserError(
                    _("Only draft records can be confirmed (%s).") % record.name
                )
            if record.payer_type == "company":
                fee_lines = record.line_ids.filtered(
                    lambda line: line.line_type == "service_fee" or line.is_service_fee
                )
                if len(record.line_ids) != 1 or len(fee_lines) != 1:
                    raise UserError(
                        _(
                            "Company service order %s must contain exactly one "
                            "service fee line."
                        )
                        % record.name
                    )
            elif not record.line_ids and not record._fee_paid_by_company():
                raise UserError(
                    _("Add at least one line before confirming %s.") % record.name
                )
        self.write({"state": "confirmed"})
        return True

    @api.model
    def confirm_visit_billing(self, ticket):
        """Confirm the customer service order for the visit."""
        ticket.ensure_one()
        records = self.search(
            [("ticket_id", "=", ticket.id), ("payer_type", "=", "customer")]
        )
        if not records:
            raise UserError(_("No customer service order found for this ticket."))
        if len(records) > 1:
            raise UserError(
                _("Ticket %s has multiple customer service orders.")
                % (ticket.number or ticket.id)
            )
        to_confirm = records.filtered(lambda r: r.state == "draft")
        to_confirm.action_confirm()
        self._move_ticket_to_payment_requested(ticket)
        return records

    @api.model
    def _move_ticket_to_payment_requested(self, ticket):
        # Done, Cancelled, and Rejected are all closed. Do not pull a closed
        # ticket back to Payment Requested if confirm is called again.
        if ticket.stage_id and ticket.stage_id.closed:
            return
        payment_stage = self.env.ref(
            HELPDESK_STAGE_PAYMENT_REQUESTED_XMLID, raise_if_not_found=False
        )
        if payment_stage and ticket.stage_id != payment_stage:
            ticket.sudo().write({"stage_id": payment_stage.id})

    def action_mark_paid_via_portal(self, reference, payment_date=None):
        """Friend / back office: Confirmed → Pending Verification with reference."""
        self.ensure_one()
        if self.state != "confirmed":
            raise UserError(
                _("Record must be Confirmed before marking paid via portal.")
            )
        if self.amount_total <= 0:
            raise UserError(
                _(
                    "Total is zero. Use Paid to Technician instead "
                    "of portal payment."
                )
            )
        ref = (reference or "").strip()
        if not ref:
            raise UserError(_("Portal payment reference is required."))
        vals = {
            "portal_payment_reference": ref,
            "state": "pending_verification",
        }
        if payment_date:
            vals["portal_payment_date"] = payment_date
        self.write(vals)
        return True

    def action_verify_portal_payment(self):
        """Back office: Pending Verification → Paid to Portal."""
        for record in self:
            if record.state != "pending_verification":
                raise UserError(
                    _("Only Pending Verification records can be verified (%s).")
                    % record.name
                )
            if not record.portal_payment_reference:
                raise UserError(
                    _("Portal payment reference is missing on %s.") % record.name
                )
        self.write(
            {
                "state": "paid_to_portal",
                "verified_by_id": self.env.user.id,
                "verified_date": fields.Datetime.now(),
            }
        )
        return True

    def action_mark_paid_to_technician(self):
        """Back office or Friend API: complete technician disbursement."""
        for record in self:
            allowed = False
            if record.state == "confirmed" and record.amount_total <= 0:
                allowed = True
            elif record.state == "paid_to_portal":
                allowed = True
            if not allowed:
                raise UserError(
                    _(
                        "Cannot mark %s as Paid to Technician from state %s."
                    )
                    % (record.name, record.state)
                )
        self.write({"state": "paid_to_technician"})
        return True

    def action_reset_to_draft(self):
        for record in self:
            if record.state not in ("confirmed", "pending_verification"):
                raise UserError(
                    _("Cannot reset %s to draft from state %s.")
                    % (record.name, record.state)
                )
        self.write(
            {
                "state": "draft",
                "portal_payment_reference": False,
                "portal_payment_date": False,
                "verified_by_id": False,
                "verified_date": False,
            }
        )
        return True

    @api.model
    def get_or_create_for_ticket(self, ticket, technician=None):
        """Ensure the customer service order exists for a ticket."""
        ticket.ensure_one()
        existing = self.search(
            [("ticket_id", "=", ticket.id), ("payer_type", "=", "customer")],
            limit=1,
        )
        if existing:
            return existing
        technician = technician or ticket.user_id or self.env.user
        if not ticket.partner_id:
            raise UserError(_("Ticket has no customer partner."))
        # Prefer ticket company so friends whose default company differs still work.
        company = ticket.company_id or self.env.company
        return self.create(
            {
                "payer_type": "customer",
                "ticket_id": ticket.id,
                "partner_id": ticket.partner_id.id,
                "technician_id": technician.id,
                "company_id": company.id,
            }
        )

    @api.model
    def get_or_create_customer_for_ticket(self, ticket, technician=None):
        """Compatibility alias for the customer service order."""
        return self.get_or_create_for_ticket(ticket, technician=technician)

    @api.model
    def _ensure_company_fee_on_done(self, ticket):
        """Post a confirmed fee-only company order when the category says so.

        Skipped when the customer bill already has a service fee, so a category
        change after the customer was billed does not charge the fee twice.
        """
        ticket.ensure_one()
        # CRM users are portal users. The category and its fee product sit
        # behind internal record rules, so this system posting reads them
        # as superuser. The ticket record itself is still the caller's row.
        ticket = ticket.sudo()
        done = self.env.ref(HELPDESK_STAGE_DONE_XMLID, raise_if_not_found=False)
        if not done or ticket.stage_id != done:
            return self.browse()
        category = ticket.category_id
        if (
            not category
            or not category.service_fee_applicable
            or not category.service_fee_paid_by_company
        ):
            return self.browse()
        product = category._friend_service_order_product()
        if not product:
            return self.browse()
        existing = self.sudo().search(
            [("ticket_id", "=", ticket.id), ("payer_type", "=", "company")],
            limit=1,
        )
        if existing:
            if existing.state == "cancelled":
                technician = ticket.user_id
                if not technician:
                    raise UserError(
                        _(
                            "Assign a technician before closing ticket %s. "
                            "The company service fee needs a technician."
                        )
                        % (ticket.number or ticket.id)
                    )
                # Restoring a reversed fee must not resend the original
                # invoice payload. The reversal notice waits on the CRM shape.
                existing.with_context(skip_friend_crm_push=True).write(
                    {
                        "state": "confirmed",
                        "technician_id": technician.id,
                    }
                )
            return existing
        customer = self.sudo().search(
            [("ticket_id", "=", ticket.id), ("payer_type", "=", "customer")],
            limit=1,
        )
        if customer and customer.line_ids.filtered(
            lambda line: line.is_service_fee or line.line_type == "service_fee"
        ):
            return self.browse()
        if not ticket.partner_id:
            raise UserError(
                _("Ticket %s has no customer, so the company service fee "
                  "cannot be posted.")
                % (ticket.number or ticket.id)
            )
        technician = ticket.user_id
        if not technician:
            raise UserError(
                _("Assign a technician before closing ticket %s. "
                  "The company service fee needs a technician.")
                % (ticket.number or ticket.id)
            )
        company = ticket.company_id or self.env.company
        order = self.sudo().create(
            {
                "payer_type": "company",
                "state": "draft",
                "ticket_id": ticket.id,
                "partner_id": ticket.partner_id.id,
                "technician_id": technician.id,
                "company_id": company.id,
            }
        )
        order.write(
            {
                "line_ids": [
                    (
                        0,
                        0,
                        {
                            "product_id": product.id,
                            "quantity": 1.0,
                            "line_type": "service_fee",
                            "is_service_fee": True,
                        },
                    )
                ]
            }
        )
        order.action_confirm()
        return order

    @api.model
    def _cancel_company_fee(self, ticket):
        """Reverse the company fee when the ticket leaves Done for Cancelled or Review."""
        ticket.ensure_one()
        orders = self.sudo().search(
            [
                ("ticket_id", "=", ticket.id),
                ("payer_type", "=", "company"),
                ("state", "!=", "cancelled"),
            ]
        )
        if orders:
            orders.with_context(skip_friend_crm_push=True).write(
                {"state": "cancelled"}
            )
        return orders
