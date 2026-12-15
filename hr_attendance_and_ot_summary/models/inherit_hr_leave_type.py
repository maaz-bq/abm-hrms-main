from odoo import models, fields
from odoo.exceptions import UserError

class InheritHrLeaveType(models.Model):
    _inherit = "hr.leave.type"

    is_medical_leave = fields.Boolean('Is Medical Leave', default=False)
    is_compensatory_leave = fields.Boolean('Is Compensatory Leave', default=False)
