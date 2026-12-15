from odoo import fields, models


class HrLeaveType(models.Model):
    _inherit = 'hr.leave.type'

    include_dayoff = fields.Boolean(
        string='Include day-off',
        default=False,
        help="When enabled, duration is calculated as simple calendar days "
             "(end_date - start_date + 1) without considering weekends, "
             "holidays, or working calendars."
    )