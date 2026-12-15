# -*- coding: utf-8 -*-
import json

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class ZiWarrantyRecord(models.Model):
    _name = 'zi.warranty.record'
    _description = 'Warranty Record'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'
    _rec_name = 'product_serial'

    product_serial = fields.Char(required=True, index=True, tracking=True)
    state = fields.Selection(
        selection=[
            ('inactive', 'Inactive'),
            ('active', 'Active'),
            ('expired', 'Expired'),
            ('cancelled', 'Cancelled'),
            ('void', 'Void'),
        ],
        default='inactive',
        required=True,
        tracking=True,
    )
    intercompany = fields.Boolean(default=False, tracking=True)
    origin_erp = fields.Char(
        string='Origin ERP',
        tracking=True,
        help='Source ERP for warranty responsibility (from policy). Preserved on serial redelivery.',
    )
    warranty_provider = fields.Char(
        string='Warranty Provider',
        tracking=True,
        help='ERP company responsible for warranty (from policy). Preserved on serial redelivery.',
    )
    delivering_erp = fields.Char(
        string='Last Delivering ERP',
        tracking=True,
        help='ERP instance that last pushed a delivery/return event for this serial.',
    )
    product_name = fields.Char(tracking=True)
    sold_by_name = fields.Char(string='Sold By')
    sold_by_customer_type = fields.Char(string='Sold By Type')
    delivered_to_name = fields.Char(string='Delivered To')
    delivered_to_customer_type = fields.Char(string='Delivered To Type')
    policy_snapshot_json = fields.Text(string='Policy Snapshot')
    delivery_ref_json = fields.Text(string='Delivery Reference')
    activation_date = fields.Datetime(readonly=True)
    component_line_ids = fields.One2many(
        'zi.warranty.record.component.line',
        'record_id',
        string='Component Lines',
    )

    _sql_constraints = [
        (
            'product_serial_unique',
            'unique(product_serial)',
            'A warranty record already exists for this product serial.',
        ),
    ]

    @api.constrains('product_serial')
    def _check_product_serial(self):
        for record in self:
            serial = (record.product_serial or '').strip()
            if not serial:
                raise ValidationError(_('Product serial is required.'))

    def set_policy_snapshot(self, snapshot):
        self.ensure_one()
        if snapshot is None:
            self.policy_snapshot_json = False
        else:
            self.policy_snapshot_json = json.dumps(snapshot, indent=2, default=str)

    def set_delivery_ref(self, delivery_ref):
        self.ensure_one()
        if delivery_ref is None:
            self.delivery_ref_json = False
        else:
            self.delivery_ref_json = json.dumps(delivery_ref, indent=2, default=str)
