from odoo import api, models, fields, _
from odoo.exceptions import UserError
from datetime import datetime, timedelta

class HrAttendanceLine(models.Model):
    _name = 'hr.attendance.line'
    _description = 'Daily Attendance Line'
    _order = 'duty_date desc, employee_id'
    
    # Basic Information
    duty_date = fields.Date(string='Duty Date', required=True)
    day_of_week = fields.Selection([
        ('monday', 'Monday'),
        ('tuesday', 'Tuesday'),
        ('wednesday', 'Wednesday'),
        ('thursday', 'Thursday'),
        ('friday', 'Friday'),
        ('saturday', 'Saturday'),
        ('sunday', 'Sunday')
    ], string='Day of Week')
    
    # Employee and Period
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True)
    identification_id = fields.Char(related='employee_id.identification_id', string='Employee ID', store=True)
    period_id = fields.Many2one('date.range', string='Period')
    
    # Work Schedule
    work_calendar_id = fields.Many2one('resource.calendar', string='Work Calendar')
    scheduled_work_hours = fields.Float(string='Scheduled Work Hours', default=0.0)
    
    # Schedule Times
    duty_start = fields.Datetime(string='Duty Start')
    duty_end = fields.Datetime(string='Duty End')
    
    # Actual Attendance
    check_in = fields.Datetime(string='Check In')
    check_out = fields.Datetime(string='Check Out')
    
    # Hours Calculation
    work_hours = fields.Float(string='Work Hours', default=0.0)
    break_time = fields.Float(string='Break Time', default=0.0)
    
    # Overtime Information
    ot_hours = fields.Float(string='OT Hours', default=0.0)
    overtime_hours_scheduled = fields.Float(string='Scheduled OT Hours', default=0.0)
    ot_request_hours = fields.Float(string='OT Request Hours', default=0.0)
    additional_ot_hours = fields.Float(string='Additional OT Hours', default=0.0)
    total_ot_hours = fields.Float(string='Total OT Hours', default=0.0)
    
    # Status and Details
    status = fields.Selection([
        ('present', 'Present'),
        ('absent', 'Absent'),
        ('alter', 'Alter Duty'),
        ('weekend', 'Weekend Work'),
        ('weekend_off', 'Weekend'),
        ('long_tour', 'Long Tour'),
        ('holiday', 'Holiday Work'),
        ('holiday_off', 'Holiday'),
        ('leave', 'On Leave'),
        ('unpaid_leave', 'Unpaid Leave'),
    ], string='Status', required=True, default='present')
    
    late_minutes = fields.Float(string='Late Minutes', default=0.0)
    early_minutes = fields.Float(string='Early Minutes', default=0.0)

    remarks = fields.Text(string='Remarks')
    
    # Relational Fields
    att_summary_line_id = fields.Many2one('hr.attendance.summary.line', string='Summary Line', ondelete='cascade')
    short_tour_ids = fields.One2many('hr.employee.tour', 'attendance_line_id', string='Short Tours', help='Related employee short tours for this attendance period')
    short_leave_ids = fields.One2many('hr.leave', 'attendance_line_id', string='Short Leaves', help='Related employee short leaves for this attendance period')
    
    @api.model_create_multi
    def create(self, vals_list):
        """Override create to calculate values directly"""
        for vals in vals_list:
            # Calculate day of week
            if vals.get('duty_date'):
                if isinstance(vals['duty_date'], str):
                    duty_date = datetime.strptime(vals['duty_date'], '%Y-%m-%d').date()
                else:
                    duty_date = vals['duty_date']
                day_name = duty_date.strftime('%A').lower()
                vals['day_of_week'] = day_name
            

            
            # Calculate work hours if check_in and check_out are provided
            if vals.get('check_in') and vals.get('check_out'):
                check_in = vals['check_in'] if isinstance(vals['check_in'], datetime) else datetime.strptime(vals['check_in'], '%Y-%m-%d %H:%M:%S')
                check_out = vals['check_out'] if isinstance(vals['check_out'], datetime) else datetime.strptime(vals['check_out'], '%Y-%m-%d %H:%M:%S')
                duration = (check_out - check_in).total_seconds() / 3600
                break_time = vals.get('break_time', 0.0)
                vals['work_hours'] = duration - break_time
            
            # Calculate late minutes if check_in and duty_start are provided
            if vals.get('check_in') and vals.get('duty_start'):
                check_in = vals['check_in'] if isinstance(vals['check_in'], datetime) else datetime.strptime(vals['check_in'], '%Y-%m-%d %H:%M:%S')
                duty_start = vals['duty_start'] if isinstance(vals['duty_start'], datetime) else datetime.strptime(vals['duty_start'], '%Y-%m-%d %H:%M:%S')
                if check_in > duty_start:
                    late_delta = check_in - duty_start
                    vals['late_minutes'] = late_delta.total_seconds() / 60
            
            # Calculate OT hours using same logic as present day
            work_hours = vals.get('work_hours', 0.0)
            scheduled_work_hours = vals.get('scheduled_work_hours', 0.0)
            overtime_hours_scheduled = vals.get('overtime_hours_scheduled', 0.0)
            
            if work_hours and scheduled_work_hours and overtime_hours_scheduled:
                # Calculate total OT beyond scheduled hours
                total_ot = work_hours - scheduled_work_hours
                if total_ot < 0:
                    total_ot = 0
                
                # Get OT interval from system parameter
                interval_minutes = int(self.env['ir.config_parameter'].sudo().get_param('hr_attendance_and_ot_summary.ot_hours_interval_minutes', 60))
                
                if interval_minutes < 0:
                    raise UserError('System parameter hr_attendance_and_ot_summary.ot_hours_interval_minutes is set to %s, which is negative. Please set a value of 0 or greater.' % interval_minutes)
                
                # Only calculate OT if scheduled OT is configured
                if overtime_hours_scheduled and overtime_hours_scheduled > 0:
                    # Scheduled OT (within configured OT period)
                    raw_ot_hours = min(total_ot, overtime_hours_scheduled)
                    
                    if interval_minutes > 0:
                        ot_minutes = raw_ot_hours * 60
                        if ot_minutes >= interval_minutes:
                            complete_intervals = ot_minutes // interval_minutes
                            vals['ot_hours'] = (complete_intervals * interval_minutes) / 60
                        else:
                            vals['ot_hours'] = 0
                    else:
                        vals['ot_hours'] = raw_ot_hours
                    
                    # Additional OT (beyond scheduled OT period)
                    if total_ot > overtime_hours_scheduled:
                        additional_ot = total_ot - overtime_hours_scheduled
                        
                        if interval_minutes > 0:
                            additional_ot_minutes = additional_ot * 60
                            if additional_ot_minutes >= interval_minutes:
                                complete_intervals = additional_ot_minutes // interval_minutes
                                vals['additional_ot_hours'] = (complete_intervals * interval_minutes) / 60
                            else:
                                vals['additional_ot_hours'] = 0
                        else:
                            vals['additional_ot_hours'] = additional_ot
                    else:
                        vals['additional_ot_hours'] = 0
                    
                    vals['total_ot_hours'] = vals.get('ot_hours', 0.0) + vals.get('additional_ot_hours', 0.0)
                else:
                    # No scheduled OT configured - no OT calculation
                    vals['ot_hours'] = 0
                    vals['additional_ot_hours'] = 0
                    vals['total_ot_hours'] = 0
            else:
                vals['ot_hours'] = 0
                vals['additional_ot_hours'] = 0
                vals['total_ot_hours'] = 0
        
        return super().create(vals_list)
    
    def unlink(self):
        """Only allow unlinking if parent hr.attendance.summary is in draft stage"""
        for line in self:
            if line.att_summary_line_id and line.att_summary_line_id.att_summary_id:
                parent_summary = line.att_summary_line_id.att_summary_id
                if parent_summary.state != 'draft':
                    raise UserError(_('You cannot delete attendance lines when the attendance summary is not in draft stage. Current state: %s') % parent_summary.state)
        return super().unlink()