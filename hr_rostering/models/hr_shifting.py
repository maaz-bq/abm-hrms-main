from odoo.tools import float_round

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class HrShifting(models.Model):
    _inherit = ['resource.calendar.attendance']

    # Fields of Model
    ot_hour_from = fields.Float(string='OT from')
    ot_hour_to = fields.Float(string='OT to')
    isIncludedOt = fields.Boolean(string='Is it included OT', default=False)
    grace_time = fields.Float(string='Grace Time', default='1.5')
    calendar_id = fields.Many2one("resource.calendar", string="Resource's Calendar", required=False)

    @api.onchange('hour_from', 'hour_to')
    def _onchange_hours(self):
        # avoid negative or after midnight
        self.hour_from = min(self.hour_from, 23.99)
        self.hour_from = max(self.hour_from, 0.0)
        self.hour_to = min(self.hour_to, 24)
        self.hour_to = max(self.hour_to, 0.0)

        # avoid wrong order
        # self.hour_to = max(self.hour_to, self.hour_from)


class HrResourceCal(models.Model):
    _name = "resource.calendar"
    # _description = "Hr Resource Cal"
    _inherit = ['resource.calendar', 'mail.thread']

    name = fields.Char(required=True, tracking=True)
    manager = fields.Many2one('res.users', string='Workgroup Manager', default=lambda self: self.env.uid, tracking=True)
    company_id = fields.Many2one('res.company', string='Company', tracking=True,
                                 default=lambda self: self.env['res.company']._company_default_get())
    attendance_ids = fields.One2many('resource.calendar.attendance', 'calendar_id', string='Working Time', copy=True)
    operating_unit_id = fields.Many2one('operating.unit', string='Operating Unit', tracking=True,
                                        default=lambda self: self.env['res.users'].
                                        operating_unit_default_get(self._uid)
                                        )

    daily_break_hours = fields.Float(string='Daily Break Hours', default=1.0, tracking=True)

    state = fields.Selection([
        ('draft', "Draft"),
        ('applied', "Applied"),
        ('approved', "Approved"),
    ], default='draft', tracking=True)

    def _get_hours_per_day(self, attendances):
        """Calculate the average hours worked per workday, supporting midnight crossings."""
        if not attendances:
            return 0.0

        hour_count = 0.0
        for attendance in attendances:
            if attendance.hour_to < attendance.hour_from:
                hour_count += (24 - attendance.hour_from) + attendance.hour_to
            else:
                hour_count += attendance.hour_to - attendance.hour_from

        if self.two_weeks_calendar:
            days_week1 = len(set(attendances.filtered(lambda cal: cal.week_type == '1').mapped('dayofweek')))
            days_week2 = len(set(attendances.filtered(lambda cal: cal.week_type == '0').mapped('dayofweek')))
            number_of_days = days_week1 + days_week2
        else:
            number_of_days = len(set(attendances.mapped('dayofweek')))

        if not number_of_days:
            return 0.0

        return float_round(hour_count / float(number_of_days), precision_digits=2)

    @api.depends('attendance_ids.hour_from', 'attendance_ids.hour_to', 'attendance_ids.work_entry_type_id.is_leave')
    def _compute_hours_per_week(self):
        for calendar in self:
            sum_hours = 0.0
            for attendance in calendar.attendance_ids:
                if not attendance.work_entry_type_id.is_leave:
                    if attendance.hour_to < attendance.hour_from:
                        # Spans midnight
                        sum_hours += (24 - attendance.hour_from) + attendance.hour_to
                    else:
                        sum_hours += attendance.hour_to - attendance.hour_from

            calendar.hours_per_week = sum_hours / 2 if calendar.two_weeks_calendar else sum_hours

    def _check_overlap(self, attendance_ids):
        """ attendance_ids correspond to attendance of a week,
            will check for each day of week that there are no superimpose. """
        result = []
        for attendance in attendance_ids.filtered(lambda att: not att.date_from and not att.date_to):
            # 0.000001 is added to each start hour to avoid to detect two contiguous intervals as superimposing.
            # Indeed Intervals function will join 2 intervals with the start and stop hour corresponding.
            result.append((int(attendance.dayofweek) * 24 + attendance.hour_from + 0.000001,
                           int(attendance.dayofweek) * 24 + attendance.hour_to, attendance))

        # if len(Intervals(result)) != len(result):
        #     raise ValidationError(_("Attendances can't overlap."))

    def action_draft(self):
        self.state = 'draft'

    def action_confirm(self):
        self.state = 'applied'

    def action_done(self):
        self.state = 'approved'

    def action_reset(self):
        if self.state == 'approved':
            admin_setting = self.env.user.has_group('base.group_system')
            # if SUPERUSER_ID == self.env.user.id:
            if admin_setting:
                self.write({'state': 'draft'})
            else:
                raise UserError(_('Only Admin can reset in this stage.'))
        else:
            self.write({'state': 'draft'})

    def unlink(self):
        for bill in self:
            if bill.state != 'draft':
                raise UserError(_('You can not delete this.'))
            bill.leave_ids.unlink()
        return super(HrResourceCal, self).unlink()


class HrEmployeeShifting(models.Model):
    _inherit = ['hr.employee']

    current_shift_id = fields.Many2one('resource.calendar', compute='_compute_current_shift',
                                       string='Current Working Schedule',
                                       check_company=True, ondelete="set null", tracking=True)

    shift_ids = fields.One2many('hr.shifting.history', 'employee_id', string='Employee Shift History')

    @api.depends('shift_ids')
    def _compute_current_shift(self):
        todays_date = fields.Datetime.now().date()
        query = """SELECT h.shift_id FROM hr_shifting_history h
                                  WHERE h.employee_id = %s
                               AND %s BETWEEN h.effective_from AND h.effective_end"""
        for emp in self:
            if str(emp.id).startswith("N"):
                emp.current_shift_id = False
            else:
                self._cr.execute(query, (emp.id, todays_date))
                res = self._cr.fetchall()
                if res:
                    emp.current_shift_id = res[0][0]
                else:
                    emp.current_shift_id = False
