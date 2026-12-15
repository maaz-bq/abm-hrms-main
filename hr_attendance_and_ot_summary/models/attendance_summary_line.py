from odoo import api, models, fields
from odoo.exceptions import ValidationError


class AttendanceSummaryLine(models.Model):
    _name = 'hr.attendance.summary.line'
    _description = "Attendance Summary Line"

    _inherit = ['mail.thread']
    _order = 'employee_sequence, employee_id, id'

    salary_days = fields.Integer(string='Salary Days', required=True, tracking=True)
    present_days = fields.Integer(string='Present Days', required=True, tracking=True)
    present_day_list = fields.One2many('hr.attendance.present.day', 'att_summary_line_id', string='Present Days',
                                       tracking=True)
    nis_days = fields.Integer(string='Not-in-Service Days', required=True, default=0, tracking=True)
    deduction_days = fields.Integer(string='Late Deduction Day(s)', tracking=True)
    absent_deduction_days = fields.Integer(string='Absent Deduction Day(s)', tracking=True)
    leave_days = fields.Integer(string='Paid Holidays', tracking=True, compute='_compute_leave_days', store=True)
    medical_leave_days = fields.Integer(string='Medical Holidays', tracking=True, compute='_compute_medical_leave_days', store=True)
    compensatory_leave_days = fields.Integer(string='Compensatory Leaves', tracking=True, compute='_compute_compensatory_leave_days', store=True)
    leave_day_list = fields.One2many('hr.attendance.leave.day', 'att_summary_line_id', string='Leave Details',
                                     tracking=True)
    unpaid_holidays = fields.Integer(string='Unpaid Holidays', tracking=True)
    holidays_days = fields.Integer(string='Holidays', tracking=True)
    late_hrs = fields.Float(string='Off Duty Hrs', tracking=True)
    schedule_ot_hrs = fields.Float(string='Schedule OT Hrs', tracking=True)
    cal_ot_hrs = fields.Float(string='Cal OT Hrs', tracking=True)
    extra_ot = fields.Float(string='Extra OT Hrs', tracking=True)
    cal_additional_ot = fields.Float(string='Cal Additional OT', compute='_compute_cal_additional_ot', store=True)
    cal_total_ot = fields.Float(string='Cal Total OT', compute='_compute_cal_total_ot', store=True)

    """ Relational Fields """
    att_summary_id = fields.Many2one("hr.attendance.summary", string="Summary", required=False, ondelete='cascade',
                                     tracking=True)
    employee_id = fields.Many2one("hr.employee", string='Employee', required=True, tracking=True)
    employee_sequence = fields.Integer(
        related='employee_id.employee_sequence',
        string='Employee Sequence',
        store=True,
        index=True,
    )
    department_id = fields.Many2one('hr.department', related='employee_id.department_id', string='Department',
                                    store=True, tracking=True)
    identification_id = fields.Char(related='employee_id.identification_id', string='Employee ID', store=True, tracking=True)
    
    # Unified daily attendance lines
    attendance_lines = fields.One2many('hr.attendance.line', 'att_summary_line_id', 
                                      string='Daily Attendance Lines', tracking=True)

    absent_days = fields.One2many('hr.attendance.absent.day', 'att_summary_line_id', string='Absent Days.',
                                  tracking=True)
    absent_days_count = fields.Integer(string="Absent Days Count.", compute="_set_absent_days_count",
                                       compute_sudo=False, tracking=True)
    absent_count = fields.Integer(string="Absent Days", compute="_set_absent_days_count", store=True,
                                  compute_sudo=False, tracking=True)

    late_days = fields.One2many('hr.attendance.late.day', 'att_summary_line_id', string='Late Days.', tracking=True)
    late_days_count = fields.Integer(string="Late Days", compute="_set_late_days_count", tracking=True)
    late_hours_count = fields.Float(string="Late Hours", compute="_set_late_days_count", tracking=True)
    early_out_days_count = fields.Integer(string="Early Out Days", compute="_set_early_out_days_count", tracking=True, store=True)
    early_out_hours_count = fields.Float(string="Early Out Hours", compute="_set_early_out_days_count", tracking=True, store=True)
    working_hours = fields.Float(string='Working Hours', compute='_compute_working_hours', tracking=True)
    working_schedule_hours = fields.Float(string='Working Schedule Hours',
                                          compute='_compute_working_schedule_hours', tracking=True)

    weekend_days = fields.One2many('hr.attendance.weekend.day', 'att_summary_line_id', string='Weekend Days',
                                   tracking=True)
    long_tour_days = fields.One2many('hr.attendance.long.tour.day', 'att_summary_line_id', string='Long Tour Days',tracking=True)
    ot_request_days = fields.One2many('hr.attendance.ot.request.day', 'att_summary_line_id', string='OT Request Days',tracking=True)
    long_tour_days_count = fields.Integer(string="Day Tour", compute="_set_long_tour_days_count", tracking=True)
    weekend_days_count = fields.Integer(string="Weekend", compute="_set_weekend_days_count", tracking=True)
    holiday_present_days_count = fields.Integer(string="Holiday Present Days", compute="_set_holiday_present_days_count", store=True, tracking=True)

    is_entered_rostering = fields.Integer(default=1, required=True, tracking=True)
    over_work_percentage = fields.Float(default=0, tracking=True, copy=False, compute="_compute_over_work_percentage", store=True)
    is_late_penalty_applicable = fields.Boolean(tracking=True, copy=False, compute="_compute_is_late_penalty_applicable", store=True)

    state = fields.Selection([
        ('draft', "Draft"),
        ('confirmed', "Confirmed"),
        ('approved', "Approved"),
    ], default='draft', tracking=True)

    @api.depends('attendance_lines')
    def _compute_over_work_percentage(self):
        for line in self:
            total_scheduled_work_hours = sum(line.attendance_lines.mapped('scheduled_work_hours'))
            total_actual_work_hours = sum(line.attendance_lines.mapped('work_hours'))

            if total_scheduled_work_hours and total_actual_work_hours:
                line.over_work_percentage = ((total_actual_work_hours - total_scheduled_work_hours)*100)/total_scheduled_work_hours
            else:
                line.over_work_percentage = 0

    @api.depends('deduction_days')
    def _compute_is_late_penalty_applicable(self):
        for line in self:
            if line.deduction_days > 0:
                line.is_late_penalty_applicable = True
            else:
                line.is_late_penalty_applicable = False

    @api.depends('absent_days')
    def _set_absent_days_count(self):
        for line in self:
            if line.absent_days:
                line.absent_days_count = len(line.absent_days)
                line.absent_count = len(line.absent_days)
            else:
                line.absent_days_count = 0
                line.absent_count = 0


    @api.depends('long_tour_days')
    def _set_long_tour_days_count(self):
        for line in self:
            if line.long_tour_days:
                line.long_tour_days_count = len(line.long_tour_days)
            else:
                line.long_tour_days_count = 0


    @api.depends('present_days')
    def _compute_working_hours(self):
        for line in self:
            working_hours = 0.0
            if line.present_day_list:
                for time in line.present_day_list:
                    if time.duration:
                        working_hours += time.duration * 60.0 - time.break_time * 60.0
            line.working_hours = working_hours / 60.0


    @api.depends('present_days')
    def _compute_working_schedule_hours(self):
        for line in self:
            working_schedule_hours = 0.0
            if line.present_day_list:
                for time in line.present_day_list:
                    if time.working_hours:
                        working_schedule_hours += time.working_hours * 60.0 - time.break_time * 60.0
            line.working_schedule_hours = working_schedule_hours / 60.0
                # Assuming 8 hours per working day
    # @api.depends('present_days')
    # def _compute_working_schedule_hours(self):
    #     working_schedule_hours = 0.0
    #     for line in self:
    #         if line.present_days:
    #             # Assuming 8 hours per working day
    #             working_schedule_hours = line.present_days * 8.0
    #         if line.absent_days:
    #             working_schedule_hours += line.absent_days * 8.0
    #         line.working_schedule_hours = working_schedule_hours

    @api.depends('late_days')
    def _set_late_days_count(self):
        for line in self:
            if line.late_days:
                late_hours_count = 0
                line.late_days_count = len(line.late_days)
                for late_day in line.late_days:
                    if late_day.late_checkin:
                        late_hours_count += late_day.late_checkin
                line.late_hours_count = late_hours_count
            else:
                line.late_days_count = 0
                line.late_hours_count = 0.0

    @api.depends('attendance_lines')
    def _set_early_out_days_count(self):
        """
        Compute early out days count and total early out hours from attendance lines
        """
        for line in self:
            if line.attendance_lines:
                early_out_hours_count = 0
                early_out_days_count = 0
                
                for attendance_line in line.attendance_lines:
                    if attendance_line.early_minutes and attendance_line.early_minutes > 0:
                        early_out_days_count += 1
                        early_out_hours_count += attendance_line.early_minutes
                
                line.early_out_days_count = early_out_days_count
                line.early_out_hours_count = early_out_hours_count
            else:
                line.early_out_days_count = 0
                line.early_out_hours_count = 0.0

    @api.depends('weekend_days')
    def _set_weekend_days_count(self):
        for line in self:
            if line.weekend_days:
                line.weekend_days_count = len(line.weekend_days)
            else:
                line.weekend_days_count = 0

    @api.depends('present_day_list')
    def _set_holiday_present_days_count(self):
        for line in self:
            if line.present_day_list:
                holiday_count = 0
                for present_day in line.present_day_list:
                    if present_day.day_type == 'holiday':
                        holiday_count += 1
                line.holiday_present_days_count = holiday_count
            else:
                line.holiday_present_days_count = 0



    @api.depends('present_day_list')
    def _compute_cal_additional_ot(self):
        for line in self:
            cal_additional_ot = 0.0
            if line.present_day_list:
                for time in line.present_day_list:
                    if time.additional_ot_hours:
                        cal_additional_ot += time.additional_ot_hours
            line.cal_additional_ot = cal_additional_ot

    @api.depends('present_day_list')
    def _compute_cal_total_ot(self):
        for line in self:
            cal_total_ot = 0.0
            if line.present_day_list:
                for time in line.present_day_list:
                    if time.total_ot_hours:
                        cal_total_ot += time.total_ot_hours
            line.cal_total_ot = cal_total_ot

    @api.depends('leave_day_list.number_of_days')
    def _compute_leave_days(self):
        for line in self:
            total = 0.0
            if line.leave_day_list:
                total = sum(line.leave_day_list.filtered(lambda l: not l.leave_type_id.is_medical_leave and not l.leave_type_id.is_compensatory_leave).mapped('number_of_days'))
            line.leave_days = int(round(total))

    @api.depends('leave_day_list.number_of_days')
    def _compute_medical_leave_days(self):
        for line in self:
            total = 0.0
            if line.leave_day_list:
                total = sum(line.leave_day_list.filtered(lambda l: l.leave_type_id.is_medical_leave).mapped('number_of_days'))
            line.medical_leave_days = int(round(total))

    @api.depends('leave_day_list.number_of_days')
    def _compute_compensatory_leave_days(self):
        for line in self:
            total = 0.0
            if line.leave_day_list:
                total = sum(line.leave_day_list.filtered(lambda l: l.leave_type_id.is_compensatory_leave).mapped('number_of_days'))
            line.compensatory_leave_days = int(round(total))

    @api.constrains('employee_id', 'att_summary_id', 'state')
    def _check_unique_employee_period(self):
        """Ensure unique combination of employee_id and att_summary_id.period"""
        for line in self:
            if line.employee_id and line.att_summary_id and line.att_summary_id.period:
                # Check if there's another line with the same employee and period
                existing_line = self.search([
                    ('employee_id', '=', line.employee_id.id),
                    ('att_summary_id.period', '=', line.att_summary_id.period.id),
                    ('id', '!=', line.id)
                ])
                if existing_line:
                    raise ValidationError(
                        f"Employee {line.employee_id.name} already has an attendance summary "
                        f"for period {line.att_summary_id.period.name}. "
                        f"for Summary {line.att_summary_id.name}. "
                        f"Each employee can only have one summary line per period."
                    )

    def action_regenerate(self):

        empIds = [self.employee_id.id]
        summaryId = self.att_summary_id.id
        # Derive operating unit from the employee instead of the summary,
        # since employees can belong to different operating units.
        operating_unit_id = self.employee_id.default_operating_unit_id.id

        attendanceProcess = self.env['hr.attendance.summary.temp']
        attendanceProcess.process(empIds, summaryId, operating_unit_id)
        
        # Note: _populate_attendance_lines() is already called in saveAttSummary()
        # No need to call it again here as it would delete the leave attendance lines
        
        return {
            'view_type': 'form',
            'view_mode': 'form',
            'src_model': 'hr.attendance.summary',
            'res_model': 'hr.attendance.summary',
            'view_id': False,
            'type': 'ir.actions.act_window',
            'res_id': summaryId,
            'target': 'current'
        }

    @api.depends('absent_days')
    @api.onchange('absent_days_count')
    def onchange_absent_days_count(self):
        if self.absent_days_count:
            self.absent_count = self.absent_days_count

    def _populate_attendance_lines(self):
        """Populate attendance line records from existing detailed day records"""
        # Clear existing attendance lines
        self.attendance_lines.unlink()

        # Get period and work calendar info
        period_id = self.att_summary_id.period.id if self.att_summary_id.period else False
        work_calendar_id = False
        if self.employee_id.contract_id and self.employee_id.contract_id.resource_calendar_id:
            work_calendar_id = self.employee_id.contract_id.resource_calendar_id.id

        attendance_vals = []
        for present_day in self.present_day_list:
            attendance_vals.append(
                self._attendance_line_vals_from_present(present_day, period_id, work_calendar_id)
            )
        for absent_day in self.absent_days:
            attendance_vals.append(
                self._attendance_line_vals_from_absent(absent_day, period_id, work_calendar_id)
            )
        for weekend_day in self.weekend_days:
            attendance_vals.append(
                self._attendance_line_vals_from_weekend(weekend_day, period_id, work_calendar_id)
            )
        for long_tour_day in self.long_tour_days:
            attendance_vals.append(
                self._attendance_line_vals_from_long_tour(long_tour_day, period_id, work_calendar_id)
            )
        if attendance_vals:
            self.env['hr.attendance.line'].create(attendance_vals)

        # Note: Leave attendance lines are created directly in the processor

    def _attendance_line_vals_from_present(self, present_day, period_id, work_calendar_id):
        """Build attendance line vals from present day record"""
        # Use the day_type that was already determined during processing
        # day_type is based on: holiday calendar and rostering (not actual day of week)
        # Note: If we reach this method, it means there's attendance data (check_in/check_out)

        if present_day.day_type == 'holiday':
            status = 'holiday'  # This means "Holiday Work" since there's attendance data
        elif present_day.day_type == 'weekend':
            status = 'weekend'  # This means "Weekend Work" since there's attendance data
        elif present_day.day_type == 'alter':
            status = 'alter'  # This means "Alter Duty" since there's attendance data
        else:
            status = 'present'

        return {
            'duty_date': present_day.date,
            'duty_start': present_day.schedule_time_start,
            'duty_end': present_day.schedule_time_end,
            'check_in': present_day.check_in,
            'check_out': present_day.check_out,
            'work_hours': present_day.duration,
            'break_time': present_day.break_time,
            'ot_hours': present_day.ot_hours,
            'overtime_hours_scheduled': present_day.scheduled_ot_hours,
            'additional_ot_hours': present_day.additional_ot_hours,
            'total_ot_hours': present_day.total_ot_hours,
            'status': status,
            'employee_id': self.employee_id.id,
            'period_id': period_id,
            'work_calendar_id': work_calendar_id,
            'att_summary_line_id': self.id,
        }

    def _create_attendance_line_from_present(self, present_day, period_id, work_calendar_id):
        """Create attendance line from present day record"""
        self.env['hr.attendance.line'].create(
            self._attendance_line_vals_from_present(present_day, period_id, work_calendar_id)
        )

    def _attendance_line_vals_from_absent(self, absent_day, period_id, work_calendar_id):
        """Build attendance line vals from absent day record"""
        return {
            'duty_date': absent_day.date,
            'duty_start': absent_day.schedule_time_start,
            'duty_end': absent_day.schedule_time_end,
            'work_hours': 0.0,
            'status': 'absent',
            'employee_id': self.employee_id.id,
            'period_id': period_id,
            'work_calendar_id': work_calendar_id,
            'att_summary_line_id': self.id,
        }

    def _create_attendance_line_from_absent(self, absent_day, period_id, work_calendar_id):
        """Create attendance line from absent day record"""
        self.env['hr.attendance.line'].create(
            self._attendance_line_vals_from_absent(absent_day, period_id, work_calendar_id)
        )

    def _create_attendance_line_from_late(self, late_day, period_id, work_calendar_id):
        """Create attendance line from late day record"""
        self.env['hr.attendance.line'].create({
            'duty_date': late_day.date,
            'duty_start': late_day.schedule_time_start,
            'duty_end': late_day.schedule_time_end,
            'check_in': late_day.check_in,
            'check_out': late_day.check_out,  # Use actual check-out time
            'work_hours': late_day.working_hours,
            'late_minutes': late_day.late_checkin,
            'status': 'late',
            'employee_id': self.employee_id.id,
            'period_id': period_id,
            'work_calendar_id': work_calendar_id,
            'att_summary_line_id': self.id,
        })

    def _attendance_line_vals_from_weekend(self, weekend_day, period_id, work_calendar_id):
        """Build attendance line vals from weekend day record (without work)"""
        return {
            'duty_date': weekend_day.date,
            'status': 'weekend_off',  # This means just "Weekend" (not "Weekend Work")
            'employee_id': self.employee_id.id,
            'period_id': period_id,
            'work_calendar_id': work_calendar_id,
            'att_summary_line_id': self.id,
        }

    def _create_attendance_line_from_weekend(self, weekend_day, period_id, work_calendar_id):
        """Create attendance line from weekend day record (without work)"""
        self.env['hr.attendance.line'].create(
            self._attendance_line_vals_from_weekend(weekend_day, period_id, work_calendar_id)
        )

    def _attendance_line_vals_from_long_tour(self, long_tour_day, period_id, work_calendar_id):
        """Build attendance line vals from long tour day record"""
        return {
            'duty_date': long_tour_day.date,
            'status': 'long_tour',
            'employee_id': self.employee_id.id,
            'period_id': period_id,
            'work_calendar_id': work_calendar_id,
            'att_summary_line_id': self.id,
        }

    def _create_attendance_line_from_long_tour(self, long_tour_day, period_id, work_calendar_id):
        """Create attendance line from long tour day record"""
        self.env['hr.attendance.line'].create(
            self._attendance_line_vals_from_long_tour(long_tour_day, period_id, work_calendar_id)
        )


class TempAttendanceSummaryLine(object):

    def __init__(self, salary_days=0, present_days=0, nis_days=0, deduction_days=0, leave_days=0, unpaid_holidays=0,
                 late_hrs=0,
                 schedule_ot_hrs=0, cal_ot_hrs=0, employee_id=0, absent_days=None, late_days=None, weekend_days=None,
                 holidays_days=0, is_entered_rostering=1, present_day_list=None,long_tour_day_list=None):

        self.salary_days = salary_days
        self.present_days = present_days
        self.nis_days = nis_days
        self.deduction_days = deduction_days
        self.leave_days = leave_days
        self.holidays_days = holidays_days
        self.unpaid_holidays = unpaid_holidays
        self.late_hrs = late_hrs
        self.schedule_ot_hrs = schedule_ot_hrs
        self.cal_ot_hrs = cal_ot_hrs
        self.employee_id = employee_id
        self.is_entered_rostering = is_entered_rostering
        if present_day_list:
            self.present_day_list = present_day_list
        else:
            self.present_day_list = []
        if absent_days is None:
            self.absent_days = []
        else:
            self.absent_days = absent_days

        if late_days is None:
            self.late_days = []
        else:
            self.late_days = late_days

        if weekend_days is None:
            self.weekend_days = []
        else:
            self.weekend_days = weekend_days
        if long_tour_day_list is None:
            self.long_tour_day_list = []
        else:
            self.long_tour_day_list = long_tour_day_list
        
        # Add lists for leave dates (only in temp object, not in database)
        self.paid_leave_list = []
        self.unpaid_leave_list = []
        self.holiday_without_work_list = []