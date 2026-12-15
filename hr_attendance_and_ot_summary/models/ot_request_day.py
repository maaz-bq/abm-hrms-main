from odoo import api, models, fields
from datetime import datetime


class OTRequestDay(models.Model):
    _name = 'hr.attendance.ot.request.day'
    _description = 'OT Request Day'

    date = fields.Date(string='Request Date')
    employee_id = fields.Many2one('hr.employee', string='Employee', related='att_summary_line_id.employee_id', store=True)
    from_datetime = fields.Datetime(string='From Date Time')
    to_datetime = fields.Datetime(string='To Date Time')
    total_hours = fields.Float(string='Total Hours', widget="float_time")
    ot_reason = fields.Text(string='OT Reason')
    state = fields.Selection([
        ('to_submit', "To Submit"),
        ('to_approve', "To Approve"),
        ('approved', "Approved"),
        ('refuse', 'Refused'),
    ], string='State')

    """" Relational Fields """
    att_summary_line_id = fields.Many2one("hr.attendance.summary.line", string="OT Request Day List", ondelete='cascade')


class TempOTRequestDay(object):
    def __init__(self, date=None, from_datetime=None, to_datetime=None, total_hours=None, ot_reason=None, state=None):
        self.date = date
        self.from_datetime = from_datetime
        self.to_datetime = to_datetime
        self.total_hours = total_hours
        self.ot_reason = ot_reason
        self.state = state 