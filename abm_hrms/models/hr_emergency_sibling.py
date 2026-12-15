from odoo import models, fields

class HrEmployeeSiblings(models.Model):
    _name = 'hr.employee.siblings'
    _description = 'hr.employee.siblings'
    _rec_name = 'employee_id'

    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, ondelete="cascade")

    sibling_name = fields.Char(string="Name")
    sibling_age = fields.Integer(string="Age")
    sibling_occupation = fields.Char(string="Occupation")
    sibling_organization = fields.Char(string="Organization")
    sibling_contact = fields.Char(string="Contact")