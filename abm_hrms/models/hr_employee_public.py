from odoo import fields, models


class InheritedHrEmployeePublic(models.Model):
    _inherit = 'hr.employee.public'

    # hr.employee.identification_id is widened to base.group_user because the
    # number is printed on the employee badge. The public profile is a separate
    # SQL view, so it has to declare the column too, otherwise any search made
    # by a non-HR user (which core reroutes to this model) fails on the field.
    identification_id = fields.Char(string='Identification No', readonly=True)

    # Do not mirror is_allow_app / access_token here. Those columns live on
    # hr.employee only when zi_team is installed; declaring them on this SQL
    # view while that module is absent breaks registry init.
