from odoo import api, models, fields, _, SUPERUSER_ID
import datetime
from odoo.exceptions import AccessError, UserError, ValidationError
from datetime import timedelta
from pytz import timezone



class HREmployeeTour(models.Model):
    _name = "hr.employee.tour"
    _inherit = ['hr.manual.attendance.batches','hr.manual.attendance']
    _description = "HR Employee Tour"
    
    date_from = fields.Date(
        string='Tour Start Date',
        required=True,
        default=lambda self: fields.Date.today() - timedelta(days=1)
    )
    
    date_to = fields.Date(
        string='Tour End Date',
        required=True,
        default=lambda self: fields.Date.today() - timedelta(days=1)
    )
    
    short_tour_time_from = fields.Datetime(string='Short Tour Start', default=fields.Datetime.now())
    short_tour_time_to = fields.Datetime(string='Short Tour End', default=fields.Datetime.now())
    
    tour_duration = fields.Integer(
        string='Tour Duration (Days)',
        compute='_compute_number_of_days',
        store=True
    )
    
    mobile_phone = fields.Char(related='employee_id.mobile_phone')
    reason = fields.Text(string='Reason for Tour')
    type_of_tour = fields.Selection(
        selection=[
            ('foreign', 'Foreign'),
            ('domestic', 'Domestic'),
        ],
        string='Type of Tour',
        default='domestic'
    )
    
    span_of_tour = fields.Selection(
        selection=[
            ('short', 'Short'),
            ('long', 'Long'),
        ],
        string='Span of Tour',
        default='short'
    )
    address_during_tour = fields.Text('Address During Tour')
    supporting_employee = fields.Many2one(string="Supporting Employee", comodel_name='hr.employee')
    hrm_comment = fields.Html(sanitize_style=True)
    # hrm_comment = fields.Text(string="HRM Comment")
    can_edit_hrm_comment = fields.Boolean(compute='_compute_can_edit_hrm_comment')

    # Declared here rather than relying on the prototype inheritance from
    # hr.manual.attendance.batches, so the search panel still works when the
    # staged approval module is not installed.
    company_id = fields.Many2one('res.company', related='employee_id.company_id', string='Company',
                                 readonly=True, store=True, index=True)
    
    country_id = fields.Many2one(string="Country", comodel_name='res.country', help="Country for which this tag is available, when applied on taxes.")
    
    # journal_id = fields.Many2one(
    #     'account.journal',
    #     string='Financial Journal',
    #     check_company=True,
    #     readonly=True,
    #     related='move_line_id.journal_id',
    #     store=True,
    # )
    job_id = fields.Many2one(
        string='Designation',
        readonly=True,
        related='employee_id.job_id',
    )
    work_location_id = fields.Many2one(
        string='Job Location',
        readonly=True,
        related='employee_id.work_location_id',
    )
    state = fields.Selection([
        ('draft', 'Draft'),
        ('cancel', 'Cancelled'),
        ('confirm', 'Confirmed'),
        ('refuse', 'Refused'),
        ('validate', 'Approved')
    ], string='Status', tracking=True, readonly=True, copy=False, default='draft',
        help="The status of the tour request.")

    def _generate_attendance_lines(self):
        """Create attendance lines for each employee in the tour"""
        hr_manual_attendance = self.env['hr.manual.attendance']
        hr_attendance = self.env['hr.attendance']
        
        for employee in self.employee_id:
            # Generate attendance lines for each day in the date range
            current_date = self.date_from
            while current_date <= self.date_to:
                # Get employee's work schedule for this date
                schedule = self.env['hr.manual.attendance.batches.tour']._get_work_schedule(employee, current_date)   #self.env['hr.manual.attendance.batches.tour']._get_work_schedule(employee, current_date)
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
                            
                            'employee_id': employee.id,
                            'sign_type': 'both',
                            'check_in': utc_check_in.strftime("%Y-%m-%d %H:%M:%S"),
                            'check_out': utc_check_out.strftime("%Y-%m-%d %H:%M:%S"),
                            'state': 'validate',
                        }
                        # hr_manual_attendance.create(attendance_vals)
                        # the following function will execute based on condition set on system parameters
                        
                        hr_attendance.create({'employee_id': employee.id,
                                            'check_in': utc_check_in.strftime("%Y-%m-%d %H:%M:%S"),
                                            'check_out': utc_check_out.strftime("%Y-%m-%d %H:%M:%S"),
                                            'manual_attendance_request': True})

                current_date = current_date + datetime.timedelta(days=1)

  

    
    @api.depends_context('uid')
    def _compute_can_edit_hrm_comment(self):
        can_edit = self.env.user.has_group('hr.group_hr_user')
        for tour in self:
            tour.can_edit_hrm_comment = can_edit

    def _check_tour_approver(self):
        """Approving/refusing a tour is reserved for Attendance Officers and Managers.

        The record rules let employees write their own tour, so the button
        being hidden in the form is not enough to stop a self-approval.
        """
        if self.env.su:
            return
        if not (self.env.user.has_group('hr_attendance.group_hr_attendance_officer')
                or self.env.user.has_group('hr_attendance.group_hr_attendance_manager')):
            raise AccessError(_(
                'Only Attendance Officers or Attendance Managers can approve or refuse a tour request.'
            ))

    def write(self, vals):
        if 'hrm_comment' in vals and not self.env.su \
                and not self.env.user.has_group('hr.group_hr_user'):
            raise AccessError(_('Only HR Officers can edit the HRM Comment.'))
        return super().write(vals)

    def action_confirm(self):
        if self.filtered(lambda tour: tour.state != 'draft'):
            raise UserError(_('Tour attendance request must be in Draft state in order to confirm it.'))

        return self.write({'state': 'confirm'})
    
    def action_approve(self):
        self._check_tour_approver()
        for tour in self:
            if tour.state != 'confirm':
                raise UserError(_('Tour attendance request must be confirmed in order to approve it.'))

            tour.action_validate()

    def action_refuse(self):
        self._check_tour_approver()
        return super().action_refuse()
        
    def action_validate(self):
        self.write({
            'state': 'validate',
        })
        
        ### This function will be called by conditional logic
        # sudo: system parameters are configuration, and approvers are not
        # granted ir.config_parameter access unless they also hold an HR role.
        system_parameter = self.env['ir.config_parameter'].sudo()
        if system_parameter.get_param('count_tour_days') == 'True':
            if self.span_of_tour == 'long':
                self._generate_attendance_lines()
            # elif self.span_of_tour == 'short':
                
            
        
    @api.depends('date_from', 'date_to', 'employee_id')
    def _compute_number_of_days(self):
        for record in self:
            if record.date_from and record.date_to:
                delta = (record.date_to - record.date_from).days + 1
                record.tour_duration = delta if delta > 0 else 0
            else:
                record.tour_duration = 0
                