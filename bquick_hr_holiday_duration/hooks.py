from odoo import SUPERUSER_ID, api


def _enable_include_dayoff_on_casual_types(env):
    """Turn on calendar-day counting for casual leave types (WBL legacy behaviour)."""
    leave_types = env['hr.leave.type'].search([
        ('request_unit', '=', 'day'),
        ('name', 'ilike', 'casual'),
    ])
    if not leave_types:
        return

    to_enable = leave_types.filtered(lambda lt: not lt.include_dayoff)
    if to_enable:
        to_enable.write({'include_dayoff': True})

    open_leaves = env['hr.leave'].search([
        ('holiday_status_id', 'in', leave_types.ids),
        ('state', 'in', ('draft', 'confirm', 'validate1')),
    ])
    if open_leaves:
        open_leaves._compute_duration()


def post_init_hook(env):
    _enable_include_dayoff_on_casual_types(env)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    _enable_include_dayoff_on_casual_types(env)
