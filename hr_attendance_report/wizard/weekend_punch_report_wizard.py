from odoo import fields, models, _
from odoo.exceptions import UserError


class WeekendPunchReportWizard(models.TransientModel):
    _name = 'weekend.punch.report.wizard'
    _description = 'Weekend Punch Report Wizard'

    start_date = fields.Date('Start Date', required=True)
    end_date = fields.Date('End Date', required=True)
    type = fields.Selection([
        ('op_type', 'Operating Unit wise'),
        ('department_type', 'Department wise'),
        ('employee_type', 'Employee wise'),
        ('company_type', 'Company wise'),
    ], string='Type', required=True, default='employee_type')
    operating_unit_id = fields.Many2one(
        'operating.unit',
        'Select Operating Unit',
        required=True,
        default=lambda self: self.env.user.default_operating_unit_id
    )
    department_id = fields.Many2one("hr.department", string="Department")
    employee_ids = fields.Many2many(
        'hr.employee',
        string='Employees',
        default=lambda self: self.env.user.employee_ids
    )
    allowed_company_ids = fields.Many2many(
        'res.company',
        'weekend_punch_wizard_allowed_company_rel',
        'wizard_id',
        'company_id',
        string='Allowed Companies',
        default=lambda self: self.env.user.company_ids,
        readonly=True,
    )
    report_company_ids = fields.Many2many(
        'res.company',
        'weekend_punch_wizard_report_company_rel',
        'wizard_id',
        'company_id',
        string='Companies',
    )

    def _resolve_employee_ids(self):
        if self.type == 'employee_type':
            return self.employee_ids.ids
        if self.type == 'department_type':
            return self.env['hr.employee'].search([('department_id', '=', self.department_id.id)]).ids
        if self.type == 'company_type':
            return self.env['hr.employee'].search([('company_id', 'in', self.report_company_ids.ids)]).ids
        return self.env['hr.employee'].search(
            [('default_operating_unit_id', '=', self.operating_unit_id.id)]
        ).ids

    def _type_label(self):
        label = dict(self._fields['type'].selection).get(self.type, '')
        if self.type == 'department_type' and self.department_id:
            return '%s (%s)' % (label, self.department_id.name)
        if self.type == 'op_type' and self.operating_unit_id:
            return '%s (%s)' % (label, self.operating_unit_id.name)
        if self.type == 'company_type' and self.report_company_ids:
            return '%s (%s)' % (label, ', '.join(self.report_company_ids.mapped('name')))
        return label

    def _build_data(self):
        employee_ids = self._resolve_employee_ids()
        rows = self.env['hr.attendance.summary.temp'].sudo().get_weekend_punch_report_data(
            self.start_date, self.end_date, employee_ids
        )
        if not rows:
            raise UserError(_(
                "No weekend or applicable public-holiday punches found for the selected filters and date range."
            ))
        download_dt = fields.Datetime.context_timestamp(self, fields.Datetime.now())
        return {
            'company_name': self.env.company.name,
            'start_date': str(self.start_date),
            'end_date': str(self.end_date),
            'report_type': self._type_label(),
            'date_download': download_dt.strftime('%Y-%m-%d %H:%M:%S'),
            'result': rows,
        }

    def process_report(self):
        data = self._build_data()
        return self.env.ref('hr_attendance_report.action_weekend_punch_doc').report_action(None, data=data)

    def process_report_xlsx(self):
        data = self._build_data()
        return self.env.ref('hr_attendance_report.action_weekend_punch_xlsx').report_action(self, data=data)
