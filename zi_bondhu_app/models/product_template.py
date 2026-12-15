# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    service_ok = fields.Boolean(
        string="Can be Service",
        default=False,
        help="If checked, this product can be offered as a service by Friend technicians.",
    )
    convenience_ok = fields.Boolean(
        string="Convenience Product",
        default=False,
        help=(
            "If checked, technicians can set the unit price when adding this "
            "product to a quotation from the ZI Bondhu app."
        ),
    )
