# -*- coding: utf-8 -*-
from odoo import models

# Employees app menus that supervisors (Time Off Officer → hr.group_hr_user) must
# not see; staged approvers and HR managers keep them.
_EMPLOYEE_APP_MENUS_APPROVER_ONLY = (
    'hr.hr_menu_hr_reports',
    'hr.menu_hr_reporting_timesheet',
    'hr.menu_human_resources_configuration',
    'hr.menu_hr_department_kanban',
)


class IrUiMenu(models.Model):
    _inherit = 'ir.ui.menu'

    def _user_is_staged_or_hr_manager(self):
        user = self.env.user
        if user.has_group('hr.group_hr_manager'):
            return True
        return user.is_staged_approver()

    def _load_menus_blacklist(self):
        res = super()._load_menus_blacklist()
        if self._user_is_staged_or_hr_manager():
            return res
        # Time Off Officer implies hr.group_hr_user — hide HR admin menus.
        if self.env.user.has_group('hr.group_hr_user'):
            for xmlid in _EMPLOYEE_APP_MENUS_APPROVER_ONLY:
                menu = self.env.ref(xmlid, raise_if_not_found=False)
                if menu:
                    res.append(menu.id)
        return res
