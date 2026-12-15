# -*- coding: utf-8 -*-
"""Force Employee Tour menu to staged approvers / Attendance Administrator."""


def migrate(cr, version):
    from odoo import SUPERUSER_ID, api

    env = api.Environment(cr, SUPERUSER_ID, {})
    menu = env.ref('hr_employee_tour.menu_hr_employee_tour', raise_if_not_found=False)
    if not menu:
        return
    menu.groups_id = [(6, 0, [
        env.ref('hr_staged_approval.group_hr_approver').id,
        env.ref('hr_staged_approval.group_audit_approver').id,
        env.ref('hr_staged_approval.group_head_hr_approver').id,
        env.ref('hr_attendance.group_hr_attendance_manager').id,
    ])]
