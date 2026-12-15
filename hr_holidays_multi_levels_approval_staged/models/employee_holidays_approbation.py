from odoo import fields, models

from odoo.addons.hr_staged_approval.models.staged_approval_mixin import APPROVAL_STAGE_SELECTION


class EmployeeHolidaysApprobation(models.Model):
    _inherit = 'hr.employee.holidays.approbation'

    approval_stage = fields.Selection(
        selection=APPROVAL_STAGE_SELECTION,
        string='Approval Stage',
    )
