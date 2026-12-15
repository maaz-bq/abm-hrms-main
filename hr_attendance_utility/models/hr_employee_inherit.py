from odoo import api, fields, models


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    def get_late_attendance_policies(self, emp_id):
        policy_ids = []
        employee = self.env['hr.employee'].search([('id', '=', emp_id)])
        policies = self.env['hr.late.attendance.policy'].search([], order='sequence')
        for policy in policies:
            if policy.policy_select_field == 'company' and employee.company_id in policy.company_ids:
                policy_ids.append(policy.id)
            elif policy.policy_select_field == 'job' and employee.job_id in policy.job_ids:
                policy_ids.append(policy.id)
            elif policy.policy_select_field == 'employee' and employee.id in policy.employee_ids.mapped('id'):
                policy_ids.append(policy.id)
            else:
                employee_operating_unit_ids = set(employee.operating_unit_ids.mapped('id'))
                policy_unit_ids = set(policy.operating_unit_ids.mapped('id'))
                if len(employee_operating_unit_ids.intersection(policy_unit_ids)) > 0:
                    policy_ids.append(policy.id)
        return policy_ids
