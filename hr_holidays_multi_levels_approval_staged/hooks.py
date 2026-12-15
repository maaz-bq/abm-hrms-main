# -*- coding: utf-8 -*-
"""Hooks for Holidays Multi Levels Approval — Staged."""

OFFICER_READ_DOMAIN = """[
            '|',
                ('employee_id.user_id', '=', user.id),
                ('employee_id.holidays_approvers.approver.user_id', '=', user.id),
        ]"""

OFFICER_UPDATE_DOMAIN = """[
            '|',
                '&',
                    ('employee_id.user_id', '=', user.id),
                    ('state', '!=', 'validate'),
                ('employee_id.holidays_approvers.approver.user_id', '=', user.id),
        ]"""


def _domain_equivalent(left, right):
    normalize = lambda text: (text or '').replace(' ', '').replace('\n', '')
    return normalize(left) == normalize(right)


def force_officer_allocation_rules(env):
    """Re-strip officer allocation create after core hr_holidays upgrades.

    Core ``hr_holidays`` ACL CSV restores ``perm_create`` on ``-u hr_holidays`` /
    ``-u all``. Call from post_init, migrations, and ``_register_hook`` so create
    stays staged approvers / Time Off Administrator only.
    """
    Access = env['ir.model.access'].sudo()
    Rule = env['ir.rule'].sudo()
    changed = False

    rule_mapping = {
        'hr_holidays.hr_leave_allocation_rule_officer_read': {
            'name': 'Allocations: officer read supervised + self',
            'domain_force': OFFICER_READ_DOMAIN,
            'perm_create': False,
        },
        'hr_holidays.hr_leave_allocation_rule_officer_update': {
            'name': 'Allocations: officer write supervised + self (no create)',
            'domain_force': OFFICER_UPDATE_DOMAIN,
            'perm_create': False,
        },
        'hr_holidays.hr_leave_allocation_rule_employee_update': {
            'perm_create': False,
        },
    }
    for xmlid, vals in rule_mapping.items():
        rule = env.ref(xmlid, raise_if_not_found=False)
        if not rule:
            continue
        write_vals = {}
        for key, value in vals.items():
            if key == 'domain_force':
                if not _domain_equivalent(rule.domain_force, value):
                    write_vals[key] = value
            elif rule[key] != value:
                write_vals[key] = value
        if write_vals:
            rule.write(write_vals)
            changed = True

    # Officers / employees may still read+write scoped records; create is approvers only.
    for xmlid in (
        'hr_holidays.access_hr_holidays_user_allocation',
        'hr_holidays.access_hr_holidays_employee_allocation',
        'hr_holidays.access_hr_leave_allocation_generate_multi_wizard',
    ):
        access = env.ref(xmlid, raise_if_not_found=False)
        if access and access.perm_create:
            access.write({'perm_create': False})
            changed = True

    if changed:
        Rule.clear_caches()
        Access.clear_caches()


def post_init_hook(env):
    force_officer_allocation_rules(env)
