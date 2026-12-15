from odoo import models, fields

class EmployeeHolidaysApprobation(models.Model):
    _name = "hr.employee.holidays.approbation"
    _description = "Employee Holidays Approbation"
    _order = "sequence"
    
    holidays = fields.Many2one('hr.leave', string='Holidays', required=True,  ondelete='cascade')
    approver = fields.Many2one('res.users', string='Approver', required=True)
    sequence = fields.Integer(string='Approbation sequence', default=10, required=True)
    date = fields.Datetime(string='Date', default=fields.Datetime.now())
    