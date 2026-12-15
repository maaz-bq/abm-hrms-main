# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError


class HrOtRequisition(models.Model):
    _name = 'hr.ot.requisition'
    _inherit = [
        'hr.ot.requisition',
        'hr.staged.approval.mixin',
    ]

    current_user_is_approver = fields.Boolean(
        search='_search_staged_current_user_is_approver',
    )

    def _staged_approval_confirm_state(self):
        """OT uses to_approve (Manual Attendance uses confirm)."""
        return 'to_approve'

    def _staged_request_label(self):
        return 'overtime requisition'

    @api.model
    def _get_ot_employee_domain(self):
        if self.env.user.is_staged_approver():
            return [
                ('active', '=', True),
                ('company_id', 'in', self.env.companies.ids),
            ]
        return super()._get_ot_employee_domain()

    def _staged_should_skip_supervisor_on_submit(self):
        """HR creating OT for someone else skips supervisors (same as MA)."""
        self.ensure_one()
        employee_user = self.employee_id.user_id
        return bool(
            self.env.user.has_group(self.GROUP_HR)
            and employee_user
            and self.env.user != employee_user
        )

    def _staged_log_approbation(self, stage, sequence=10):
        self.ensure_one()
        self.env['hr.employee.ot.approbation'].create({
            'ot_ids': self.id,
            'approver': self.env.uid,
            'sequence': sequence,
            'date': fields.Datetime.now(),
            'approval_stage': stage,
        })

    def _staged_next_approbation_sequence(self):
        self.ensure_one()
        last = self.approbations.sorted('sequence', reverse=True)[:1]
        return (last.sequence + 1) if last else 1

    def _staged_final_validate(self):
        self._clear_staged_approval_on_validate()
        return super().action_validate()

    @api.depends_context('uid')
    @api.depends('pending_approver', 'state', 'approval_stage')
    def _compute_current_user_is_approver(self):
        for ot in self:
            ot.current_user_is_approver = False
        self._compute_staged_current_user_is_approver()

    @api.depends_context('uid')
    @api.depends('pending_approver', 'state', 'approval_stage')
    def _compute_can_approve(self):
        """Keep can_approve in sync for any leftover view refs; staged UI uses
        current_user_is_approver."""
        for ot in self:
            ot.can_approve = bool(
                ot.state == ot._staged_approval_confirm_state()
                and ot._user_can_approve_staged()
            )

    def action_submit(self):
        if self.filtered(lambda ot: ot.state != 'to_submit'):
            raise UserError(_(
                'Overtime requisition must be in To Submit state in order to submit it.'
            ))
        self.sudo().write({'state': 'to_approve'})
        self._setup_staged_confirm()
        return True

    def action_approve(self):
        result = self._run_staged_action_approve()
        return result if isinstance(result, dict) else True

    def action_validate(self):
        self._clear_staged_approval_on_validate()
        return super().action_validate()

    def action_refuse(self):
        if self.env.su:
            self.write({'state': 'refuse'})
            self._clear_staged_approval_on_validate()
            return True
        for ot in self:
            if ot.state != ot._staged_approval_confirm_state():
                raise UserError(_(
                    'Only overtime requisitions awaiting approval can be refused.'
                ))
            if not ot._user_can_approve_staged():
                raise AccessError(_(
                    'Only the pending approver for the current stage can refuse '
                    'this overtime requisition.'
                ))
        self.write({'state': 'refuse'})
        self._clear_staged_approval_on_validate()
        return True

    def action_reset(self):
        """Reset stays Attendance Officer (same as Manual Attendance Reset to Draft)."""
        res = super().action_reset()
        self._clear_staged_approval_on_validate()
        return res
