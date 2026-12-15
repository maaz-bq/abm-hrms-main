from odoo import api, models, fields
from datetime import datetime
from odoo.exceptions import UserError


class PresentDay(models.Model):
    _name = 'hr.attendance.present.day'
    _description = 'Present Day'

    date = fields.Date(string='Duty Date')
    schedule_time_start = fields.Datetime(string='Duty Start')
    schedule_time_end = fields.Datetime(string='Duty End')

    check_in = fields.Datetime(string='Check In')
    check_out = fields.Datetime(string='Check Out')
    duration = fields.Float(string='Hours')

    working_hours = fields.Float(string='Present Hours')
    break_time = fields.Float(string='Break Time')
    ot_hours = fields.Float(string='OT Hours', compute='_compute_ot_hours', store=True)
    scheduled_ot_hours = fields.Float(string='Scheduled OT Hours')
    additional_ot_hours = fields.Float(string='Additional OT Hours', compute='_compute_ot_hours', store=True)
    total_ot_hours = fields.Float(string='Total OT Hours', compute='_compute_ot_hours', store=True)

    # New field to mark present days as regular or holiday
    day_type = fields.Selection([
        ('regular', 'Regular Day'),
        ('holiday', 'Public Holiday'),
        ('weekend', 'Weekend'),
        ('alter', 'Alter Duty')
    ], string='Day Type', default='regular', help='Mark whether this present day was a regular working day, public holiday, alter duty or weekend')
    


    """" Relational Fields """
    att_summary_line_id = fields.Many2one("hr.attendance.summary.line", string="Present Day List", ondelete='cascade')

    @api.depends('duration', 'working_hours', 'scheduled_ot_hours', 'schedule_time_start', 'schedule_time_end')
    def _compute_ot_hours(self):
        for record in self:
            if record.duration and record.working_hours and record.schedule_time_start and record.schedule_time_end:
                total_working_hours = record.duration
                scheduled_working_hours = record.working_hours
                
                # Calculate total OT beyond scheduled hours
                total_ot = total_working_hours - scheduled_working_hours
                if total_ot < 0:
                    total_ot = 0
                
                interval_minutes = int(self.env['ir.config_parameter'].sudo().get_param('hr_attendance_and_ot_summary.ot_hours_interval_minutes', 60))
                
                if interval_minutes < 0:
                    raise UserError(
                        'System parameter hr_attendance_and_ot_summary.ot_hours_interval_minutes is set to %s, '
                        'which is negative. Please set a value of 0 or greater.' % interval_minutes
                    )
                
                # Only calculate OT if scheduled OT is configured
                if record.scheduled_ot_hours and record.scheduled_ot_hours > 0:
                    # Scheduled OT (within configured OT period)
                    raw_ot_hours = min(total_ot, record.scheduled_ot_hours)
                    
                    if interval_minutes > 0:
                        ot_minutes = raw_ot_hours * 60
                        if ot_minutes >= interval_minutes:
                            complete_intervals = ot_minutes // interval_minutes
                            record.ot_hours = (complete_intervals * interval_minutes) / 60
                        else:
                            record.ot_hours = 0
                    else:
                        record.ot_hours = raw_ot_hours
                    
                    # Additional OT (beyond scheduled OT period)
                    if total_ot > record.scheduled_ot_hours:
                        additional_ot = total_ot - record.scheduled_ot_hours
                        
                        if interval_minutes > 0:
                            additional_ot_minutes = additional_ot * 60
                            if additional_ot_minutes >= interval_minutes:
                                complete_intervals = additional_ot_minutes // interval_minutes
                                record.additional_ot_hours = (complete_intervals * interval_minutes) / 60
                            else:
                                record.additional_ot_hours = 0
                        else:
                            record.additional_ot_hours = additional_ot
                    else:
                        record.additional_ot_hours = 0
                    
                    record.total_ot_hours = record.ot_hours + record.additional_ot_hours
                else:
                    # No scheduled OT configured - no OT calculation
                    record.ot_hours = 0
                    record.additional_ot_hours = 0
                    record.total_ot_hours = 0
                
            else:
                record.ot_hours = 0
                record.additional_ot_hours = 0
                record.total_ot_hours = 0

class TempPresentDay(object):
    def __init__(self, date=None, check_in=None, check_out=None, duration=None,schedule_time_start=None, schedule_time_end=None,working_hours=None,break_time=None,scheduled_ot_hours=None,additional_ot_hours=None,total_ot_hours=None,day_type='regular'):
        self.date = date
        self.check_in = check_in
        self.check_out = check_out
        self.duration = duration
        self.schedule_time_start = schedule_time_start
        self.schedule_time_end = schedule_time_end
        self.working_hours = working_hours
        self.break_time = break_time
        self.scheduled_ot_hours = scheduled_ot_hours
        self.additional_ot_hours = additional_ot_hours
        self.total_ot_hours = total_ot_hours
        self.day_type = day_type
