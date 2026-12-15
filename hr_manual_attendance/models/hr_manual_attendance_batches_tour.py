from odoo import api, models, fields, _, SUPERUSER_ID
import datetime
from odoo.exceptions import UserError, ValidationError
from datetime import timedelta
from pytz import timezone


class HrManualAttendanceBatchesTour(models.Model):
    _name = 'hr.manual.attendance.batches.tour'
    _description = "Hr Manual Attendance Batches Tour"
    _inherit = ['mail.thread']
    _rec_name = 'name'

    def _default_employee(self):
        return self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)

    name = fields.Char(string='Name', required=True, copy=False,
                       default=lambda self: _('New'))
    date_from = fields.Date(
        string='Start Date',
        required=True,
        default=lambda self: fields.Date.today() - timedelta(days=1)
    )
    date_to = fields.Date(
        string='End Date',
        required=True,
        default=lambda self: fields.Date.today() - timedelta(days=1)
    )
    reason = fields.Text(string='Reason')
    department_id = fields.Many2one('hr.department', string='Department')
    employee_ids = fields.Many2many('hr.employee', string='Employees', required=True)

    manager_id = fields.Many2one('hr.employee', string='Requested By',
                                 default=_default_employee, readonly=True)
    approver_id = fields.Many2one('res.users', string='Approved By', readonly=True, copy=False,
                                  help='This field is automatically filled by the user who validates the attendance request')

    can_reset = fields.Boolean('Can reset', compute='_compute_can_reset')
    user_id = fields.Many2one('res.users', string='User', related_sudo=True, store=True,
                              default=lambda self: self.env.uid, readonly=True)

    # Store attendance records directly in this model
    line_ids = fields.One2many('hr.manual.attendance', 'tour_id', string='Attendance Lines')
    line_count = fields.Integer(string='Attendance Count', compute='_compute_line_count')

    state = fields.Selection([
        ('draft', 'Draft'),
        ('cancel', 'Cancelled'),
        ('confirm', 'Confirmed'),
        ('refuse', 'Refused'),
        ('validate', 'Approved')
    ], string='Status', tracking=True, readonly=True, copy=False, default='draft',
        help="The status is set to 'Draft', when a tour attendance request is created." +
             "\nThe status is 'Confirmed', when tour attendance request is confirmed by user." +
             "\nThe status is 'Refused', when tour attendance request is refused by manager." +
             "\nThe status is 'Approved', when tour attendance request is approved by manager.")

    def _compute_line_count(self):
        for record in self:
            record.line_count = len(record.line_ids)

    @api.onchange('department_id')
    def _onchange_department(self):
        if self.department_id:
            employees = self.env['hr.employee'].search([
                ('department_id', '=', self.department_id.id)
            ])
            self.employee_ids = [(6, 0, employees.ids)]
        else:
            self.employee_ids = [(5, 0, 0)]  # Clear the field

    def _compute_can_reset(self):
        """ User can reset a tour request if it is its own request or if they are a Manager."""
        user = self.env.user
        group_hr_manager = self.env.ref('hr_attendance.group_hr_attendance_officer')
        for tour in self:
            if group_hr_manager in user.groups_id or tour.manager_id and tour.manager_id.user_id == user:
                tour.can_reset = True
            else:
                tour.can_reset = False

    def _generate_attendance_lines(self):
        """Create attendance lines for each employee in the tour"""
        hr_manual_attendance = self.env['hr.manual.attendance']
        hr_attendance = self.env['hr.attendance']

        for employee in self.employee_ids:
            # Generate attendance lines for each day in the date range
            current_date = self.date_from
            while current_date <= self.date_to:
                # Get employee's work schedule for this date
                schedule = self._get_work_schedule(employee, current_date)
                if schedule:
                    for interval in schedule:
                        local_tz = timezone(interval[2] or employee.tz or self.env.user.tz or 'UTC')
                        utc_tz = timezone('UTC')

                        # Convert check_in from local to UTC
                        local_check_in = local_tz.localize(interval[0])
                        utc_check_in = local_check_in.astimezone(utc_tz)

                        # Convert check_out from local to UTC
                        local_check_out = local_tz.localize(interval[1])
                        utc_check_out = local_check_out.astimezone(utc_tz)

                        # Create manual attendance record
                        attendance_vals = {
                            'tour_id': self.id,
                            'employee_id': employee.id,
                            'sign_type': 'both',
                            'check_in': utc_check_in.strftime("%Y-%m-%d %H:%M:%S"),
                            'check_out': utc_check_out.strftime("%Y-%m-%d %H:%M:%S"),
                            'state': 'validate',
                        }
                        hr_manual_attendance.create(attendance_vals)
                        hr_attendance.create({'employee_id': employee.id,
                                              'check_in': utc_check_in.strftime("%Y-%m-%d %H:%M:%S"),
                                              'check_out': utc_check_out.strftime("%Y-%m-%d %H:%M:%S"),
                                              'manual_attendance_request': True})

                current_date = current_date + datetime.timedelta(days=1)

    def _get_work_schedule(self, employee, date):
        """Get employee's work schedule for a specific date"""
        schedule = []
        if not employee.shift_ids:
            if not employee.resource_calendar_id:
                raise ValueError(_('Employee %s does not have a shift assigned.') % employee.name)
            work_schedule = employee.resource_calendar_id.attendance_ids.search(
                [('calendar_id', '=', employee.resource_calendar_id.id), ('dayofweek', '=', date.weekday())])
            if not work_schedule:
                day_start = datetime.datetime.combine(
                    date,
                    datetime.time(hour=8, minute=0)
                )
                day_end = datetime.datetime.combine(
                    date,
                    datetime.time(hour=17, minute=0)
                )
                schedule.append((day_start, day_end, employee.resource_calendar_id.tz or employee.tz))
            else:
                day_start = datetime.datetime.combine(date, datetime.time(hour=int(work_schedule[0].hour_from), minute=int(
                    (int(work_schedule[0].hour_from) % work_schedule[0].hour_from) * 60 // 12)))
                day_end = datetime.datetime.combine(date, datetime.time(hour=int(work_schedule[0].hour_to), minute=int(
                    (int(work_schedule[0].hour_to) % work_schedule[0].hour_to) * 60 // 12)))
                schedule.append((day_start, day_end, employee.resource_calendar_id.tz))
        else:
            shift_id = employee.shift_ids.search([('effective_from', '<=', date), ('effective_end', '>=', date),
                                                  ('employee_id', '=', employee.id)]).shift_id
            work_schedule = shift_id.attendance_ids.search(
                [('calendar_id', '=', shift_id.id), ('dayofweek', '=', date.weekday())])
            if not work_schedule:
                day_start = datetime.datetime.combine(
                    date,
                    datetime.time(hour=8, minute=0)
                )
                day_end = datetime.datetime.combine(
                    date,
                    datetime.time(hour=17, minute=0)
                )
                schedule.append((day_start, day_end, employee.resource_calendar_id.tz or employee.tz))
            else:
                day_start = datetime.datetime.combine(date, datetime.time(hour=int(work_schedule[0].hour_from), minute=int(
                    (int(work_schedule[0].hour_from) % work_schedule[0].hour_from) * 60 // 12)))
                day_end = datetime.datetime.combine(date, datetime.time(hour=int(work_schedule[0].hour_to), minute=int(
                    (int(work_schedule[0].hour_to) % work_schedule[0].hour_to) * 60 // 12)))
                schedule.append((day_start, day_end, shift_id.tz))

        return schedule

    def action_confirm(self):
        if self.filtered(lambda tour: tour.state != 'draft'):
            raise UserError(_('Tour attendance request must be in Draft state in order to confirm it.'))


        return self.write({'state': 'confirm'})

    def action_approve(self):
        for tour in self:
            if tour.state != 'confirm':
                raise UserError(_('Tour attendance request must be confirmed in order to approve it.'))

            # Generate attendance lines for all employees in the tour
            self._generate_attendance_lines()

            tour.action_validate()

    def action_validate(self):
        # Validate all attendance lines
        for line in self.line_ids:
            line.state = 'validate'

        self.write({
            'state': 'validate',
            'approver_id': self.env.uid,
        })

    def action_refuse(self):
        for tour in self:
            if tour.state not in ['confirm', 'validate']:
                raise UserError(_('Tour attendance request must be confirmed or validated in order to refuse it.'))

            # Refuse all attendance lines
            for line in tour.line_ids:
                line.state = 'refuse'

            tour.write({'state': 'refuse'})

        return True

    def action_draft(self):
        for tour in self:
            # Delete any existing attendance lines when going back to draft
            tour.line_ids.unlink()
            tour.write({'state': 'draft'})

        return True

    def action_view_attendance_lines(self):
        """Smart button to view all attendance lines related to this tour"""
        self.ensure_one()
        return {
            'name': _('Attendance Lines'),
            'view_mode': 'list,form',
            'res_model': 'hr.manual.attendance',
            'domain': [('tour_id', '=', self.id)],
            'type': 'ir.actions.act_window',
            'context': {'default_tour_id': self.id}
        }

    @api.model
    def create(self, vals):
        # Generate a unique sequence number for the tour
        if vals.get('name', _('New')) == _('New'):
            vals['name'] = self.env['ir.sequence'].next_by_code('hr.manual.attendance.batches.tour') or _('New')

        res = super(HrManualAttendanceBatchesTour, self).create(vals)
        return res

    def unlink(self):
        for tour in self:
            if tour.state != 'draft':
                raise UserError(_('You cannot delete a tour that is not in draft state.'))
        return super(HrManualAttendanceBatchesTour, self).unlink()


class HrManualAttendance(models.Model):
    _inherit = 'hr.manual.attendance'

    tour_id = fields.Many2one('hr.manual.attendance.batches.tour',
                              string='Tour Reference', ondelete='cascade')
