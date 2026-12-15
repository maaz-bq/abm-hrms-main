# -*- coding: utf-8 -*-
from odoo import fields, models


class HrEmployeePublic(models.Model):
    _inherit = 'hr.employee.public'

    # Stored columns from hr.employee (this module). Declared here so the
    # public SQL view includes them and non-HR searches do not AccessError.
    is_allow_app = fields.Boolean(string='Allow Mobile App?', readonly=True)
    access_token = fields.Char(string='Mobile Access Token', readonly=True)
