import logging
from odoo import models, fields, api, exceptions, _
from datetime import timedelta, datetime

_logger = logging.getLogger(__name__)


class UserAttendance(models.Model):
    _name = 'user.attendance'
    _description = 'User Attendance'
    _order = 'timestamp DESC, user_id, status, attendance_state_id, device_id'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    device_id = fields.Many2one('attendance.device', string='Attendance Device', required=True, ondelete='restrict', index=True)
    user_id = fields.Many2one('attendance.device.user', string='Device User', ondelete='cascade', index=True)
    user_id_of_device = fields.Char(string='User ID of Device', required=True, help="The user ID from the device.")
    timestamp = fields.Datetime(string='Timestamp', required=True, index=True)
    status = fields.Integer(string='Device Attendance State',
                            help='The state which is the unique number stored in the device to'
                            ' indicate type of attendance (e.g. 0: Checkin, 1: Checkout, etc)')
    attendance_state_id = fields.Many2one('attendance.state', string='Attendance State',
                                          help='This technical field is to map the attendance'
                                          ' status stored in the device and the attendance status in Odoo', index=True)
    activity_id = fields.Many2one('attendance.activity', related='attendance_state_id.activity_id', store=True, index=True)
    hr_attendance_id = fields.Many2one('hr.attendance', string='HR Attendance', ondelete='set null',
                                       help='The technical field to link Device Attendance Data with Odoo\' Attendance Data', index=True)

    type = fields.Selection(string='Activity Type', related='attendance_state_id.type', store=True)
    employee_id = fields.Many2one('hr.employee', string='Employee', related='user_id.employee_id', store=True, index=True)
    valid = fields.Boolean(string='Valid Attendance', index=True, readonly=True, default=False,
                           help="This field is to indicate if this attendance record is valid for HR Attendance Synchronization."
                           " E.g. The Attendances with Check out prior to Check in or the Attendances for users without employee"
                           " mapped will not be valid.")
    
    attendance_type = fields.Selection([('1', 'Finger'),
                                        ('15', 'Face'),
                                        ('2', 'Type_2'),
                                        ('3', 'Password'),
                                        ('4', 'Card'),
                                        ('20', 'Manual'),
                                        ('21', 'SMS'),
                                        ('22', 'App')], string='Category', default='1')
    
    attendance_action = fields.Selection([
        ('check_in', 'Check In'),
        ('check_out', 'Check Out')
    ], string='Attendance Action', index=True,
        help='Determined based on device attendance mode. Indicates whether this record represents a check-in or check-out action.')
    
    process_flag = fields.Boolean(string='Process Flag', default = False)

    serialnumber = fields.Char(string='Serial Number', readonly=True, help="The serial number of the device.")
    
    _sql_constraints = [
        ('unique_user_id_device_id_timestamp',
         'UNIQUE(user_id, device_id, timestamp)',
         "The Timestamp and User must be unique per Device"),
    ]

    def _update_valid(self):
        for r in self:
            r.valid = True

    def _attendance_local_datetime(self):
        """Device/Odoo UTC timestamp → Bangladesh local naive datetime (+6h)."""
        self.ensure_one()
        return self.timestamp + timedelta(hours=6)

    def _local_to_stored_datetime(self, local_dt):
        """Bangladesh local naive → stored/UTC-naive datetime (−6h)."""
        return local_dt - timedelta(hours=6)

    def _duty_windows_from_duty_time(self, duty_time, duty_date_override=None):
        """Build check-in / check-out windows around a DutyTime object.

        Check-in window is intentionally tighter than check-out so early punches
        (e.g. 17:03 when night starts at 20:00) are not treated as night-in and
        do not steal the next morning's day-shift check-in.

        duty_date_override: when inheriting a previous day's clock times onto an
        off day, set attendance/duty date to the punch calendar day.
        """
        if not duty_time:
            return False
        duty_start = duty_time.startDutyTime
        duty_end = duty_time.endDutyTime
        # grace on DutyTime is minutes (utility stores graceTime * 60)
        grace_hours = 1.5
        if getattr(duty_time, 'graceTime', None):
            try:
                grace_hours = max(float(duty_time.graceTime) / 60.0, 0.5)
            except (TypeError, ValueError):
                grace_hours = 1.5
        duty_date = duty_date_override or duty_start.date()
        return {
            'duty_start': duty_start,
            'duty_end': duty_end,
            'duty_date': duty_date,
            # In: from 2h before start through grace after start (not ±4.5h)
            'start_window_start': duty_start - timedelta(hours=2),
            'start_window_end': duty_start + timedelta(hours=grace_hours),
            # Out: allow late outs (morning after night, or evening after day)
            'end_window_start': duty_end - timedelta(hours=3),
            'end_window_end': duty_end + timedelta(hours=5),
            'is_overnight': duty_end.date() > duty_start.date(),
            'inherited': bool(duty_date_override),
        }

    def _get_duty_time_for_date(self, attendance_date):
        """Return DutyTime for employee on attendance_date, or False."""
        self.ensure_one()
        if not self.employee_id:
            return False
        attendance_utility = self.env['attendance.utility'].sudo()
        attendance_date_dt = attendance_utility.getDateTimeFromDate(attendance_date)
        duty_time_map = attendance_utility.getDutyTimeByEmployeeId(
            self.employee_id.id,
            attendance_date_dt,
            attendance_date_dt,
        )
        return duty_time_map.get(attendance_date.strftime('%Y.%m.%d')) or False

    def _find_previous_scheduled_duty_time(self, from_date, max_lookback=7):
        """Walk backward to find the last date that has a roster duty."""
        for days_back in range(1, max_lookback + 1):
            candidate = from_date - timedelta(days=days_back)
            duty = self._get_duty_time_for_date(candidate)
            if duty:
                return candidate, duty
        return False, False

    def _rebase_duty_time_onto_date(self, source_duty, target_date):
        """Apply previous day's start/end clock times onto target_date (off-day work)."""
        if not source_duty:
            return False
        start_src = source_duty.startDutyTime
        end_src = source_duty.endDutyTime
        start_hours = start_src.hour + start_src.minute / 60.0 + start_src.second / 3600.0
        end_hours = end_src.hour + end_src.minute / 60.0 + end_src.second / 3600.0
        base = datetime.combine(target_date, datetime.min.time())
        start_duty = base + timedelta(hours=start_hours)
        if start_hours >= end_hours:
            # Overnight pattern: end next calendar morning
            end_duty = base + timedelta(days=1, hours=end_hours)
        else:
            end_duty = base + timedelta(hours=end_hours)
        # Rebuild DutyTime; graceTime on source is already minutes (*60 in ctor)
        grace_hours = 1.5
        if getattr(source_duty, 'graceTime', None):
            try:
                grace_hours = max(float(source_duty.graceTime) / 60.0, 0.5)
            except (TypeError, ValueError):
                grace_hours = 1.5
        from odoo.addons.hr_attendance_utility.models import utility_class as uc
        return uc.DutyTime(
            start_duty,
            end_duty,
            False,
            0,
            0,
            grace_hours,
            getattr(source_duty, 'daily_break_hours', None),
        )

    def _get_duty_windows_for_date(self, attendance_date, allow_inherit=False):
        """
        Duty windows for attendance_date.
        If allow_inherit and the day has no roster line (e.g. Wednesday off),
        reuse the previous scheduled day's clock times on this date so punches
        still create hr.attendance rows.
        """
        duty = self._get_duty_time_for_date(attendance_date)
        if duty:
            return self._duty_windows_from_duty_time(duty)
        if not allow_inherit:
            return False
        _prev_date, prev_duty = self._find_previous_scheduled_duty_time(attendance_date)
        if not prev_duty:
            return False
        synthetic = self._rebase_duty_time_onto_date(prev_duty, attendance_date)
        return self._duty_windows_from_duty_time(
            synthetic, duty_date_override=attendance_date
        )

    def _find_hr_attendance_for_duty_date(self, duty_date):
        """Find hr.attendance for employee on a duty date (by attendance_date or check_in day)."""
        self.ensure_one()
        HrAttendance = self.env['hr.attendance'].sudo()
        domain_date = [
            ('employee_id', '=', self.employee_id.id),
            ('attendance_date', '=', duty_date),
        ]
        record = HrAttendance.search(domain_date, order='check_in asc', limit=1)
        if record:
            return record
        # check_in stored UTC-naive: local day [00:00, 24:00) → stored −6h
        day_start_local = datetime.combine(duty_date, datetime.min.time())
        day_end_local = day_start_local + timedelta(days=1)
        return HrAttendance.search([
            ('employee_id', '=', self.employee_id.id),
            ('check_in', '>=', fields.Datetime.to_string(
                self._local_to_stored_datetime(day_start_local))),
            ('check_in', '<', fields.Datetime.to_string(
                self._local_to_stored_datetime(day_end_local))),
        ], order='check_in asc', limit=1)

    def _is_open_hr_attendance(self, attendance):
        """True when record has no real checkout yet."""
        if not attendance:
            return False
        return not attendance.check_out or attendance.check_out == attendance.check_in

    def _find_day_hr_attendance(self, duty_date):
        """Day-shift row for duty_date (attendance_date only — avoids overnight rows)."""
        self.ensure_one()
        return self.env['hr.attendance'].sudo().search([
            ('employee_id', '=', self.employee_id.id),
            ('attendance_date', '=', duty_date),
        ], order='check_in asc', limit=1)

    def _is_overnight_hr_attendance(self, hr_att):
        """True when hr.attendance row represents a night shift (not a day open)."""
        if not hr_att or not hr_att.check_in:
            return False
        local_in = hr_att.check_in + timedelta(hours=6)
        if local_in.hour >= 18:
            return True
        if hr_att.check_out:
            local_out = hr_att.check_out + timedelta(hours=6)
            if local_out.date() > local_in.date():
                return True
            span_h = (hr_att.check_out - hr_att.check_in).total_seconds() / 3600.0
            if span_h >= 8 and local_in.hour >= 18:
                return True
        return False

    def _get_day_duty_windows_for_date(self, attendance_date):
        """Duty windows only when roster line is a day shift (not overnight)."""
        win = self._get_duty_windows_for_date(attendance_date, allow_inherit=False)
        if win and not win.get('is_overnight'):
            return win
        return False

    def _max_roaster_span_hours(self):
        """Refuse check-out attach if span exceeds this (blocks multi-day orphans)."""
        return 18.0

    def _max_overnight_end_span_hours(self):
        """Allow longer span when closing overnight in the roster end window."""
        return 36.0

    def _punch_in_prev_overnight_end_window(self):
        local_dt = self._attendance_local_datetime()
        for days_back in range(1, 4):
            candidate_date = local_dt.date() - timedelta(days=days_back)
            prev_win = self._get_duty_windows_for_date(candidate_date, allow_inherit=True)
            if (
                prev_win
                and prev_win.get('is_overnight')
                and self._punch_in_window(
                    local_dt, prev_win['end_window_start'], prev_win['end_window_end']
                )
            ):
                return True
        return False

    def _is_late_overnight_checkout_candidate(self):
        """Morning punch that may close a prior night even after a missed day."""
        hour = self._attendance_local_datetime().hour
        return 4 <= hour <= 11

    def _effective_max_checkout_span_hours(self):
        if self._punch_in_prev_overnight_end_window():
            return self._max_overnight_end_span_hours()
        return self._max_roaster_span_hours()

    def _effective_late_overnight_span_hours(self):
        """Missed morning after overnight — only for closing real night rows."""
        return self._max_overnight_end_span_hours()

    def _punch_in_window(self, local_dt, window_start, window_end):
        return window_start <= local_dt <= window_end

    def _find_open_overnight_hr_attendance(self, duty_date=None, max_span=None):
        """
        Find an open overnight hr.attendance that this punch can close.
        Never returns day-shift open rows (blocks 17:21 → next-morning false pairs).
        """
        self.ensure_one()
        if max_span is None:
            max_span = self._effective_max_checkout_span_hours()
        if duty_date:
            hr_att = self._find_hr_attendance_for_duty_date(duty_date)
            if (
                self._is_open_hr_attendance(hr_att)
                and self._is_overnight_hr_attendance(hr_att)
                and hr_att.check_in < self.timestamp
            ):
                span_h = (self.timestamp - hr_att.check_in).total_seconds() / 3600.0
                if span_h <= max_span:
                    return hr_att

        min_check_in = self.timestamp - timedelta(hours=max_span)
        candidates = self.env['hr.attendance'].sudo().search([
            ('employee_id', '=', self.employee_id.id),
            ('check_in', '<', self.timestamp),
            ('check_in', '>=', min_check_in),
        ], order='check_in desc')
        for hr_att in candidates:
            if (
                self._is_open_hr_attendance(hr_att)
                and self._is_overnight_hr_attendance(hr_att)
            ):
                return hr_att
        return self.env['hr.attendance']

    def _attach_forward_checkout_from_punches(self, hr_attendance, duty_win):
        """
        After night check-in, attach the earliest punch in the duty end window
        as check-out. Heals mornings that were already process_flag=True from a
        prior bad map and would otherwise leave the night row open.
        """
        self.ensure_one()
        if not hr_attendance or not duty_win or not duty_win.get('is_overnight'):
            return hr_attendance
        if not self._is_open_hr_attendance(hr_attendance):
            return hr_attendance

        win_start = self._local_to_stored_datetime(duty_win['end_window_start'])
        win_end = self._local_to_stored_datetime(duty_win['end_window_end'])
        # Match by employee_id and/or device user id — morning punch may not
        # have employee_id yet when night-in is processed earlier in the same cron.
        punch_domain = [
            ('timestamp', '>', hr_attendance.check_in),
            ('timestamp', '>=', win_start),
            ('timestamp', '<=', win_end),
            '|',
            ('employee_id', '=', self.employee_id.id),
            ('user_id_of_device', '=', self.user_id_of_device),
        ]
        punches = self.env['user.attendance'].sudo().search(
            punch_domain, order='timestamp asc', limit=5
        )
        for punch in punches:
            local = punch.timestamp + timedelta(hours=6)
            if not self._punch_in_window(
                local, duty_win['end_window_start'], duty_win['end_window_end']
            ):
                continue
            span_h = (punch.timestamp - hr_attendance.check_in).total_seconds() / 3600.0
            max_span = self._max_overnight_end_span_hours()
            if span_h <= 0 or span_h > max_span:
                continue
            try:
                hr_attendance.write({
                    'check_out': punch.timestamp,
                    'out_mode': 'device',
                    'checkout_device_id': punch.device_id.id if punch.device_id else False,
                })
                punch.write({
                    'hr_attendance_id': hr_attendance.id,
                    'attendance_action': 'check_out',
                    'process_flag': True,
                })
                # Transition morning: also seed next day's day check-in if needed
                punch._seed_day_checkin_after_overnight_out(
                    hr_attendance=hr_attendance,
                    employee=self.employee_id,
                )
                return hr_attendance
            except exceptions.ValidationError as e:
                _logger.error(
                    "Forward overnight checkout attach failed for punch %s: %s",
                    punch.timestamp,
                    e,
                )
                return hr_attendance
        return hr_attendance

    def _seed_day_checkin_after_overnight_out(self, hr_attendance=None, employee=None):
        """
        When a morning punch closes overnight duty and also sits in today's
        day-shift start window, create today's check-in so evening punches can
        check out (e.g. night→day week flip on Aug 9).

        Callers may pass hr_attendance / employee because:
        - create_or_update seeds before linking hr_attendance_id on self
        - forward-attach runs on future punches before cron sets employee_id
        """
        self.ensure_one()
        hr = hr_attendance or self.hr_attendance_id
        emp = employee or self.employee_id or (hr.employee_id if hr else False)
        if not emp:
            return self.env['hr.attendance']
        local_dt = self.timestamp + timedelta(hours=6)
        punch_date = local_dt.date()
        if not (4 <= local_dt.hour <= 11):
            return self.env['hr.attendance']
        if not hr or not hr.check_in:
            return self.env['hr.attendance']
        if not self._is_overnight_hr_attendance(hr):
            return self.env['hr.attendance']
        span_h = (self.timestamp - hr.check_in).total_seconds() / 3600.0
        if span_h < 8:
            return self.env['hr.attendance']
        # Duty lookup needs employee_id; forward-attached mornings may lack it
        lookup = self if self.employee_id else self.env['user.attendance'].sudo().search([
            ('employee_id', '=', emp.id),
        ], limit=1)
        today_win = lookup._get_day_duty_windows_for_date(punch_date) if lookup else False
        if not today_win:
            return self.env['hr.attendance']
        if not self._punch_in_window(
            local_dt, today_win['start_window_start'], today_win['start_window_end']
        ):
            return self.env['hr.attendance']
        existing = self.env['hr.attendance'].sudo().search([
            ('employee_id', '=', emp.id),
            ('attendance_date', '=', today_win['duty_date']),
        ], order='check_in asc', limit=1)
        if existing:
            return existing
        day_att = self.env['hr.attendance'].sudo().create({
            'employee_id': emp.id,
            'attendance_date': today_win['duty_date'],
            'check_in': self.timestamp,
            'in_mode': 'device',
            'out_mode': 'device',
            'checkin_device_id': self.device_id.id if self.device_id else False,
        })
        _logger.info(
            "Seeded day check-in %s for employee %s from overnight-out punch %s",
            day_att.id,
            emp.id,
            self.timestamp,
        )
        return day_att

    def _ensure_day_checkin_from_morning_punch(self, duty_date):
        """
        Evening punch with no day row yet: reuse this morning's overnight-out
        punch as day check-in (Sihab Aug 9, Najmul Aug 10).
        """
        self.ensure_one()
        existing = self._find_day_hr_attendance(duty_date)
        if existing:
            return existing
        day_win = self._get_day_duty_windows_for_date(duty_date)
        if not day_win:
            return self.env['hr.attendance']
        win_start = self._local_to_stored_datetime(day_win['start_window_start'])
        win_end = self._local_to_stored_datetime(day_win['end_window_end'])
        punches = self.env['user.attendance'].sudo().search([
            ('timestamp', '>=', win_start),
            ('timestamp', '<=', win_end),
            '|',
            ('employee_id', '=', self.employee_id.id),
            ('user_id_of_device', '=', self.user_id_of_device),
        ], order='timestamp asc', limit=5)
        for punch in punches:
            local = punch.timestamp + timedelta(hours=6)
            if not self._punch_in_window(
                local, day_win['start_window_start'], day_win['start_window_end']
            ):
                continue
            if punch.attendance_action != 'check_out' or not punch.hr_attendance_id:
                continue
            span_h = (
                punch.timestamp - punch.hr_attendance_id.check_in
            ).total_seconds() / 3600.0
            if span_h < 8:
                continue
            seeded = punch._seed_day_checkin_after_overnight_out(
                employee=self.employee_id,
            )
            if seeded:
                return seeded
        return self.env['hr.attendance']

    def _resolve_roaster_action(self):
        """
        Resolve check_in / check_out for Roaster mode, including overnight shifts.

        Priority:
        1. Punch in previous overnight duty's end window + open attendance that day
           → check_out of THAT duty day only
           (prev day may be roster off with inherited overnight hours)
        2. Punch in today's start window → check_in for today
           (today may inherit previous day's hours if roster off-day)
        3. Punch in today's end window → check_out for THAT duty day only;
           if no row yet, check_in so the punch still appears (e.g. evening-only day)
        4. Off-day / leftover punch: if an open attendance exists for inherited
           or previous duty and punch is after check_in within max span → check_out;
           else check_in on effective duty date so the punch still appears.
        """
        self.ensure_one()
        if not self.employee_id:
            return False, None, None

        local_dt = self._attendance_local_datetime()
        punch_date = local_dt.date()
        prev_date = punch_date - timedelta(days=1)

        # Inherit on both sides: Wed-off night work still gets morning outs next day
        today_win = self._get_duty_windows_for_date(punch_date, allow_inherit=True)
        prev_win = self._get_duty_windows_for_date(prev_date, allow_inherit=True)

        in_prev_end = bool(
            prev_win
            and prev_win['is_overnight']
            and self._punch_in_window(
                local_dt, prev_win['end_window_start'], prev_win['end_window_end']
            )
        )
        in_today_start = bool(
            today_win
            and self._punch_in_window(
                local_dt, today_win['start_window_start'], today_win['start_window_end']
            )
        )
        in_today_end = bool(
            today_win
            and self._punch_in_window(
                local_dt, today_win['end_window_start'], today_win['end_window_end']
            )
        )
        real_win = self._get_duty_windows_for_date(punch_date, allow_inherit=False)
        real_day_win = self._get_day_duty_windows_for_date(punch_date)
        if real_day_win:
            in_real_day_end = self._punch_in_window(
                local_dt,
                real_day_win['end_window_start'],
                real_day_win['end_window_end'],
            )
            in_real_day_start = self._punch_in_window(
                local_dt,
                real_day_win['start_window_start'],
                real_day_win['start_window_end'],
            )
        else:
            in_real_day_end = False
            in_real_day_start = False

        # Night→day transition: real day roster overrides inherited night start
        if (
            in_today_start
            and real_day_win
            and today_win
            and today_win.get('is_overnight')
            and in_real_day_end
        ):
            in_today_start = False
            in_today_end = True
        elif in_today_start and real_day_win and not in_real_day_start:
            in_today_start = False


        # 1) Overnight checkout when that duty day has an open check-in
        if in_prev_end:
            prev_open = self._find_open_overnight_hr_attendance(prev_win['duty_date'])
            if prev_open:
                duty_date = (
                    prev_open.attendance_date
                    or prev_win['duty_date']
                )
                return 'check_out', prev_open, duty_date

        # 1b) Missed morning after overnight (e.g. Aug 4 night closed Aug 6 07:38)
        if self._is_late_overnight_checkout_candidate():
            late_open = self._find_open_overnight_hr_attendance(
                max_span=self._effective_late_overnight_span_hours(),
            )
            if late_open:
                duty_date = late_open.attendance_date or (
                    self._attendance_local_datetime().date() - timedelta(days=1)
                )
                return 'check_out', late_open, duty_date

        # 2) Today's check-in (roster day or off-day inheriting previous schedule)
        if in_today_start:
            # Morning still belongs to overnight checkout if a night row is open
            if in_prev_end and prev_win and prev_win.get('is_overnight'):
                open_night = self._find_open_overnight_hr_attendance(
                    prev_win['duty_date'],
                    max_span=self._effective_late_overnight_span_hours(),
                )
                if open_night:
                    duty_date = open_night.attendance_date or prev_win['duty_date']
                    return 'check_out', open_night, duty_date
            hr_att = self._find_hr_attendance_for_duty_date(today_win['duty_date'])
            if hr_att and not self._is_open_hr_attendance(hr_att):
                if hr_att.check_in <= self.timestamp:
                    return False, None, None
            return (
                'check_in',
                hr_att if self._is_open_hr_attendance(hr_att) else None,
                today_win['duty_date'],
            )

        # 3) Today's check-out / first punch in end window
        if in_today_end or in_real_day_end:
            duty_date = (
                (real_day_win or today_win)['duty_date']
            )
            hr_att = self._find_day_hr_attendance(duty_date)
            if not hr_att:
                hr_att = self._ensure_day_checkin_from_morning_punch(duty_date)
            if (
                self._is_open_hr_attendance(hr_att)
                and hr_att.check_in < self.timestamp
            ):
                return 'check_out', hr_att, duty_date
            if not hr_att:
                return 'check_in', None, duty_date
            return False, None, None

        # 4) Punch exists outside tight in-window — still record when we have a schedule
        #    (especially off-days inheriting previous day's hours).
        if today_win:
            hr_att = self._find_hr_attendance_for_duty_date(today_win['duty_date'])
            if (
                self._is_open_hr_attendance(hr_att)
                and self._is_overnight_hr_attendance(hr_att)
                and hr_att.check_in < self.timestamp
            ):
                span_h = (self.timestamp - hr_att.check_in).total_seconds() / 3600.0
                max_span = (
                    self._effective_late_overnight_span_hours()
                    if self._is_late_overnight_checkout_candidate()
                    else self._effective_max_checkout_span_hours()
                )
                if span_h <= max_span:
                    return 'check_out', hr_att, today_win['duty_date']
            # Force check-in only for inherited off-day, or punches between start and end
            # of the effective duty (not before start−2h — keeps 17:03 out of night-in).
            between_duty = (
                local_dt >= today_win['start_window_start']
                and local_dt <= today_win['end_window_end']
            )
            if today_win.get('inherited') or between_duty:
                if self._is_open_hr_attendance(hr_att):
                    return False, None, None
                if hr_att and not self._is_open_hr_attendance(hr_att):
                    return False, None, None
                return 'check_in', None, today_win['duty_date']

        return False, None, None

    def _create_or_update_hr_attendance(self, current_hr_attendance=None, duty_date=None):
        """
        Creates or updates hr.attendance record based on the attendance_action.
        - If attendance_action == 'check_in': create/update with check_in populated.
        - If attendance_action == 'check_out': update existing open record's check_out.
        duty_date: shift duty day (important for overnight — may differ from punch calendar date).

        Returns:
            (success, hr_attendance, consume)
            consume=True → mark user.attendance process_flag so the map queue advances
            (permanent refuse / orphan). consume=False → leave unprocessed for retry.
        """
        self.ensure_one()
        if not self.employee_id or not self.attendance_action:
            return False, None, False

        HrAttendance = self.env['hr.attendance'].sudo()
        attendance_date = duty_date or self._attendance_local_datetime().date()
        hr_attendance = current_hr_attendance if current_hr_attendance else self.env['hr.attendance']

        if hr_attendance:
            if self.attendance_action == 'check_in' and hr_attendance.check_in > self.timestamp:
                hr_attendance.write({
                    'check_in': self.timestamp,
                    'attendance_date': attendance_date,
                    'in_mode': 'device',
                    'checkin_device_id': self.device_id.id,
                })
                duty_win = self._get_duty_windows_for_date(attendance_date, allow_inherit=True)
                if duty_win and duty_win.get('is_overnight'):
                    self._attach_forward_checkout_from_punches(hr_attendance, duty_win)
                return True, hr_attendance, True

            if self.attendance_action == 'check_in' and self._is_open_hr_attendance(hr_attendance):
                # Open night-in already present (remap retry) — still attach morning out
                duty_win = self._get_duty_windows_for_date(attendance_date, allow_inherit=True)
                if duty_win and duty_win.get('is_overnight'):
                    self._attach_forward_checkout_from_punches(hr_attendance, duty_win)
                return True, hr_attendance, True

            elif self.attendance_action == 'check_out':
                # Never close a different duty day's open row
                if (
                    hr_attendance.attendance_date
                    and duty_date
                    and hr_attendance.attendance_date != duty_date
                ):
                    _logger.warning(
                        "Refusing check_out punch %s: attendance %s is duty %s, "
                        "expected duty %s.",
                        self.timestamp,
                        hr_attendance.id,
                        hr_attendance.attendance_date,
                        duty_date,
                    )
                    return False, hr_attendance, True

                span_hours = (self.timestamp - hr_attendance.check_in).total_seconds() / 3600.0
                max_span = self._effective_max_checkout_span_hours()
                if span_hours > max_span:
                    _logger.warning(
                        "Refusing check_out punch %s for attendance %s: span %.1fh "
                        "exceeds max %.1fh (likely orphan night-in).",
                        self.timestamp,
                        hr_attendance.id,
                        span_hours,
                        max_span,
                    )
                    return False, hr_attendance, True

                open_or_earlier = (
                    not hr_attendance.check_out
                    or hr_attendance.check_out == hr_attendance.check_in
                    or hr_attendance.check_out < self.timestamp
                )
                if open_or_earlier and self.timestamp > hr_attendance.check_in:
                    try:
                        hr_attendance.write({
                            'check_out': self.timestamp,
                            'out_mode': 'device',
                            'checkout_device_id': self.device_id.id,
                        })
                        # Night→day flip: morning out may also start today's day shift
                        self._seed_day_checkin_after_overnight_out(
                            hr_attendance=hr_attendance,
                            employee=self.employee_id,
                        )
                        return True, hr_attendance, True
                    except exceptions.ValidationError as e:
                        _logger.error(f"Error updating hr.attendance: {e}")
                        return False, hr_attendance, True
                # Already closed later / punch not applicable — do not retry forever
                return False, hr_attendance, True

        # No existing hr.attendance — create on check_in
        if self.attendance_action == 'check_in':
            vals = {
                'employee_id': self.employee_id.id,
                'attendance_date': attendance_date,
                'check_in': self.timestamp,
                'in_mode': 'device',
                'out_mode': 'device',
                'checkin_device_id': self.device_id.id,
            }
            hr_attendance = HrAttendance.create(vals)
            # Night shift (incl. inherited off-day): pull morning out punch forward
            duty_win = self._get_duty_windows_for_date(attendance_date, allow_inherit=True)
            if duty_win and duty_win.get('is_overnight'):
                self._attach_forward_checkout_from_punches(hr_attendance, duty_win)
            return True, hr_attendance, True

        # Lone check_out with no open in — consume so oldest-first map is not blocked
        _logger.warning(
            "Roaster check_out punch %s for employee %s has no open hr.attendance "
            "(duty_date=%s); marking processed without link.",
            self.timestamp,
            self.employee_id.id,
            attendance_date,
        )
        return False, None, True

    def _determine_attendance_action_from_mode(self):
        """
        Determines and sets the attendance_action field based on the device's attendance_mode.
        This method processes a single record and sets attendance_action accordingly.
        For check_in and check_out modes, it directly sets the action.
        For roaster mode, it resolves duty windows including overnight (previous-day end).
        If device_id is null, nothing is set.
        """
        self.ensure_one()
        
        if self.process_flag and self.hr_attendance_id:
            return
        
        if not self.device_id:
            return
        
        if not self.device_id.attendance_mode:
            # Unmapped mode will never succeed — free the queue slot
            self.write({'process_flag': True})
            return
        
        attendance_mode = self.device_id.attendance_mode
        
        hr_attendance = self.env['hr.attendance']
        duty_date = None

        local_date = self._attendance_local_datetime().date()
            
        current_hr_attendance = self.env['hr.attendance'].search([
                ('employee_id', '=', self.employee_id.id),
                ('check_in', '>=', fields.Datetime.to_string(datetime.combine(local_date, datetime.min.time()))),
                ('check_in', '<=', fields.Datetime.to_string(datetime.combine(local_date, datetime.max.time()))),
            ], order='check_in asc', limit=1)

        if attendance_mode == 'check_in':
            self.attendance_action = 'check_in'
            duty_date = local_date
        elif attendance_mode == 'check_out':
            self.attendance_action = 'check_out'
            duty_date = local_date
        elif attendance_mode == 'roaster':
            action, target_att, duty_date = self._resolve_roaster_action()
            if not action:
                # Outside windows / no resolvable action — do not block backlog forever
                self.write({'process_flag': True})
                return
            self.attendance_action = action
            current_hr_attendance = target_att
        elif attendance_mode == 'fclc':
            if current_hr_attendance and self._is_open_hr_attendance(current_hr_attendance):
                self.attendance_action = 'check_out'
            else:
                self.attendance_action = 'check_in'
                current_hr_attendance = self.env['hr.attendance']
            duty_date = local_date

        if self.attendance_action:
            success, hr_attendance, consume = self._create_or_update_hr_attendance(
                current_hr_attendance if current_hr_attendance else None,
                duty_date=duty_date,
            )
            if success and hr_attendance:
                self.write({
                    'hr_attendance_id': hr_attendance.id,
                    'process_flag': True
                })
            elif consume:
                self.write({'process_flag': True})
            else:
                self.write({'process_flag': False})

    @api.model_create_multi
    def create(self, vals_list):
        attendances = super(UserAttendance, self).create(vals_list)
        attendances._update_valid()
        return attendances

    def reset_attendance_data(self):
        for hr_att in self:
            hr_att.write({
                'process_flag': False,
                'user_id': False,
                'employee_id': False,
                'attendance_action': False
            })

    def js_python_method(self, model_name, active_id):
        pass
