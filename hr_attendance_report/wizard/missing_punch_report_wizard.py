from odoo import fields, models, _
from odoo.exceptions import UserError


class MissingPunchReportWizard(models.TransientModel):
    _name = 'missing.punch.report.wizard'
    _description = 'Missing Punch Report Wizard'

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
        'missing_punch_wizard_allowed_company_rel',
        'wizard_id',
        'company_id',
        string='Allowed Companies',
        default=lambda self: self.env.user.company_ids,
        readonly=True,
    )
    report_company_ids = fields.Many2many(
        'res.company',
        'missing_punch_wizard_report_company_rel',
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

    def _build_data(self):
        employee_ids = self._resolve_employee_ids()
        rows = self.env['hr.employee'].sudo().get_missing_punch_report_data(
            self.start_date, self.end_date, employee_ids
        )
        if not rows:
            raise UserError(_("No missing check-in/check-out records found for the selected filters and date range."))
        return {
            'start_date': str(self.start_date),
            'end_date': str(self.end_date),
            'result': rows,
        }

    def process_report(self):
        data = self._build_data()
        return self.env.ref('hr_attendance_report.action_missing_punch_doc').report_action(None, data=data)

    def process_report_xlsx(self):
        data = self._build_data()
        return self.env.ref('hr_attendance_report.action_missing_punch_xlsx').report_action(self, data=data)
