# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo import fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    division_id = fields.Many2one(
        "division",
        string="Division",
        ondelete="restrict",
        index=True,
        help="Bangladesh division for this customer address.",
    )
    district_id = fields.Many2one(
        "district",
        string="District",
        ondelete="restrict",
        index=True,
        domain="[('division_id', '=', division_id)]",
        help="Bangladesh district for this customer address.",
    )
    upazila_id = fields.Many2one(
        "district.thana",
        string="Upazila / Thana",
        ondelete="restrict",
        index=True,
        domain="[('district_id', '=', district_id)]",
        help="Bangladesh upazila / thana for this customer address.",
    )
