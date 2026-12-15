from datetime import timedelta

from odoo import api, models


class HrLeave(models.Model):
    _inherit = 'hr.leave'

    def _compute_date_from_to(self):
        super()._compute_date_from_to()
        for holiday in self:
            # Overnight calendars (e.g. 20:00–05:00) map hour_to onto the same
            # request date, so UTC date_from > date_to and SQL date_check2 fails.
            if holiday.date_from and holiday.date_to and holiday.date_from > holiday.date_to:
                holiday.date_to = holiday.date_to + timedelta(days=1)

    def _get_calendar_day_bounds(self, leave):
        """Return (start_date, end_date) for simple calendar-day counting."""
        # Prefer explicit request dates — they match what the user selected.
        if leave.request_date_from and leave.request_date_to:
            return leave.request_date_from, leave.request_date_to
        if leave.date_from and leave.date_to:
            return leave.date_from.date(), leave.date_to.date()
        return False, False

    def _get_hours_per_day(self, leave):
        calendar = leave.employee_id.resource_calendar_id
        if calendar and calendar.hours_per_day:
            return calendar.hours_per_day
        company_calendar = self.env.company.resource_calendar_id
        if company_calendar and company_calendar.hours_per_day:
            return company_calendar.hours_per_day
        return 8.0

    def _get_include_dayoff_duration(self, leave):
        start_date, end_date = self._get_calendar_day_bounds(leave)
        if not start_date or not end_date:
            return None

        days = (end_date - start_date).days + 1
        if days <= 0:
            return (0.0, 0.0)

        hours_per_day = self._get_hours_per_day(leave)
        hours = days * hours_per_day

        if leave.request_unit_half:
            days *= 0.5
            hours *= 0.5

        return (days, hours)

    def _uses_include_dayoff(self, leave):
        return bool(leave.holiday_status_id.include_dayoff)

    def _get_durations(self, check_leave_type=True, resource_calendar=None):
        """Simple calendar days when leave type has include_dayoff enabled."""
        dayoff_leaves = self.filtered(self._uses_include_dayoff)
        standard_leaves = self - dayoff_leaves

        result = {}
        for leave in dayoff_leaves:
            duration = self._get_include_dayoff_duration(leave)
            if duration is not None:
                result[leave.id] = duration

        if standard_leaves:
            result.update(
                super(HrLeave, standard_leaves)._get_durations(
                    check_leave_type=check_leave_type,
                    resource_calendar=resource_calendar,
                )
            )

        fallback_leaves = dayoff_leaves.filtered(lambda leave: leave.id not in result)
        if fallback_leaves:
            result.update(
                super(HrLeave, fallback_leaves)._get_durations(
                    check_leave_type=check_leave_type,
                    resource_calendar=resource_calendar,
                )
            )

        for leave in self:
            result.setdefault(leave.id, (0.0, 0.0))

        return result

    @api.onchange(
        'request_date_from',
        'request_date_to',
        'holiday_status_id',
        'request_unit_half',
    )
    def _onchange_include_dayoff_duration(self):
        for leave in self.filtered(self._uses_include_dayoff):
            duration = leave._get_include_dayoff_duration(leave)
            if duration is None:
                continue
            days, hours = duration
            leave.number_of_days = days
            leave.number_of_hours = hours

    @api.depends(
        'date_from',
        'date_to',
        'request_date_from',
        'request_date_to',
        'resource_calendar_id',
        'holiday_status_id.request_unit',
        'holiday_status_id.include_dayoff',
        'request_unit_half',
    )
    def _compute_duration(self):
        return super()._compute_duration()
