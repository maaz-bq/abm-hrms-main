import time
import pytz
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
from datetime import date, datetime, timedelta


class HREmployeeShift(models.Model):
    _name = 'hr.employee.shift'
    _order = 'id desc'
    _description = 'Employee Shift'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    employee_id = fields.Many2one('hr.employee', string='Employee')

    @api.onchange('employee_id')
    def onchange_employee_id(self):
        if self.employee_id:
            # Update the employee_id in all related shifting history records
            for record in self.shift_emp_ids:
                record.employee_id = self.employee_id.id
        # if self.employee_id:
        #     # Update context with the employee_id
        #     new_context = dict(self.env.context)
        #     new_context['employee_id'] = self.employee_id.id
        #
        #     # Use with_context to apply the new context
        #     self = self.with_context({'employee_id': self.employee_id.id})

    shift_emp_ids = fields.One2many('hr.shifting.history', 'shift_employee_id', tracking=True)
