from odoo import api, fields, models


class HrEmployee(models.Model):
    _inherit = "hr.contract"

    is_public_holiday_applicable = fields.Boolean(string="Public Holiday Applicable", default=True)
    is_overtime_applicable = fields.Boolean(string="Overtime Applicable", default=False)
