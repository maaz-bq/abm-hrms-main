# -*- coding: utf-8 -*-
from odoo import fields, models


class HrWorkLocation(models.Model):
    _name = 'hr.work.location'
    _inherit = ['hr.work.location', 'mail.thread']
    _rec_names_search = ['name', 'location_code']

    location_code = fields.Char(
        string='Location Code',
        index=True,
        tracking=True,
        help='Matched to Location No on the company ERP stock location. '
             'Empty means the employee is sent without a work location.',
    )
