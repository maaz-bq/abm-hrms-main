# -*- coding: utf-8 -*-
from odoo import fields, models


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    limit_checkin_location = fields.Boolean(
        string='Limit Check-in Location',
        default=False,
    )
    allowed_work_location_ids = fields.Many2many(
        'hr.work.location',
        'hr_employee_allowed_work_location_rel',
        'employee_id',
        'work_location_id',
        string='Allowed Work Locations',
        domain="[('company_id', '=', company_id)]",
    )
