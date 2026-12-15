# -*- coding: utf-8 -*-
"""Force Time Off Reporting / Employees admin menus to staged-approver groups."""
import logging

_logger = logging.getLogger(__name__)

STAGED = (
    'hr_staged_approval.group_hr_approver',
    'hr_staged_approval.group_audit_approver',
    'hr_staged_approval.group_head_hr_approver',
)

MENU_GROUP_MAP = {
    'hr_holidays.menu_hr_holidays_report': (
        'hr_holidays.group_hr_holidays_manager',
    ) + STAGED,
    'hr.hr_menu_hr_reports': ('hr.group_hr_manager',) + STAGED,
    'hr.menu_hr_reporting_timesheet': ('hr.group_hr_manager',) + STAGED,
    'hr.menu_human_resources_configuration': ('hr.group_hr_manager',) + STAGED,
    'hr.menu_hr_department_kanban': ('hr.group_hr_manager',) + STAGED,
}


def migrate(cr, version):
    from odoo import api, SUPERUSER_ID

    env = api.Environment(cr, SUPERUSER_ID, {})
    for menu_xmlid, group_xmlids in MENU_GROUP_MAP.items():
        menu = env.ref(menu_xmlid, raise_if_not_found=False)
        if not menu:
            continue
        group_ids = []
        for gxmlid in group_xmlids:
            group = env.ref(gxmlid, raise_if_not_found=False)
            if group:
                group_ids.append(group.id)
        if group_ids:
            menu.groups_id = [(6, 0, group_ids)]
    _logger.info('Forced supervisor-restricted HR/Time Off menus to staged approvers')
