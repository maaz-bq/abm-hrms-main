# -*- coding: utf-8 -*-
from odoo import fields, models


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    is_allow_app = fields.Boolean(
        string='Allow Mobile App?',
        default=False,
        help='Required for Team v4 HRMS login (email + access_token). '
             'Also defined on custom_all_api when that module is installed.',
    )
    access_token = fields.Char(
        string='Mobile Access Token',
        default='',
        copy=False,
    )
