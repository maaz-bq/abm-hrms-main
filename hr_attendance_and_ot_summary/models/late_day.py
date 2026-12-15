# sprite class

from odoo import api, models, fields


class LateDay(models.Model):
    _name = 'hr.attendance.late.day'
    _description = "Late Day"

    date = fields.Date(string='Duty Date')

    schedule_time_start = fields.Datetime(string='Duty Start')
    schedule_time_end = fields.Datetime(string='Duty End')
    ot_time_start = fields.Datetime(string='OT Start')
    ot_time_end = fields.Datetime(string='OT End')

    check_in = fields.Datetime(string='Check In')
    check_out = fields.Datetime(string='Check Out')
    duration = fields.Float(string='Hours')

    schedule_working_hours = fields.Float(string='Duty Hours')

    working_hours = fields.Float(string='Working Hours')
    late_checkin = fields.Float(string='Late Checkin')

    """" Relational Fields """
    attendance_day_list = fields.One2many('hr.attendance.late.time', 'late_day_id', string='Employee Attendance')
    att_summary_line_id = fields.Many2one("hr.attendance.summary.line", string="Absent Summary", required=True,
                                          ondelete='cascade')


class TempLateDay(object):

    def __init__(self, date=None, schedule_time_start=None, schedule_time_end=None, ot_time_start=None,
                 ot_time_end=None, check_in=None, check_out=None, duration=None,
                 schedule_working_hours=None, working_hours=None, attendance_day_list=None, late_checkin=None):
        self.date = date
        self.schedule_time_start = schedule_time_start
        self.schedule_time_end = schedule_time_end
        self.ot_time_start = ot_time_start
        self.ot_time_end = ot_time_end
        self.check_in = check_in
        self.check_out = check_out
        self.duration = duration
        self.schedule_working_hours = schedule_working_hours
        self.working_hours = working_hours
        self.late_checkin = late_checkin
        if attendance_day_list is None:
            self.attendance_day_list = []
        else:
            self.attendance_day_list = attendance_day_list
