from odoo import fields, models


class HrEmployeeBase(models.AbstractModel):
    _inherit = 'hr.employee.base'

    employee_sequence = fields.Integer(
        string='Employee Sequence',
        index=True,
        help='Manual list order for employees (used by payroll, attendance summary, and UI).',
    )