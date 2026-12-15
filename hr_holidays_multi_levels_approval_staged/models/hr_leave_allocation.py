# -*- coding: utf-8 -*-
from odoo import api, models, _
from odoo.exceptions import AccessError


class HrLeaveAllocation(models.Model):
    _inherit = 'hr.leave.allocation'

    def _register_hook(self):
        """Re-apply create strip after ``-u all`` reloads core hr_holidays ACLs."""
        super()._register_hook()
        from ..hooks import force_officer_allocation_rules
        force_officer_allocation_rules(self.env)

    def _domain_employee_id(self):
        """Match leave create scoping: officers → self + Holidays Approvers chain;
        Administrators and staged approvers → all employees in allowed companies.
        """
        domain = [
            ('active', '=', True),
            ('company_id', 'in', self.env.companies.ids),
        ]
        user = self.env.user
        if user.has_group('hr_holidays.group_hr_holidays_manager'):
            return domain
        if user.is_staged_approver():
            return domain
        if user.has_group('hr_holidays.group_hr_holidays_user'):
            return domain + [
                '|',
                ('user_id', '=', user.id),
                ('holidays_approvers.approver.user_id', '=', user.id),
            ]
        return domain + [
            ('leave_manager_id', '=', user.id),
        ]

    def _user_can_manage_allocation(self):
        """Create / Approve / Refuse: staged approvers or Time Off Administrator."""
        user = self.env.user
        if user.has_group('hr_holidays.group_hr_holidays_manager'):
            return True
        return user.is_staged_approver()

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.is_superuser() and not self._user_can_manage_allocation():
            raise AccessError(_(
                'Only HR Approver, Audit Approver, Head of HR Approver, or '
                'Time Off Administrator can create allocations.'
            ))
        return super().create(vals_list)

    @api.depends('state')
    def _compute_can_approve(self):
        super()._compute_can_approve()
        if self.env.is_superuser() or self._user_can_manage_allocation():
            return
        for allocation in self:
            allocation.can_approve = False

    def action_approve(self):
        self._check_user_can_manage_allocation()
        return super().action_approve()

    def action_validate(self):
        self._check_user_can_manage_allocation()
        return super().action_validate()

    def action_refuse(self):
        self._check_user_can_manage_allocation()
        return super().action_refuse()

    def action_set_to_confirm(self):
        self._check_user_can_manage_allocation()
        return super().action_set_to_confirm()

    def _check_user_can_manage_allocation(self):
        if self.env.is_superuser() or self._user_can_manage_allocation():
            return
        raise AccessError(_(
            'Only HR Approver, Audit Approver, Head of HR Approver, or '
            'Time Off Administrator can approve or refuse allocations.'
        ))
