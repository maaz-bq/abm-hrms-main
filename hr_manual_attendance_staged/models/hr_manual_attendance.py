from odoo import api, fields, models, _
from odoo.exceptions import UserError


class HrManualAttendance(models.Model):
    _name = 'hr.manual.attendance'
    _inherit = [
        'hr.manual.attendance',
        'hr.manual.attendance.employee.domain.mixin',
        'hr.staged.approval.mixin',
    ]

    current_user_is_approver = fields.Boolean(search='_search_staged_current_user_is_approver')

    def _staged_request_label(self):
        return 'manual attendance request'

    def _staged_should_skip_supervisor_on_submit(self):
        self.ensure_one()
        if self.parent_id:
            return False
        employee_user = self.employee_id.user_id
        return bool(
            self.env.user.has_group(self.GROUP_HR)
            and employee_user
            and self.env.user != employee_user
        )

    def _staged_log_approbation(self, stage, sequence=10):
        self.ensure_one()
        self.env['hr.employee.manual.att.approbation'].create({
            'manual_attandance_id': self.id,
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
        return super(HrManualAttendance, self).action_validate()

    @api.depends('pending_approver', 'state', 'approval_stage')
    def _compute_current_user_is_approver(self):
        super()._compute_current_user_is_approver()
        self._compute_staged_current_user_is_approver()

    def action_confirm(self):
        if self.filtered(lambda manual_attendance: manual_attendance.state != 'draft'):
            raise UserError(_(
                'Manual Attendance request must be in Draft state ("To Submit") in order to confirm it.'
            ))
        standalone = self.filtered(lambda record: not record.parent_id)
        batch_lines = self - standalone
        if batch_lines:
            batch_lines.sudo().write({'state': 'confirm'})
        if standalone:
            standalone.sudo().write({'state': 'confirm'})
            standalone._setup_staged_confirm()
        return True

    def action_approve(self):
        standalone = self.filtered(lambda record: not record.parent_id)
        if self - standalone:
            raise UserError(_(
                'Approve the batch request instead of individual lines inside a batch.'
            ))
        result = standalone._run_staged_action_approve()
        return result if isinstance(result, dict) else True

    def action_validate(self):
        self._clear_staged_approval_on_validate()
        return super(HrManualAttendance, self).action_validate()
