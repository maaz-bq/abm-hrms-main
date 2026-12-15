from odoo import models, fields


class LeaveDay(models.Model):
    _name = 'hr.attendance.leave.day'
    _description = 'Leave Day Detail'

    date_from = fields.Datetime(string='From')
    date_to = fields.Datetime(string='To')
    number_of_days = fields.Float(string='Duration (days)')
    leave_type_id = fields.Many2one('hr.leave.type', string='Leave Type')
    leave_id = fields.Many2one('hr.leave', string='Leave Request')

    att_summary_line_id = fields.Many2one('hr.attendance.summary.line', string='Summary Line', ondelete='cascade')
