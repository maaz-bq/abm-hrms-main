from odoo import models, fields


class InheritAttendanceSummaryLine(models.Model):
    _inherit = 'hr.leave'

    attendance_line_id = fields.Many2one(
        'hr.attendance.line',
        string='Attendance Line',
        ondelete='set null',  # Don't delete leave when attendance line is deleted
        help='The attendance line this leave is linked to'
    )