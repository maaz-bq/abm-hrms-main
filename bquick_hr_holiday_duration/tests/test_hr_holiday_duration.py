from datetime import date

from odoo.tests.common import TransactionCase

from odoo.addons.base.tests.common import DISABLED_MAIL_CONTEXT


class TestHrHolidayDuration(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, **DISABLED_MAIL_CONTEXT))
        cls.calendar = cls.env['resource.calendar'].create({
            'name': 'Test Calendar',
            'hours_per_day': 8.0,
            'attendance_ids': [
                (0, 0, {
                    'name': 'Mon-Fri',
                    'dayofweek': str(day),
                    'hour_from': 8,
                    'hour_to': 17,
                })
                for day in range(5)
            ],
        })
        cls.employee = cls.env['hr.employee'].create({
            'name': 'Duration Tester',
            'resource_calendar_id': cls.calendar.id,
        })
        cls.leave_type_casual = cls.env['hr.leave.type'].create({
            'name': 'Casual Leave-WBL',
            'requires_allocation': 'no',
            'request_unit': 'day',
            'include_dayoff': True,
        })
        cls.leave_type_standard = cls.env['hr.leave.type'].create({
            'name': 'Working Leave',
            'requires_allocation': 'no',
            'request_unit': 'day',
            'include_dayoff': False,
        })

    def _create_leave(self, leave_type, date_from, date_to):
        return self.env['hr.leave'].create({
            'name': 'Test leave',
            'employee_id': self.employee.id,
            'holiday_status_id': leave_type.id,
            'request_date_from': date_from,
            'request_date_to': date_to,
        })

    def test_include_dayoff_counts_calendar_days_including_weekend(self):
        leave = self._create_leave(
            self.leave_type_casual,
            date(2026, 8, 6),
            date(2026, 8, 8),
        )
        self.assertEqual(leave.number_of_days, 3.0)
        self.assertEqual(leave.number_of_hours, 24.0)

    def test_include_dayoff_uses_request_dates_when_needed(self):
        leave = self.env['hr.leave'].new({
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_casual.id,
            'request_date_from': date(2026, 8, 6),
            'request_date_to': date(2026, 8, 8),
        })
        days, hours = leave._get_include_dayoff_duration(leave)
        self.assertEqual(days, 3.0)
        self.assertEqual(hours, 24.0)

    def test_migration_hook_enables_casual_leave_types(self):
        leave_type = self.env['hr.leave.type'].create({
            'name': 'Casual Leave Test',
            'requires_allocation': 'no',
            'request_unit': 'day',
            'include_dayoff': False,
        })
        from odoo.addons.bquick_hr_holiday_duration.hooks import (
            _enable_include_dayoff_on_casual_types,
        )
        _enable_include_dayoff_on_casual_types(self.env)
        self.assertTrue(leave_type.include_dayoff)

    def test_standard_leave_still_uses_core_duration(self):
        leave = self._create_leave(
            self.leave_type_standard,
            date(2026, 8, 6),
            date(2026, 8, 8),
        )
        # Thu + Fri working days; Saturday excluded by standard calendar logic.
        self.assertEqual(leave.number_of_days, 2.0)
