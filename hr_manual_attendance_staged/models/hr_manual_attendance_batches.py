from odoo import api, fields, models, _
from odoo.exceptions import UserError


class HrManualAttendanceBatches(models.Model):
    _name = 'hr.manual.attendance.batches'
    _inherit = [
        'hr.manual.attendance.batches',
        'hr.manual.attendance.employee.domain.mixin',
        'hr.staged.approval.mixin',
    ]

    def _register_hook(self):
        """Re-strip tour/legacy ACL after ``-u all`` reloads base module rights."""
        super()._register_hook()
        from odoo.addons.hr_manual_attendance_staged.hooks import (
            force_manual_attendance_access,
        )
        force_manual_attendance_access(self.env)

    current_user_is_approver = fields.Boolean(search='_search_staged_current_user_is_approver')

    # Stored so the Supervised Manual Attendance Batches search panel can group
    # and count on it; hr.manual.attendance.batches carries no company of its own.
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        related='employee_id.company_id',
        store=True,
        index=True,
        readonly=True,
    )

    def _staged_request_label(self):
        return 'manual attendance batch request'

    def _staged_should_skip_supervisor_on_submit(self):
        self.ensure_one()
        employee_user = self.employee_id.user_id
        return bool(
            self.env.user.has_group(self.GROUP_HR)
            and employee_user
            and self.env.user != employee_user
        )

    def _staged_log_approbation(self, stage, sequence=10):
        self.ensure_one()
        self.env['hr.employee.manual.att.approbation'].create({
            'manual_attandance_batches_id': self.id,
            'approver': self.env.uid,
            'sequence': sequence,
            'date': fields.Datetime.now(),
            'approval_stage': stage,
        })

    def _staged_next_approbation_sequence(self):
        self.ensure_one()
        last = self.approbations_ids.sorted('sequence', reverse=True)[:1]
        return (last.sequence + 1) if last else 1

    def _staged_final_validate(self):
        self._clear_staged_approval_on_validate()
        return super(HrManualAttendanceBatches, self).action_validate()

    @api.depends('pending_approver', 'state', 'approval_stage')
    def _compute_current_user_is_approver(self):
        super()._compute_current_user_is_approver()
        self._compute_staged_current_user_is_approver()

    def action_confirm(self):
        if self.filtered(lambda manual_attendance: manual_attendance.state != 'draft'):
            raise UserError(_(
                'Manual Attendance request must be in Draft state ("To Submit") in order to confirm it.'
            ))
        self.line_ids.action_confirm()
        self.sudo().write({'state': 'confirm'})
        self._setup_staged_confirm()
        return True

    def action_approve(self):
        result = self._run_staged_action_approve()
        return result if isinstance(result, dict) else True

    def action_validate(self):
        self._clear_staged_approval_on_validate()
        return super(HrManualAttendanceBatches, self).action_validate()
