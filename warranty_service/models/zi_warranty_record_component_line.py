# -*- coding: utf-8 -*-
from odoo import fields, models


class ZiWarrantyRecordComponentLine(models.Model):
    _name = 'zi.warranty.record.component.line'
    _description = 'Warranty Record Component Line'
    _order = 'id'

    record_id = fields.Many2one(
        'zi.warranty.record',
        required=True,
        ondelete='cascade',
    )
    component_serial = fields.Char(required=True, index=True)
    product_name = fields.Char()
    period_unit = fields.Selection(
        selection=[
            ('days', 'Days'),
            ('months', 'Months'),
            ('years', 'Years'),
        ],
    )
    period_value = fields.Integer()
    same_as_product = fields.Boolean()
    state = fields.Selection(
        selection=[
            ('inactive', 'Inactive'),
            ('active', 'Active'),
            ('expired', 'Expired'),
            ('cancelled', 'Cancelled'),
            ('void', 'Void'),
            ('replaced', 'Replaced'),
        ],
        default='inactive',
        required=True,
    )
