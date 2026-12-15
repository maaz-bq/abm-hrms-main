# -*- coding: utf-8 -*-
"""Force Rostering menu groups to staged approvers / Attendance Administrator."""


def migrate(cr, version):
    from odoo import SUPERUSER_ID, api

    env = api.Environment(cr, SUPERUSER_ID, {})
    group_ids = [
        env.ref('hr_staged_approval.group_hr_approver').id,
        env.ref('hr_staged_approval.group_audit_approver').id,
        env.ref('hr_staged_approval.group_head_hr_approver').id,
        env.ref('hr_attendance.group_hr_attendance_manager').id,
    ]
    for xmlid in (
        'hr_rostering.main_menu_hr_shifting',
        'hr_rostering.menu_hr_shifting',
        'hr_rostering.menu_hr_shift_employee_batch',
        'hr_rostering.menu_hr_shift_employee',
        'hr_rostering.menu_hr_alter',
        'hr_rostering.menu_hr_my_alter',
        'hr_rostering.menu_hr_sh_alter',
        'hr_rostering.menu_hr_alter_shift_batch',
    ):
        menu = env.ref(xmlid, raise_if_not_found=False)
        if menu:
            menu.groups_id = [(6, 0, group_ids)]
