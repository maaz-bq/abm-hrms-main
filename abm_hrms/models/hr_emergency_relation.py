from odoo import models, fields

class EmployeeRelationInfo(models.Model):
    """Table for keep employee family information"""

    _name = 'hr.employee.relation'
    _description = 'hr.employee.relation'

    name = fields.Char(string="Relationship", help="Relationship with thw employee")
