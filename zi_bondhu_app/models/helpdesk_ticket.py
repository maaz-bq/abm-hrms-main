# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools.translate import _

from ..friend_constants import (
    HELPDESK_STAGE_ASSIGNED_XMLID,
    HELPDESK_STAGE_AWAITING_XMLID,
    user_is_friend,
)
from ..friend_helpdesk_api import _build_friend_ticket_visibility_domain

_FRIEND_ASSIGNEE_DOMAIN = (
    "'|', ('is_technician', '=', True), ('is_plumber', '=', True), "
    "('is_approved', '=', True)"
)
_USER_ID_DOMAIN = (
    "team_id and ['|', '&', ('share', '=', False), ('id', 'in', user_ids), "
    "'&', %s] or ['|', ('share', '=', False), '&', %s]"
) % (_FRIEND_ASSIGNEE_DOMAIN, _FRIEND_ASSIGNEE_DOMAIN)


class HelpdeskTicket(models.Model):
    _inherit = "helpdesk.ticket"
    _order = "create_date desc, id desc"

    contact_person_number = fields.Char(
        string="Contact Person Number", tracking=True
    )
    customer_type = fields.Selection(
        selection=[
            ("new", "New"),
            ("existing", "Existing"),
        ],
        string="Customer Type",
        tracking=True,
    )
    default_service_lead_time = fields.Integer(
        string="Default Service Lead Time (hours)", tracking=True
    )
    division_id = fields.Many2one("division", string="Division", tracking=True)
    district_id = fields.Many2one("district", string="District", tracking=True)
    upazila_id = fields.Many2one(
        "district.thana", string="Upazila / Thana", tracking=True
    )
    product_type = fields.Char(string="Product Type", tracking=True)
    model_name = fields.Char(string="Model Name", tracking=True)
    product_serial_number = fields.Char(
        string="Product Serial Number", tracking=True
    )
    is_product_broken = fields.Boolean(
        string="Is Product Broken", tracking=True
    )
    is_without_barcode = fields.Boolean(
        string="Is Without Barcode", tracking=True
    )
    technician_note = fields.Html(
        string="Technician Note",
        sanitize_style=True,
    )
    user_id = fields.Many2one(domain=_USER_ID_DOMAIN)

    @api.model
    def _friend_assigned_stage(self):
        return self.env.ref(HELPDESK_STAGE_ASSIGNED_XMLID, raise_if_not_found=False)

    def _friend_stage_for_user_assignment(self, user_id):
        if user_id:
            stage = self._friend_assigned_stage()
        else:
            stage = self.env.ref(
                HELPDESK_STAGE_AWAITING_XMLID, raise_if_not_found=False
            )
        if not stage:
            return False
        return stage.id

    @api.depends("team_id")
    def _compute_user_id(self):
        friend_tickets = self.filtered(
            lambda ticket: ticket.user_id
            and ticket.user_id.share
            and user_is_friend(ticket.user_id)
            and ticket.user_id.is_approved
        )
        super(HelpdeskTicket, self - friend_tickets)._compute_user_id()

    def write(self, vals):
        if "user_id" in vals:
            stage_id = self._friend_stage_for_user_assignment(vals.get("user_id"))
            if stage_id:
                vals = dict(vals)
                vals["stage_id"] = stage_id
        return super().write(vals)

    def assign_to_me(self):
        user = self.env.user
        if user.sudo().share and user_is_friend(user):
            tickets = self.sudo()
            assigned_to_other = tickets.filtered(
                lambda ticket: ticket.user_id and ticket.user_id != user
            )
            if assigned_to_other:
                raise UserError(
                    _("This helpdesk ticket is already assigned to another user.")
                )
            for ticket in tickets.filtered(lambda rec: not rec.user_id):
                domain = _build_friend_ticket_visibility_domain(self.env) + [
                    ("id", "=", ticket.id)
                ]
                if not self.env["helpdesk.ticket"].sudo().search_count(domain):
                    raise UserError(
                        _("You are not allowed to update this helpdesk ticket.")
                    )
            # sudo: company record rules must not block claiming visible tickets
            tickets.write({"user_id": user.id})
            return True
        return super().assign_to_me()
