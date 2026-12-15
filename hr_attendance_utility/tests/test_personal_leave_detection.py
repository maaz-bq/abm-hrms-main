# -*- coding: utf-8 -*-
from datetime import date, datetime

from odoo.tests.common import TransactionCase, tagged


@tagged('post_install', '-at_install', 'abm_leave_fix')
class TestPersonalLeaveDetection(TransactionCase):
    """`attendance.utility.checkOnPersonalLeave` must decide leave days from the
    requested date range (`request_date_from`/`request_date_to`).

    The attendance summary builds leave day details, leave attendance lines and
    `number_of_days` from the request range, while this check used to read the
    UTC datetimes `date_from`/`date_to`. On leaves where the two diverge the
    check claimed extra (or missed) days, which produced duplicate attendance
    lines in the summary.
    """

    def setUp(self):
        super().setUp()
        self.utility = self.env['attendance.utility']
        self.company = self.env.company
        self.employee = self.env['hr.employee'].create({
            'name': 'Leave Fix Test Employee',
            'company_id': self.company.id,
        })
        self.leave_year = self._create_leave_year()
        self.paid_type = self._create_leave_type('Test Paid Day Leave')
        self.unpaid_type = self._create_leave_type('Test Unpaid Day Leave', unpaid=True)
        self.hourly_type = self._create_leave_type('Test Hourly Leave', request_unit='hour')

    # Helpers

    def _create_leave_year(self):
        """`hr_holiday_year` requires every leave to sit inside a holiday year."""
        range_type = self.env['date.range.type'].create({
            'name': 'Test Holiday Year Type',
            'holiday_year': True,
            'company_id': self.company.id,
        })
        return self.env['date.range'].create({
            'name': 'Test Holiday Year 2024',
            'date_start': '2024-01-01',
            'date_end': '2024-12-31',
            'type_id': range_type.id,
            'company_id': self.company.id,
        })

    def _create_leave_type(self, name, unpaid=False, request_unit='day'):
        return self.env['hr.leave.type'].create({
            'name': name,
            'company_id': self.company.id,
            'requires_allocation': 'no',
            'leave_validation_type': 'no_validation',
            'request_unit': request_unit,
            'unpaid': unpaid,
        })

    def _create_leave(self, leave_type, date_from, date_to, state='validate', employee=None):
        leave = self.env['hr.leave'].with_context(
            leave_skip_state_check=True,
            mail_notrack=True,
            tracking_disable=True,
        ).create({
            'name': 'Test Leave',
            'employee_id': (employee or self.employee).id,
            'holiday_status_id': leave_type.id,
            'leave_year_id': self.leave_year.id,
            'request_date_from': date_from,
            'request_date_to': date_to,
        })
        leave.sudo().write({'state': state})
        return leave

    def _force_utc_window(self, leave, date_from, date_to):
        """Overwrite the stored UTC datetimes without touching the request range.

        Done in SQL so the ORM does not recompute `date_from`/`date_to` back from
        the request dates; this reproduces the shape of the production records
        where the two ranges disagree.
        """
        self.env.cr.execute(
            "UPDATE hr_leave SET date_from = %s, date_to = %s WHERE id = %s",
            (date_from, date_to, leave.id),
        )
        leave.invalidate_recordset(['date_from', 'date_to'])

    def _check(self, day):
        return self.utility.checkOnPersonalLeave(self.employee, day)

    # Regression tests for the fix

    def test_utc_window_wider_than_request_does_not_leak_extra_days(self):
        """The bug: a UTC window spilling into the neighbouring days was counted.

        Those extra days also got a leave attendance line, duplicating the line
        already produced for the real attendance day.
        """
        leave = self._create_leave(self.paid_type, date(2024, 3, 11), date(2024, 3, 13))
        self._force_utc_window(
            leave,
            datetime(2024, 3, 10, 18, 0, 0),
            datetime(2024, 3, 14, 6, 0, 0),
        )

        self.assertFalse(self._check(date(2024, 3, 10)),
                         'Day before the requested range must not count as leave')
        self.assertFalse(self._check(date(2024, 3, 14)),
                         'Day after the requested range must not count as leave')
        for day in (date(2024, 3, 11), date(2024, 3, 12), date(2024, 3, 13)):
            self.assertTrue(self._check(day), '%s is inside the requested range' % day)

    def test_utc_window_narrower_than_request_still_covers_requested_days(self):
        """Mirror case: the UTC window ends early, the requested day still counts."""
        leave = self._create_leave(self.paid_type, date(2024, 4, 1), date(2024, 4, 2))
        self._force_utc_window(
            leave,
            datetime(2024, 4, 1, 4, 0, 0),
            datetime(2024, 4, 1, 12, 0, 0),
        )

        self.assertTrue(self._check(date(2024, 4, 1)))
        self.assertTrue(self._check(date(2024, 4, 2)),
                        'Requested day must count even though the UTC window ended earlier')

    def test_leave_day_count_matches_summary_range(self):
        """The number of days the check reports equals the requested duration.

        This is the invariant the summary relies on: leave day details are built
        from the request range, so the per-day check has to agree with it.
        """
        leave = self._create_leave(self.paid_type, date(2024, 5, 6), date(2024, 5, 8))
        self._force_utc_window(
            leave,
            datetime(2024, 5, 5, 20, 0, 0),
            datetime(2024, 5, 9, 3, 0, 0),
        )

        scanned = [date(2024, 5, d) for d in range(4, 12)]
        counted = [day for day in scanned if self._check(day)]
        self.assertEqual(counted, [date(2024, 5, 6), date(2024, 5, 7), date(2024, 5, 8)])

    # Behaviour that must not regress

    def test_plain_single_day_leave(self):
        self._create_leave(self.paid_type, date(2024, 3, 11), date(2024, 3, 11))

        self.assertTrue(self._check(date(2024, 3, 11)))
        self.assertFalse(self._check(date(2024, 3, 10)))
        self.assertFalse(self._check(date(2024, 3, 12)))

    def test_datetime_argument_is_accepted(self):
        """Callers pass either a `date` or a `datetime` cursor for the day."""
        self._create_leave(self.paid_type, date(2024, 3, 11), date(2024, 3, 11))

        self.assertTrue(self._check(datetime(2024, 3, 11, 9, 30, 0)))
        self.assertFalse(self._check(datetime(2024, 3, 12, 9, 30, 0)))

    def test_unpaid_leave_is_not_personal_leave(self):
        self._create_leave(self.unpaid_type, date(2024, 3, 11), date(2024, 3, 11))

        self.assertFalse(self._check(date(2024, 3, 11)))

    def test_hourly_leave_is_not_personal_leave(self):
        self._create_leave(self.hourly_type, date(2024, 3, 11), date(2024, 3, 11))

        self.assertFalse(self._check(date(2024, 3, 11)))

    def test_draft_and_confirmed_leaves_are_ignored(self):
        # Non-overlapping dates: `hr_holiday_year` rejects two leaves on one day.
        self._create_leave(self.paid_type, date(2024, 3, 11), date(2024, 3, 11), state='draft')
        self._create_leave(self.paid_type, date(2024, 3, 13), date(2024, 3, 13), state='confirm')

        self.assertFalse(self._check(date(2024, 3, 11)), 'Draft leave must not count')
        self.assertFalse(self._check(date(2024, 3, 13)), 'Confirmed leave must not count')

    def test_first_approval_state_counts(self):
        self._create_leave(self.paid_type, date(2024, 3, 11), date(2024, 3, 11), state='validate1')

        self.assertTrue(self._check(date(2024, 3, 11)))

    def test_other_employees_leave_is_ignored(self):
        other = self.env['hr.employee'].create({
            'name': 'Other Test Employee',
            'company_id': self.company.id,
        })
        self._create_leave(self.paid_type, date(2024, 3, 11), date(2024, 3, 11), employee=other)

        self.assertFalse(self._check(date(2024, 3, 11)))
