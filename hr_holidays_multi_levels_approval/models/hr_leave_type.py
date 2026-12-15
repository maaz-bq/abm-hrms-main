from odoo import models, fields, api


class HrLeaveTypes(models.Model):
    _inherit = 'hr.leave.type'

    leave_validation_type = fields.Selection(
        selection_add=[('holiday_approver', 'By Holiday Approver')])
