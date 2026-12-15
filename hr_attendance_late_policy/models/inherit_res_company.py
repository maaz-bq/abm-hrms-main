from odoo import models, fields


class ResCompany(models.Model):
    _inherit = 'res.company'

    late_attendance_policy_ids = fields.Many2many(
        'hr.late.attendance.policy', 'company_id', string='Late Attendance Policies')
