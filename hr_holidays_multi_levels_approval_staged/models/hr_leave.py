from odoo import api, models, fields, _
from odoo.exceptions import AccessError, UserError


class HrLeave(models.Model):
    _name = 'hr.leave'
    _inherit = ['hr.leave', 'hr.staged.approval.mixin']

    current_user_is_approver = fields.Boolean(search='_search_staged_current_user_is_approver')

    def _staged_request_label(self):
        return 'leave request'

    def _staged_log_approbation(self, stage, sequence=10):
        self.ensure_one()
        self.env['hr.employee.holidays.approbation'].create({
            'holidays': self.id,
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
        return self.with_context(skip_holidays_approbation_log=True).action_validate()

    def _get_employee_domain(self):
        """Officers: supervised employees + self. Administrators: all in allowed companies."""
        user = self.env.user
        if user.has_group('hr_holidays.group_hr_holidays_manager'):
            return super()._get_employee_domain()
        if user.is_staged_approver():
            return [
                ('active', '=', True),
                ('company_id', 'in', self.env.companies.ids),
            ]
        if user.has_group('hr_holidays.group_hr_holidays_user'):
            return [
                ('active', '=', True),
                ('company_id', 'in', self.env.companies.ids),
                '|',
                ('user_id', '=', user.id),
                ('holidays_approvers.approver.user_id', '=', user.id),
            ]
        return super()._get_employee_domain()

    @api.constrains('employee_id')
    def _check_employee_create_scope(self):
        user = self.env.user
        if (
            user.has_group('hr_holidays.group_hr_holidays_manager')
            or not user.has_group('hr_holidays.group_hr_holidays_user')
        ):
            return
        Employee = self.env['hr.employee'].sudo()
        domain = self._get_employee_domain()
        for leave in self:
            if leave.employee_id and not Employee.search_count(
                domain + [('id', '=', leave.employee_id.id)]
            ):
                raise AccessError(_(
                    'You can only create or update time off for yourself or '
                    'employees in your Holidays Approvers chain.'
                ))

    @api.depends(
        'pending_approver',
        'pending_approver.transfer_holidays_approvals_to_user',
        'state',
        'approval_stage',
    )
    def _compute_current_user_is_approver(self):
        super()._compute_current_user_is_approver()
        self._compute_staged_current_user_is_approver()

    def action_draft(self):
        res = super().action_draft()
        self.filtered(lambda leave: leave.state == 'draft').write({'approval_stage': False})
        return res

    def action_confirm(self):
        for leave in self:
            if leave.holiday_status_id.support_document and not leave.supported_attachment_ids:
                raise UserError(_(
                    'Supporting document is required for this time off type'
                ))
        self.write({'state': 'confirm'})
        self._setup_staged_confirm()
        return True

    def action_approve(self):
        result = self._run_staged_action_approve()
        return result if isinstance(result, dict) else True

    def action_validate(self):
        self._clear_staged_approval_on_validate()
        return super(HrLeave, self).action_validate()
