# -*- coding: utf-8 -*-
"""Restrict non–Job Card attendance reports to staged approvers / Attendance Administrator."""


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
        'hr_attendance_report.main_menu_weekend_punch_report_wizard',
        'hr_attendance_report.main_menu_daily_absent_report_wizard',
        'hr_attendance_report.main_menu_missing_punch_report_wizard',
    ):
        menu = env.ref(xmlid, raise_if_not_found=False)
        if menu:
            menu.groups_id = [(6, 0, group_ids)]
