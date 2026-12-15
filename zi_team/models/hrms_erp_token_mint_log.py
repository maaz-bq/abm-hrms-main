# -*- coding: utf-8 -*-
from odoo import fields, models


class HrmsErpTokenMintLog(models.Model):
    _name = 'hrms.erp.token.mint.log'
    _description = 'ZI Team JWT mint log'
    _order = 'create_date desc'

    employee_id = fields.Many2one('hr.employee', required=True, index=True, ondelete='cascade')
    hrms_user_id = fields.Integer(string='HRMS user id')
    backend_id = fields.Many2one('hrms.erp.backend', index=True, ondelete='set null')
    backend_code = fields.Selection(related='backend_id.code', store=True)
    act_as_user_id = fields.Integer(string='ERP act_as user id')
    jti = fields.Char(index=True)
    success = fields.Boolean(default=True)
    error = fields.Char()
    exp = fields.Integer(string='Token exp (unix)')
    client = fields.Char(string='User-Agent')
