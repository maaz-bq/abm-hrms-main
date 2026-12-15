from odoo import fields, models


class ProductCategory(models.Model):
    _inherit = "product.category"
    _order = "sequence, complete_name"

    sequence = fields.Integer(
        string="Sequence",
        default=10,
        index=True,
        help="Gives the display order when browsing product categories.",
    )
