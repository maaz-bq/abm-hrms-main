from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

class District(models.Model):
    _name = "district"
    _description = "District"
    _order = 'name asc'

    name = fields.Char(
        string="Name",
        required=True,
        translate=True,
        help="Name can be maximum 100 characters",
    )
    division_id = fields.Many2one("division", string="Division")
    country_id = fields.Many2one("res.country", string="Country")

    @api.onchange('country_id')
    def _onchange_country(self):
        self.division_id = False

    @api.onchange('division_id')
    def _onchange_division(self):
        self.name = False

    @api.onchange("name")
    def _onchange_name(self):
        if self.name:
            self.name = str(self.name).strip()
    
    @api.constrains('name', 'country_id', 'division_id')
    def _check_unique_constraint(self):
        for rec in self:
            if not rec.name or not rec.country_id or not rec.division_id:
                continue  # Skip if required fields are missing

            domain = [
                ('id', '!=', rec.id),
                ('country_id', '=', rec.country_id.id),
                ('division_id', '=', rec.division_id.id),
                ('name', '=ilike', rec.name),
            ]
            if self.search_count(domain):
                raise ValidationError(_("District Name of the division must be unique."))
