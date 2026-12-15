from odoo import api, fields, models
from odoo.exceptions import ValidationError


class HrEmployeeContactRelation(models.Model):
    _name = 'hr.employee.contact.relation'
    _description = 'hr.employee.contact.relation'
    _order = 'name'

    name = fields.Char(string="Name", required=True)

    @api.onchange("name")
    def _onchange_name(self):
        if self.name:
            self.name = str(self.name).strip()

    @api.constrains('name')
    def _check_unique_constraint_name(self):
        for record in self:
            existing = self.env['hr.employee.contact.relation'].search([
                ('name', '=', record.name),
                ('id', '!=', record.id)
            ], limit=1)
            if existing:
                raise ValidationError(f'Name "{record.name}" already exists.')
