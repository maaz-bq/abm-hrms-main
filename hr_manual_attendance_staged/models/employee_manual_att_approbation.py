from odoo import fields, models

from odoo.addons.hr_staged_approval.models.staged_approval_mixin import APPROVAL_STAGE_SELECTION


class EmployeeManualAttendanceApprobation(models.Model):
    _inherit = 'hr.employee.manual.att.approbation'

    approval_stage = fields.Selection(
        selection=APPROVAL_STAGE_SELECTION,
        string='Approval Stage',
    )

    manual_attandance_id = fields.Many2one(required=False)
    manual_attandance_batches_id = fields.Many2one(required=False)
    manual_attandance_batches_tour_id = fields.Many2one(
        'hr.manual.attendance.batches.tour',
        string='Manual Attendance Batches Tour',
        ondelete='cascade',
    )
