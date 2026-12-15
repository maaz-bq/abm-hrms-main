from enum import unique

from odoo import models, fields


class HRLateAttendancePolicy(models.Model):
    _name = 'hr.late.attendance.policy'
    _description = 'Late Attendance Policy'
    _inherit = ['mail.thread']

    name = fields.Char(string='Name', required=True, tracking=True)
    policy_select_field = fields.Selection([
        ('company', 'By Company'),
        ('unit', 'By Unit'),
        ('job', 'By Job'),
        ('employee', 'By Employee')
    ], string='Selection Field', default='company',tracking=True)
    grace_time = fields.Integer(string='Grace Time in Minutes', default=5,tracking=True)
    everyday = fields.Boolean(string='Everyday', default=False,tracking=True)
    number_of_days = fields.Integer(string='Number of Days', default=0,tracking=True)
    company_ids = fields.Many2many(
        'res.company', string='Company',tracking=True)
    sequence = fields.Integer('Sequence', default=1, required=True,tracking=True)
    operating_unit_ids = fields.Many2many('operating.unit', string='Operating Units',tracking=True)
    job_ids = fields.Many2many('hr.job', string='Jobs',tracking=True)
    employee_ids = fields.Many2many('hr.employee', string='Employees',tracking=True)

    _sql_constraints = [
        ('sequence_unique', 'unique(sequence)', 'The sequence must be unique.')
    ]
