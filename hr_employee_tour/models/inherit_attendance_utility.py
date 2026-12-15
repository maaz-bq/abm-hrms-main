from odoo import models

import logging

_logger = logging.getLogger(__name__)

class InheritAttendanceUtility(models.TransientModel):
    _inherit = "attendance.utility"

    def isLateByInTime(self, check_in, currentDayDutyTime, policy_ids, late_days, employee):
        new_check_in = check_in

        start_of_day = currentDayDutyTime.startDutyTime.replace(hour=0, minute=0, second=0, microsecond=0)

        tour_domain = [
            ('state', '=', 'validate'),
            ('employee_id', '=', employee.id),
            ('span_of_tour', '=', 'short'),
            ('short_tour_time_from', '>=', start_of_day),
            ('short_tour_time_to', '<=', check_in),
        ]
        tour_id = self.env['hr.employee.tour'].search(tour_domain, limit=1)

        if tour_id:
            new_check_in = tour_id.short_tour_time_to

        late, late_days, lateMinutes = super().isLateByInTime(new_check_in, currentDayDutyTime, policy_ids, late_days, employee)

        return late, late_days, lateMinutes
