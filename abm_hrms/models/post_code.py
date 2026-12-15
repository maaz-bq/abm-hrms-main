from odoo import api, fields, models, _
from odoo.exceptions import ValidationError



class PostCode(models.Model):
    _name = "postcode"
    _description = "PostCode"
    _order = 'name asc'

    name = fields.Char(
        string="Name",
        required=True,
        translate=True,
        help="Name can be maximum 100 characters",
    )
    thana_id = fields.Many2one("district.thana", string="Thana")
    district_id = fields.Many2one("district", string="District")
    division_id = fields.Many2one("division", string="Division")
    country_id = fields.Many2one("res.country", string="Country")

    @api.onchange('country_id')
    def _onchange_country(self):
        self.division_id = False

    @api.onchange('division_id')
    def _onchange_division(self):
        self.district_id = False

    @api.onchange('district_id')
    def _onchange_district(self):
        self.thana_id = False

    @api.onchange('thana_id')
    def _onchange_thana(self):
        self.name = False

    @api.onchange("name")
    def _onchange_name(self):
        if self.name:
            self.name = str(self.name).strip()
        
    @api.constrains('name', 'country_id', 'division_id', 'district_id', 'thana_id')
    def _check_unique_constraint(self):
        for rec in self:
            if not rec.name or not rec.country_id or not rec.division_id or not rec.district_id or not rec.thana_id:
                continue  # Skip incomplete records

            domain = [
                ('id', '!=', rec.id),
                ('country_id', '=', rec.country_id.id),
                ('division_id', '=', rec.division_id.id),
                ('district_id', '=', rec.district_id.id),
                ('thana_id', '=', rec.thana_id.id),
                ('name', '=ilike', rec.name),
            ]
            if self.search_count(domain):
                raise ValidationError(_("Post Code of the Thana must be unique."))        
