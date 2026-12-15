from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class DistrictThana(models.Model):
    _name = "district.thana"
    _description = "District Upazila/Thana"
    _order = 'name asc'

    name = fields.Char(
        string="Upazila/Thana",
        required=True,
        translate=True,
        help="Name can be maximum 100 characters",
    )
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
        self.name = False

    @api.onchange("name")
    def _onchange_name(self):
        if self.name:
            self.name = str(self.name).strip()
            
    # This constraint was applied in odoo version 13
    # @api.constrains('name')
    # def _check_unique_constraint(self):
    #     msg = "Upazila name of the district of the division"
    #     envObj = self.env['district.thana']
    #     conditionList = [('country_id', '=', self.country_id.id), ('division_id', '=', self.division_id.id), ('district_id', '=', self.district_id.id),
    #                      ('name', '=ilike', self.name)]
    #     validator.check_duplicate_value(self, envObj, conditionList, msg)

    @api.constrains('name', 'country_id', 'division_id', 'district_id')
    def _check_unique_constraint(self):
        for rec in self:
            domain = [
                ('id', '!=', rec.id),
                ('country_id', '=', rec.country_id.id),
                ('division_id', '=', rec.division_id.id),
                ('district_id', '=', rec.district_id.id),
                ('name', '=ilike', rec.name),
            ]
            if self.search_count(domain):
                raise ValidationError(_("Upazila name of the district of the division must be unique!"))