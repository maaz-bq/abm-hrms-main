from odoo import api, models, fields


class EmployeeHolidaysApprover(models.Model):
    _name = "hr.employee.holidays.approver"
    _description = "Employee Holidays Approver"
    _order = "sequence"

    employee = fields.Many2one('hr.employee', string='Employee', required=True)
    approver = fields.Many2one('hr.employee', string='Approver', required=True)
    sequence = fields.Integer(string='Approver sequence', default=10, required=True)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('approver', False):
                existing_approver = self.search([('approver', '=', vals.get('approver', False)),
                                                 ('employee', '=', vals.get('employee', False))], limit=1)
                if not existing_approver:
                    super().create(vals)
