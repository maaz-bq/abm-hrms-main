# -*- coding: utf-8 -*-
from odoo import api, fields, models


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    show_full_profile_details = fields.Boolean(
        compute='_compute_show_full_profile_details',
        help='Staged approvers / HR managers see full profile on any employee; '
             'others (e.g. supervisors with Time Off Officer) only on their own.',
    )

    @api.model
    def _user_has_full_employee_profile_access(self):
        user = self.env.user
        if user.has_group('hr.group_hr_manager'):
            return True
        return user.is_staged_approver()

    @api.depends_context('uid')
    @api.depends('user_id')
    def _compute_show_full_profile_details(self):
        full_access = self._user_has_full_employee_profile_access()
        uid = self.env.user
        for employee in self:
            employee.show_full_profile_details = (
                full_access or employee.user_id == uid
            )
