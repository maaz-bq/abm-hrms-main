from odoo import models


class HrEmployee(models.Model):
    _inherit = 'hr.employee'
    _order = 'employee_sequence, name'


class HrEmployeePublic(models.Model):
    _inherit = 'hr.employee.public'
    _order = 'employee_sequence, name'
