from odoo import fields, models, _
from odoo.exceptions import UserError


class DailyAbsentReportWizard(models.TransientModel):
    _name = 'daily.absent.report.wizard'
    _description = 'Daily Absent Report Wizard'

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
        'daily_absent_wizard_allowed_company_rel',
        'wizard_id',
        'company_id',
        string='Allowed Companies',
        default=lambda self: self.env.user.company_ids,
        readonly=True,
    )
    report_company_ids = fields.Many2many(
        'res.company',
        'daily_absent_wizard_report_company_rel',
        'wizard_id',
        'company_id',
        string='Companies',
    )

    def _resolve_employee_ids(self):
        if self.type == 'employee_type':
            result_ids = self.employee_ids.ids
        elif self.type == 'department_type':
            result_ids = self.env['hr.employee'].search([('department_id', '=', self.department_id.id)]).ids
        elif self.type == 'company_type':
            result_ids = self.env['hr.employee'].search([('company_id', 'in', self.report_company_ids.ids)]).ids
        else:
            result_ids = self.env['hr.employee'].search(
                [('default_operating_unit_id', '=', self.operating_unit_id.id)]
            ).ids
        return result_ids

    def process_report(self):
        employee_ids = self._resolve_employee_ids()
        report_sections = self.env['hr.employee'].sudo().get_daily_absent_report_data(
            self.start_date, self.end_date, employee_ids
        )
        if not report_sections:
            raise UserError(_("No absent employees found for the selected filters and date range."))
        data = {
            'start_date': str(self.start_date),
            'end_date': str(self.end_date),
            'result': report_sections,
        }
        return self.env.ref('hr_attendance_report.action_daily_absent_doc').report_action(None, data=data)

    def process_report_xlsx(self):
        employee_ids = self._resolve_employee_ids()
        report_sections = self.env['hr.employee'].sudo().get_daily_absent_report_data(
            self.start_date, self.end_date, employee_ids
        )
        if not report_sections:
            raise UserError(_("No absent employees found for the selected filters and date range."))
        data = {
            'start_date': str(self.start_date),
            'end_date': str(self.end_date),
            'result': report_sections,
        }
        return self.env.ref('hr_attendance_report.action_daily_absent_xlsx').report_action(self, data=data)
