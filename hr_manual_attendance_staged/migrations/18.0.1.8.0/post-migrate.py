# -*- coding: utf-8 -*-
"""Tighten supervised batches scope; tour menu/ACL for staged approvers only."""

import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    from odoo import SUPERUSER_ID, api

    env = api.Environment(cr, SUPERUSER_ID, {})
    from odoo.addons.hr_manual_attendance_staged.hooks import (
        force_manual_attendance_access,
    )
    force_manual_attendance_access(env)

    # Force Tour menu groups (menu groups can stick across upgrades).
    menu = env.ref(
        'hr_manual_attendance.menu_hr_manual_attendance_batches_tour',
        raise_if_not_found=False,
    )
    if menu:
        menu.groups_id = [
            env.ref('hr_attendance.group_hr_attendance_manager').id,
            env.ref('hr_staged_approval.group_hr_approver').id,
            env.ref('hr_staged_approval.group_audit_approver').id,
            env.ref('hr_staged_approval.group_head_hr_approver').id,
        ]

    _logger.info(
        'hr_manual_attendance_staged: supervised batches = Holidays Approvers '
        'only; tour attendance restricted to staged approvers / administrator'
    )
