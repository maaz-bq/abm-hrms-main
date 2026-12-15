


from odoo import models, fields

class EmployeeLeaveReportWizard(models.TransientModel):
    _name = 'employee.leave.report.wizard'
    _description = 'Employee Leave Report Wizard'

    employee_id = fields.Many2one('hr.employee', string='Employee')
    report_type = fields.Selection([('employee', 'By Employee'),('department','By Department')], string="Report Type", default='employee')
    leave_year_id = fields.Many2one('date.range', string='Leave Year')
    department_id = fields.Many2one('hr.department', string='Department')
    is_include_details = fields.Boolean(default=False, string="Include Details")


    def action_print_report(self):
        employee_ids = []
        if self.report_type == 'employee':
            employee_ids = [self.employee_id.id]
        elif self.report_type == 'department':
            employee_ids = self.department_id.member_ids.ids
        
        
        return self.env.ref('hr_employee_leave_report.employee_leave_report_action').report_action(self, data={'employee_ids': employee_ids,
                                                                                                               'date_range_start': self.leave_year_id.date_start,
                                                                                                               'date_range_end': self.leave_year_id.date_end,
                                                                                                               'department_name': self.employee_id.department_id.name if self.report_type == 'employee' else self.department_id.name,
                                                                                                               'is_include_details': self.is_include_details
                                                                                                               })
    
    
