from odoo import api, fields, models, _
from odoo.exceptions import UserError, AccessError


APPROVAL_STAGE_SELECTION = [
    ('supervisor', 'Supervisor'),
    ('hr', 'HR Approver'),
    ('audit', 'Audit Approver'),
    ('hohr', 'Head of HR Approver'),
]


class HrStagedApprovalMixin(models.AbstractModel):
    """Shared supervisor chain + HR / Audit / HOHR group approval workflow."""

    _name = 'hr.staged.approval.mixin'
    _description = 'HR Staged Group Approval Mixin'

    GROUP_HR = 'hr_staged_approval.group_hr_approver'
    GROUP_AUDIT = 'hr_staged_approval.group_audit_approver'
    GROUP_HOHR = 'hr_staged_approval.group_head_hr_approver'

    APPROVAL_STAGE_SELECTION = APPROVAL_STAGE_SELECTION

    approval_stage = fields.Selection(
        selection=APPROVAL_STAGE_SELECTION,
        string='Approval Stage',
        default='supervisor',
        tracking=True,
        copy=False,
        readonly=True,
    )
    current_approver_display = fields.Char(
        string='Current Approver',
        compute='_compute_current_approver_display',
    )
    can_edit_staged_fields = fields.Boolean(
        compute='_compute_can_edit_staged_fields',
    )

    # -------------------------------------------------------------------------
    # Hooks for concrete models
    # -------------------------------------------------------------------------

    def _staged_approval_confirm_state(self):
        return 'confirm'

    def _staged_get_employee(self):
        self.ensure_one()
        return self.employee_id

    def _staged_get_supervisor_approver_lines(self):
        self.ensure_one()
        return self._staged_get_employee().sudo().holidays_approvers

    def _staged_has_supervisor_chain(self):
        self.ensure_one()
        return bool(self._staged_get_supervisor_approver_lines())

    def _staged_log_approbation(self, stage, sequence=10):
        raise NotImplementedError

    def _staged_next_approbation_sequence(self):
        self.ensure_one()
        return 10

    def _staged_final_validate(self):
        raise NotImplementedError

    def _staged_should_skip_supervisor_on_submit(self):
        """Override on manual attendance for HR-created requests."""
        return False

    def _staged_request_label(self):
        return _('request')

    # -------------------------------------------------------------------------
    # Group / permission helpers
    # -------------------------------------------------------------------------

    def _user_is_hr_approver(self):
        return self.env.user.has_group(self.GROUP_HR)

    def _user_is_audit_approver(self):
        return self.env.user.has_group(self.GROUP_AUDIT)

    def _user_is_hohr_approver(self):
        return self.env.user.has_group(self.GROUP_HOHR)

    def _user_is_supervisor_approver(self):
        self.ensure_one()
        pending = self.pending_approver.sudo()
        user = self.env.user
        if not pending:
            return False
        if pending.user_id == user:
            return True
        transfer_user = getattr(pending, 'transfer_holidays_approvals_to_user', False)
        return bool(transfer_user and transfer_user == user)

    def _user_can_approve_staged(self):
        self.ensure_one()
        if self.state != self._staged_approval_confirm_state():
            return False
        stage = self.approval_stage
        if stage == 'supervisor':
            if self._user_is_supervisor_approver():
                return True
            return self._user_is_hr_approver() and self._staged_has_supervisor_chain()
        if stage == 'hr':
            return self._user_is_hr_approver()
        if stage == 'audit':
            return self._user_is_audit_approver()
        if stage == 'hohr':
            return self._user_is_hohr_approver()
        return False

    def _compute_staged_current_user_is_approver(self):
        for record in self:
            if (
                record.state == record._staged_approval_confirm_state()
                and record.approval_stage
            ):
                record.current_user_is_approver = record._user_can_approve_staged()

    @api.depends_context('uid')
    @api.depends('pending_approver', 'approval_stage', 'state')
    def _compute_can_edit_staged_fields(self):
        for record in self:
            if record.state != record._staged_approval_confirm_state():
                record.can_edit_staged_fields = False
                continue
            stage = record.approval_stage
            if stage == 'supervisor':
                record.can_edit_staged_fields = (
                    record._user_is_supervisor_approver()
                    or record._user_is_hr_approver()
                )
            elif stage == 'hr':
                record.can_edit_staged_fields = record._user_is_hr_approver()
            elif stage == 'audit':
                record.can_edit_staged_fields = record._user_is_audit_approver()
            elif stage == 'hohr':
                record.can_edit_staged_fields = record._user_is_hohr_approver()
            else:
                record.can_edit_staged_fields = False

    @api.depends('pending_approver', 'approval_stage', 'state')
    def _compute_current_approver_display(self):
        stage_labels = dict(self._fields['approval_stage'].selection)
        for record in self:
            if record.state != record._staged_approval_confirm_state():
                record.current_approver_display = False
                continue
            pending = record.pending_approver.sudo()
            if pending:
                record.current_approver_display = pending.name
            elif record.approval_stage:
                record.current_approver_display = stage_labels.get(
                    record.approval_stage, record.approval_stage
                )
            else:
                record.current_approver_display = False

    @api.model
    def _search_staged_current_user_is_approver(self, operator, value):
        if operator not in ('=', '!='):
            raise NotImplementedError(
                _('Unsupported search operator on current_user_is_approver.')
            )
        want_match = (operator == '=') == bool(value)
        candidates = self.search([('state', '=', self._staged_approval_confirm_state())])
        matched = candidates.filtered(lambda record: record._user_can_approve_staged())
        if want_match:
            return [('id', 'in', matched.ids)]
        return [('id', 'not in', matched.ids)]

    # -------------------------------------------------------------------------
    # Workflow
    # -------------------------------------------------------------------------

    def _enter_stage(self, stage):
        self.ensure_one()
        self.sudo().write({
            'approval_stage': stage,
            'pending_approver': False,
        })

    def _setup_staged_confirm(self):
        for record in self.sudo():
            if record._staged_should_skip_supervisor_on_submit():
                record.write({'approval_stage': 'hr', 'pending_approver': False})
                continue
            approvers = record._staged_get_supervisor_approver_lines()
            if approvers:
                record.write({
                    'approval_stage': 'supervisor',
                    'pending_approver': approvers[0].approver.id,
                })
            else:
                record.write({'approval_stage': 'hr', 'pending_approver': False})

    def _action_approve_supervisor_chain(self):
        self.ensure_one()
        if not self._user_is_supervisor_approver():
            raise AccessError(
                _('You are not the pending supervisor for this %s.', self._staged_request_label())
            )

        approvers = self._staged_get_supervisor_approver_lines()
        is_last_approbation = False
        sequence = 0
        next_approver = None
        for approver_line in approvers:
            sequence += 1
            if self.pending_approver.id == approver_line.approver.id:
                if sequence == len(approvers):
                    is_last_approbation = True
                else:
                    next_approver = approvers[sequence].approver

        self._staged_log_approbation('supervisor', sequence=self._staged_next_approbation_sequence())

        if is_last_approbation:
            self._enter_stage('hr')
        elif next_approver:
            self.sudo().write({'pending_approver': next_approver.id})

    def _needs_hr_bypass_wizard(self):
        self.ensure_one()
        return (
            self.state == self._staged_approval_confirm_state()
            and self.approval_stage == 'supervisor'
            and self._user_is_hr_approver()
            and not self._user_is_supervisor_approver()
        )

    def _action_open_hr_bypass_wizard(self):
        self.ensure_one()
        return {
            'name': _('HR Bypass'),
            'type': 'ir.actions.act_window',
            'res_model': 'hr.staged.approval.bypass.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_res_model': self._name,
                'default_res_id': self.id,
            },
        }

    def _action_hr_bypass(self):
        self.ensure_one()
        if not self._user_is_hr_approver():
            raise AccessError(_('Only HR Approvers can bypass the supervisor chain.'))
        if self.approval_stage != 'supervisor':
            raise UserError(_('HR bypass is only available during the supervisor stage.'))

        self._staged_log_approbation('hr', sequence=self._staged_next_approbation_sequence())
        self._enter_stage('audit')

    def _action_approve_group_stage(self):
        self.ensure_one()
        stage = self.approval_stage
        if stage == 'hr':
            if not self._user_is_hr_approver():
                raise AccessError(_('Only HR Approvers can approve at this stage.'))
            self._staged_log_approbation('hr', sequence=self._staged_next_approbation_sequence())
            self._enter_stage('audit')
        elif stage == 'audit':
            if not self._user_is_audit_approver():
                raise AccessError(_('Only Audit Approvers can approve at this stage.'))
            self._staged_log_approbation('audit', sequence=self._staged_next_approbation_sequence())
            self._enter_stage('hohr')
        elif stage == 'hohr':
            if not self._user_is_hohr_approver():
                raise AccessError(_('Only Head of HR Approvers can approve at this stage.'))
            self._staged_log_approbation('hohr', sequence=self._staged_next_approbation_sequence())
            self.sudo()._staged_final_validate()
        else:
            raise UserError(_('This %s is not awaiting group approval.', self._staged_request_label()))

    def _run_staged_action_approve(self):
        bypass_records = self.filtered(lambda record: record._needs_hr_bypass_wizard())
        other_records = self - bypass_records
        for record in other_records:
            if record.state != record._staged_approval_confirm_state():
                raise UserError(
                    _('Only %ss awaiting approval can be approved.', record._staged_request_label())
                )
            if record.approval_stage == 'supervisor':
                record._action_approve_supervisor_chain()
            else:
                record._action_approve_group_stage()
        if bypass_records:
            if len(bypass_records) > 1:
                raise UserError(
                    _('HR bypass can only be applied to one %s at a time.',
                      bypass_records[0]._staged_request_label())
                )
            return bypass_records._action_open_hr_bypass_wizard()
        return True

    def _clear_staged_approval_on_validate(self):
        self.sudo().write({
            'approval_stage': False,
            'pending_approver': False,
        })
