from odoo import models, fields

class HrEmployeeEducationInfo(models.Model):
    """Table for keep employee family information"""

    _name = 'hr.employee.education.info'
    _description = 'HR Employee Education'

    employee_id = fields.Many2one('hr.employee', string="Employee", help='Select corresponding Employee')
    degree = fields.Char(string='Degree')
    group = fields.Char(string='Group')
    passing_year = fields.Char(string='Passing Year')
    result = fields.Char(string='Result')
    attachment_ids = fields.Many2many('ir.attachment', 'certificate_id', string="Scan Copy", help="Attach files here")
