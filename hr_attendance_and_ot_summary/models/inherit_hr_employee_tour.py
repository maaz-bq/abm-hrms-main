from odoo import models, fields


class InheritAttendanceSummaryLine(models.Model):
    _inherit = 'hr.employee.tour'

    attendance_line_id = fields.Many2one(
        'hr.attendance.line',
        string='Attendance Line',
        ondelete='set null',  # Don't delete tour when attendance line is deleted
        help='The attendance line this tour is linked to'
    )