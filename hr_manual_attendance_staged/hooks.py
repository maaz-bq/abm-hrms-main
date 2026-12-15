# -*- coding: utf-8 -*-
"""Hooks for Manual Attendance — Staged Approval."""


def force_manual_attendance_access(env):
    """Tighten legacy OU-wide officer rules and strip officer tour ACL.

    Call from post_init, migrations, and ``_register_hook`` so ``-u all`` cannot
    restore tour access or OU-wide officer rules for supervisors.
    """
    Rule = env['ir.rule'].sudo()
    Access = env['ir.model.access'].sudo()
    changed = False

    # Legacy OU officer rules (may exist if old hr_manual_attendance security was loaded).
    for xmlid in (
        'hr_manual_attendance.hr_manual_attendance_batches_officer',
        'hr_manual_attendance.hr_manual_attendance_holidays_officer',
    ):
        rule = env.ref(xmlid, raise_if_not_found=False)
        if rule and rule.active:
            rule.active = False
            changed = True

    # Tour batches: officers (including supervisors) must not access; approvers
    # get dedicated ACLs. Approvers imply Officer, so officer ACL create/read
    # would otherwise keep the menu usable for them — keep manager ACL.
    officer_tour = env.ref(
        'hr_manual_attendance.access_hr_manual_attendance_batches_tour_user',
        raise_if_not_found=False,
    )
    if officer_tour and (
        officer_tour.perm_read
        or officer_tour.perm_write
        or officer_tour.perm_create
        or officer_tour.perm_unlink
    ):
        officer_tour.write({
            'perm_read': False,
            'perm_write': False,
            'perm_create': False,
            'perm_unlink': False,
        })
        changed = True

    if changed:
        Rule.clear_caches()
        Access.clear_caches()


def post_init_hook(env):
    force_manual_attendance_access(env)
