from odoo import models, fields, api, _

from datetime import datetime, timedelta
from odoo.exceptions import ValidationError


class HrAttendance(models.Model):
    _inherit = 'hr.attendance'

    checkin_device_id = fields.Many2one('attendance.device', string='Checkin Device', readonly=True, index=True,
                                        help='The device with which user took check in action')
    checkout_device_id = fields.Many2one('attendance.device', string='Checkout Device', readonly=True, index=True,
                                         help='The device with which user took check out action')
    activity_id = fields.Many2one('attendance.activity', string='Attendance Activity',
                                  help='This field is to group attendance into multiple Activity (e.g. Overtime, Normal Working, etc)')

    device_user_id = fields.Char(string='Biometric Device ID',
                                 related='employee_id.device_user_id')
    
    in_mode = fields.Selection(selection_add=[('device', "Device")])
    out_mode = fields.Selection(selection_add=[('device', "Device")])

    attendance_date = fields.Date(string='Date', index=True)

    manual_flag = fields.Integer(string='Manual?', default=0, help="Manual Attendance?")

    punch_count = fields.Integer(string='Punch Count', default=1)

    resource_calendar_id = fields.Many2one('resource.calendar', string='Working Shift (Today)',
                                           help="Employee's working schedule.")
    is_over_ride_day = fields.Boolean(default=False, string="Over-Ride Shift (Today)")

    resource_calendar_id_prev = fields.Many2one('resource.calendar', string='Working Shift (Previous Day)',
                                                help="Employee's working schedule.")
    is_over_ride_day_prev = fields.Boolean(default=False, string="Over-Ride Shift (Previous Day)")

    @api.constrains('check_in', 'check_out', 'employee_id')
    def _check_validity(self):
        if not self.env.context.get('synch_ignore_constraints', False):
            super(HrAttendance, self)._check_validity()

    def get_emp_shifting_schedule_data(self, employee, att_date, uatt_timestamp_tz):
        # ---------------------- over-ride-day (ORD) shift
        att_date_prev = att_date - timedelta(days=1)
        att_date_prev2 = att_date - timedelta(days=2)

        # Use hr.shifting.history to get shift data for the employee
        calendar_id = False
        calendar_id_prev = False
        
        # Get shift from hr.shifting.history for current date
        shifting_history = self.env['hr.shifting.history'].sudo().search([
            ('employee_id', '=', employee.id),
            ('effective_from', '<=', att_date),
            ('effective_end', '>=', att_date)
        ], limit=1)
        
        if shifting_history:
            calendar_id = shifting_history.shift_id
        else:
            # Raise error if no shifting history found for the employee on this date
            raise ValidationError(_(
                "No shifting history found for employee %s on date %s. "
                "Please ensure the employee has an assigned shift in hr.shifting.history for this date."
            ) % (employee.name, att_date))
        
        # Get shift from hr.shifting.history for previous date
        shifting_history_prev = self.env['hr.shifting.history'].sudo().search([
            ('employee_id', '=', employee.id),
            ('effective_from', '<=', att_date_prev),
            ('effective_end', '>=', att_date_prev)
        ], limit=1)
        
        if shifting_history_prev:
            calendar_id_prev = shifting_history_prev.shift_id
        else:
            # Raise error if no shifting history found for the employee on previous date
            raise ValidationError(_(
                "No shifting history found for employee %s on previous date %s. "
                "Please ensure the employee has an assigned shift in hr.shifting.history for this date."
            ) % (employee.name, att_date_prev))

        is_over_ride_day_prev = False
        is_over_ride_day = False
        checkin_start_today = 0.0
        if calendar_id_prev:
            is_over_ride_day_prev = calendar_id_prev.is_over_ride_day
        if calendar_id:
            checkin_start_today = calendar_id.check_in_start

        # --------
        if is_over_ride_day_prev:  # this line can be commented
            checkout_end = checkin_start_today
            checkout_end_time = datetime.strptime(str(att_date), '%Y-%m-%d') + timedelta(
                hours=int(checkout_end), minutes=(checkout_end * 60) % 60, seconds=0)
            if uatt_timestamp_tz < checkout_end_time:
                att_date = att_date_prev
                calendar_id = calendar_id_prev

                # Get shift from hr.shifting.history for previous-2 date
                shifting_history_prev2 = self.env['hr.shifting.history'].sudo().search([
                    ('employee_id', '=', employee.id),
                    ('effective_from', '<=', att_date_prev2),
                    ('effective_end', '>=', att_date_prev2)
                ], limit=1)
                
                if shifting_history_prev2:
                    calendar_id_prev = shifting_history_prev2.shift_id
                else:
                    # Raise error if no shifting history found for the employee on previous-2 date
                    raise ValidationError(_(
                        "No shifting history found for employee %s on previous-2 date %s. "
                        "Please ensure the employee has an assigned shift in hr.shifting.history for this date."
                    ) % (employee.name, att_date_prev2))
                is_over_ride_day_prev = calendar_id_prev.is_over_ride_day

        if calendar_id:
            is_over_ride_day = calendar_id.is_over_ride_day

        return (att_date, calendar_id, is_over_ride_day, calendar_id_prev, is_over_ride_day_prev)
