import datetime
# from email import _name
from datetime import timedelta

from odoo import api, fields, models

from . import absent_day
# from late_day import TempLateDay
from . import attendance_summary_line as asl
# from late_time import TempLateTime
from . import late_day
from . import long_tour_day
from . import present_day
from . import weekend_day

class AttendanceProcessor(models.Model):
    _name = 'hr.attendance.summary.temp'
    _description = "Attendance Processor"

    period_query = """SELECT dr.date_start, dr.date_end 
                      FROM hr_attendance_summary ac
                      JOIN date_range dr ON dr.id = ac.period
                      JOIN date_range_type dt ON dr.type_id = dt.id
                      WHERE dt.holiday_month = True AND ac.id = %s LIMIT 1"""

    attendance_query = """SELECT (check_in + interval '6h') AS check_in, 
                           (check_out + interval '6h') AS check_out, 
                           worked_hours, 1 AS att_type
                    FROM hr_attendance
                    WHERE employee_id = %s AND 
                          ((check_out > %s AND check_in < %s) OR 
                           (check_out IS NULL AND check_in > %s AND check_in < %s))
                    ORDER BY check_in, att_type ASC"""

    getExtraOTQuery = """SELECT 
                            SUM(total_hours)
                       FROM 
                            hr_ot_requisition 
                       WHERE 
                            from_datetime BETWEEN %s AND %s AND 
                            state = 'approved' AND 
                            employee_id = %s"""

    def get_summary_data(self, employeeId, startDate, endDate, operating_unit_id, att_utility_pool,
                         empJoiningDateMap, summary_id=None):
        # ############### Delete Current Records ##########################################
        draft_lines = self.env["hr.attendance.summary.line"].search(
            [('employee_id', '=', employeeId), ('state', '=', 'draft')])
        self._unlink_summary_lines_fast(draft_lines)

        # Need to check the existing confirmed or approved records and return them
        exiting_attendance_summary_line = self.env["hr.attendance.summary.line"].search([
            ('employee_id', '=', employeeId),
            ('state', '!=', 'draft'),
            ('att_summary_id.period.date_start', '=', startDate),
            ('att_summary_id.period.date_end', '=', endDate)
        ])
        if exiting_attendance_summary_line:
            return exiting_attendance_summary_line

        hr_employee_pool = self.env['hr.employee']

        employee = hr_employee_pool.search(
            ['&', ('id', '=', employeeId), '|', ('active', '=', True), ('active', '=', False)])
        operating_unit_id = employee.default_operating_unit_id.id

        ### Get the late attendance Policies

        policy_ids = hr_employee_pool.get_late_attendance_policies(emp_id=employee.id)
        ####

        if employee.initial_employment_date and employee.initial_employment_date:
            initial_employment_date = self.getDateFromStr(employee.initial_employment_date)
        else:
            initial_employment_date = False

        if employee.last_employment_date:
            last_employment_date = self.getDateFromStr(employee.last_employment_date)
        else:
            last_employment_date = False

        day = datetime.timedelta(days=1)

        # # Get Date from Account Period
        # accPeriodResult = self.getAccountPeriodDate(summaryId)
        # startDate = accPeriodResult["startDate"]
        # endDate = accPeriodResult["endDate"]

        preStartDate = startDate - day
        postEndDate = endDate + day

        dutyTimeMap = att_utility_pool.getDutyTimeByEmployeeId(employeeId, preStartDate, postEndDate)
        alterTimeMap = att_utility_pool.buildAlterDutyTime(startDate, endDate, employeeId)

        # Always get holiday map to check if days are holidays, regardless of employee's public holiday applicability
        holidayMap = att_utility_pool.getHolidaysByUnitDateRange(operating_unit_id, startDate, endDate)

        long_tour_map = att_utility_pool.getLongTourByEmployeeId(employeeId, startDate, endDate)

        # Getting Attendance for an employee
        attendance_data = self.getAttendanceData(dutyTimeMap, employeeId, postEndDate, preStartDate)

        attSummaryLine = asl.TempAttendanceSummaryLine()

        effectiveStartDate = startDate

        if len(dutyTimeMap) != 0:  # Check Rosteringempo data are centered or not

            currDate = startDate
            if initial_employment_date and initial_employment_date > currDate:
                attSummaryLine.nis_days = attSummaryLine.nis_days + (initial_employment_date - currDate).days
                currDate = initial_employment_date
                effectiveStartDate = initial_employment_date

            if last_employment_date and last_employment_date < endDate:
                attSummaryLine.nis_days = attSummaryLine.nis_days + (endDate - last_employment_date).days
                endDate = last_employment_date

            # 'hr.holiday.allowance'
            holidayAlwMap = att_utility_pool.getHolidayAlwByEmployee(employeeId, currDate, endDate)
            number_of_late_days = 0

            while currDate <= endDate:

                # Check for Personal Leave
                if att_utility_pool.checkOnPersonalLeave(employee, currDate) is True:
                    attSummaryLine.leave_days = attSummaryLine.leave_days + 1
                    attSummaryLine.paid_leave_list.append(currDate)

                # Check for Unpaid Leave
                elif att_utility_pool.checkOnUnpaidLeave(employeeId, currDate) is True:
                    attSummaryLine.unpaid_holidays = attSummaryLine.unpaid_holidays + 1
                    attSummaryLine.unpaid_leave_list.append(currDate)

                elif alterTimeMap.get(self.getStrFromDate(currDate)):  # Check this date is alter date
                    alterDayDutyTime = alterTimeMap.get(self.getStrFromDate(currDate))
                    attendanceDayList = att_utility_pool.getAttendanceListByAlterDay(alterDayDutyTime, day, dutyTimeMap,
                                                                                     employeeId)
                    altCurrDate = datetime.datetime.strptime(alterDayDutyTime.startDutyTime.strftime('%Y-%m-%d'),
                                                             '%Y-%m-%d')
                    attSummaryLine, number_of_late_days = self.makeDecision(attSummaryLine, attendanceDayList,
                                                                            currDate, alterDayDutyTime,
                                                                            employee, holidayMap,
                                                                            empJoiningDateMap,
                                                                            att_utility_pool, policy_ids,
                                                                            number_of_late_days, long_tour_map, day_type="alter")

                elif holidayAlwMap.get(currDate.strftime('%Y-%m-%d')):
                    currentDaydutyTime = dutyTimeMap.get(self.getStrFromDate(currDate))
                    print("")

                # Check for Long Tour
                elif long_tour_map and self.check_long_tour(currDate, long_tour_map, att_utility_pool) is True:
                    # Get duty time for the current date if available
                    currentDaydutyTime = dutyTimeMap.get(self.getStrFromDate(currDate))
                    attSummaryLine = self.build_long_tour_day_details(attSummaryLine, currDate)

                else:
                    attendance_for_date = self.get_attendance_for_date(attendance_data, currDate)
                    currentDaydutyTime = dutyTimeMap.get(self.getStrFromDate(currDate))

                    if attendance_for_date:
                        if currentDaydutyTime:
                            attendanceDayList = att_utility_pool.getAttendanceListByDay(attendance_data, currDate, currentDaydutyTime, day, dutyTimeMap)

                            attSummaryLine, number_of_late_days = self.makeDecision(attSummaryLine, attendanceDayList, currDate,
                                                                        currentDaydutyTime,
                                                                        employee, holidayMap,
                                                                        empJoiningDateMap,
                                                                        att_utility_pool, policy_ids,
                                                                        number_of_late_days, long_tour_map, day_type="regular")

                        else:
                            previousDayDutyTime = dutyTimeMap.get(self.getStrFromDate(currDate - day))
                            is_public_holiday = (
                                self.checkOnHolidays(currDate, holidayMap, employee, att_utility_pool)
                                and employee.contract_id
                                and employee.contract_id.is_public_holiday_applicable
                            )
                            if previousDayDutyTime is None:
                                if is_public_holiday:
                                    attSummaryLine.holidays_days = attSummaryLine.holidays_days + 1
                                    attSummaryLine = self.buildHolidayWithoutWorkDetails(
                                        attSummaryLine, currDate, employee, att_utility_pool
                                    )
                                else:
                                    attSummaryLine = self.buildWeekEnd(attSummaryLine, currDate)
                            else:
                                weekendDaydutyTime = self.createDutyTimeForCurrentDate(
                                    previousDayDutyTime, currDate
                                )
                                if weekendDaydutyTime is None:
                                    if is_public_holiday:
                                        attSummaryLine.holidays_days = attSummaryLine.holidays_days + 1
                                        attSummaryLine = self.buildHolidayWithoutWorkDetails(
                                            attSummaryLine, currDate, employee, att_utility_pool
                                        )
                                    else:
                                        attSummaryLine = self.buildWeekEnd(attSummaryLine, currDate)
                                else:
                                    attendanceDayList = att_utility_pool.getAttendanceListByDay(
                                        attendance_data, currDate, weekendDaydutyTime, day, dutyTimeMap,
                                        unpaired_evening_as_checkout=True,
                                    )
                                    # Punch matches inherited schedule → Weekend Work / Holiday Work
                                    if attendanceDayList:
                                        attSummaryLine, number_of_late_days = self.makeDecision(
                                            attSummaryLine, attendanceDayList, currDate,
                                            weekendDaydutyTime, employee, holidayMap,
                                            empJoiningDateMap, att_utility_pool, policy_ids,
                                            number_of_late_days, long_tour_map, day_type="weekend"
                                        )
                                    elif is_public_holiday:
                                        attSummaryLine.holidays_days = attSummaryLine.holidays_days + 1
                                        attSummaryLine = self.buildHolidayWithoutWorkDetails(
                                            attSummaryLine, currDate, employee, att_utility_pool
                                        )
                                    else:
                                        # Leftover morning punch from previous overnight is not new work
                                        attSummaryLine = self.buildWeekEnd(attSummaryLine, currDate)
                    else:
                        if self.checkOnHolidays(currDate, holidayMap, employee, att_utility_pool) is True and employee.contract_id.is_public_holiday_applicable:
                            attSummaryLine.holidays_days = attSummaryLine.holidays_days + 1
                            attSummaryLine = self.buildHolidayWithoutWorkDetails(attSummaryLine, currDate, employee, att_utility_pool)
                        elif currentDaydutyTime:
                            attendanceDayList = att_utility_pool.getAttendanceListByDay(attendance_data, currDate, currentDaydutyTime, day, dutyTimeMap)

                            attSummaryLine, number_of_late_days = self.makeDecision(attSummaryLine, attendanceDayList, currDate,
                                                                        currentDaydutyTime,
                                                                        employee, holidayMap,
                                                                        empJoiningDateMap,
                                                                        att_utility_pool, policy_ids,
                                                                        number_of_late_days, long_tour_map, day_type="holiday")
                        else:
                            attSummaryLine = self.buildWeekEnd(attSummaryLine, currDate)

                currDate = currDate + day
        else:
            attSummaryLine.is_entered_rostering = 0

        noOfDays = (endDate - effectiveStartDate).days + 1

        attSummaryLine = self.checkConsecutiveAbsence(attSummaryLine)

        get_extra_ot = self.getExtraOT(startDate, endDate, employeeId)

        res = self.saveAttSummary(
            employeeId, noOfDays, attSummaryLine, get_extra_ot, startDate, endDate,
            summary_id=summary_id,
        )
        return res
    
    def get_attendance_for_date(self, attendance_data, currDate):
        """Get attendance data for a specific date"""
        return next((att for att in attendance_data if att[0].date() == currDate.date()), None)

    def createDutyTimeForCurrentDate(self, previousDutyTime, currDate):
        """Create a duty time object for current date based on previous day's schedule"""
        return self.env['attendance.utility'].createDutyTimeForCurrentDate(previousDutyTime, currDate)

    def checkConsecutiveAbsence(self, attSummaryLine):
        # Block by Matiar Rahman
        # Need to implement a config to execute the below code

        # if len(attSummaryLine.absent_days) > 1:
        #     day1 = datetime.timedelta(days=1)
        #     weekend_days = []
        #     consecutive = False
        #     for wkd in attSummaryLine.weekend_days:
        #         weekend_days.append(wkd.date)
        #     for abs_day in attSummaryLine.absent_days:
        #         if (abs_day.date + day1) in weekend_days:
        #             consecutive = True
        #             next_expected_abs = abs_day.date + day1 + day1
        #
        #         if consecutive and (abs_day.date == next_expected_abs):
        #             attSummaryLine.absent_days.append(absent_day.TempAbsentDay(abs_day.date - day1))

        return attSummaryLine

    def makeDecision(self, attSummaryLine, attendanceDayList, currDate, currentDaydutyTime, employee,
                     holidayMap, empJoiningDateMap, att_utility_pool, policy_ids, number_of_late_days, long_tour_map, day_type):

        employeeId = employee.id

        # # Check for Holiday
        # if self.checkOnHolidays(currDate, holidayMap, employee, att_utility_pool) is True:
        #     attSummaryLine.holidays_days = attSummaryLine.holidays_days + 1
        #     return attSummaryLine
        #
        # # Check for Personal Leave
        # if att_utility_pool.checkOnPersonalLeave(employee, currDate) is True:
        #     attSummaryLine.leave_days = attSummaryLine.leave_days + 1
        #     return attSummaryLine
        #
        # Check for Unpaid Leave
        if att_utility_pool.checkOnUnpaidLeave(employeeId, currDate) is True:
            attSummaryLine.unpaid_holidays = attSummaryLine.unpaid_holidays + 1
            return attSummaryLine

        # # Check for Long Tour
        # if long_tour_map and self.check_long_tour(currDate, long_tour_map, att_utility_pool) is True:
        #     attSummaryLine.long_tour_days = self.build_long_tour_day_details(attSummaryLine, currDate)
        #     return attSummaryLine, number_of_late_days

        # Check for Un-monitor Employee. Like as: CXO,MD,Driver
        if employee.is_monitor_attendance == False:
            attSummaryLine.present_days = attSummaryLine.present_days + 1
            attSummaryLine = self.calculateScheduleOtHrs(attSummaryLine, currentDaydutyTime)
            return attSummaryLine

        totalPresentTime = 0
        off_duty = 0

        if attendanceDayList:

            scheduleTime = currentDaydutyTime.dutyMinutes + currentDaydutyTime.otDutyMinutes

            if employee.is_executive == True:
                totalPresentTime = self.getDayWorkingMinutesForManagement(attendanceDayList, currentDaydutyTime)
                off_duty = scheduleTime - totalPresentTime
                if off_duty < 0:
                    off_duty = 0
            else:
                # Collect date wise in out data
                for i, attendanceDay in enumerate(attendanceDayList):
                    totalPresentTime = self.getDayWorkingMinutesForNonManagement(attendanceDay, currentDaydutyTime,
                                                                                 totalPresentTime)

                off_duty = scheduleTime - (totalPresentTime + currentDaydutyTime.graceTime)
                if off_duty < 0:
                    off_duty = 0

            if off_duty > 0:
                attSummaryLine.late_hrs = attSummaryLine.late_hrs + off_duty / 60

            # Check if currDate already exists in present_day_list
            date_exists = any(present_day.date == currDate for present_day in attSummaryLine.present_day_list)

            if date_exists:
                return attSummaryLine, number_of_late_days

            # Always count presence when there is any attendance
            attSummaryLine.present_days = attSummaryLine.present_days + 1
            attSummaryLine = self.buildPresentDayListDetails(attSummaryLine, currDate, attendanceDayList,
                                                             currentDaydutyTime, employee, holidayMap, att_utility_pool, day_type)

            # Check is late or not by checking day first in time.
            # We collect first row because attendance are shorted by check_in time ASC
            # LATE DAYS ARE GENERATED FROM _compute_late_days_and_minutes IN hr.attendance.summary.line NOW
            # isLate, number_of_late_days, late_checkin = att_utility_pool.isLateByInTime(attendanceDayList[0].check_in,
            #                                                                             currentDaydutyTime, policy_ids,
            #                                                                             number_of_late_days, employee)

            # if isLate == True:
            #     # Late employee - create additional late day record (already counted as present above)
            #     attSummaryLine = self.buildLateDetails(attSummaryLine, currentDaydutyTime, currDate, totalPresentTime,
            #                                            attendanceDayList, late_checkin)

            # Calculate schedule OT for both late and on-time employees
            attSummaryLine = self.calculateScheduleOtHrs(attSummaryLine, currentDaydutyTime)
        else:
            if self._is_public_holiday_applicable(
                    currDate, holidayMap, employee, att_utility_pool):
                attSummaryLine.holidays_days = attSummaryLine.holidays_days + 1
                attSummaryLine = self.buildHolidayWithoutWorkDetails(
                    attSummaryLine, currDate, employee, att_utility_pool
                )
            elif empJoiningDateMap.get(employeeId):
                joiningDate = empJoiningDateMap.get(employeeId)
                if self.getDateFromStr(joiningDate) <= currDate:
                    attSummaryLine = self.buildAbsentDetails(attSummaryLine, currentDaydutyTime, currDate,
                                                             totalPresentTime, attendanceDayList)
            else:
                attSummaryLine = self.buildAbsentDetails(attSummaryLine, currentDaydutyTime, currDate, totalPresentTime,
                                                         attendanceDayList)

        return attSummaryLine, number_of_late_days

    def _dashboard_make_decision_label(
            self, employee, currDate, attendanceDayList, currentDaydutyTime,
            holidayMap, empJoiningDateMap, att_utility_pool, policy_ids, number_of_late_days):
        """Mirror makeDecision absent/present rules without mutating summary lines (dashboard only)."""
        employeeId = employee.id
        if att_utility_pool.checkOnUnpaidLeave(employeeId, currDate):
            return 'unpaid_leave'
        if employee.is_monitor_attendance is False:
            return 'present_unmonitored'
        if attendanceDayList:
            return 'present'
        if self._is_public_holiday_applicable(
                currDate, holidayMap, employee, att_utility_pool):
            return 'holiday_off'
        if empJoiningDateMap.get(employeeId):
            joiningDate = empJoiningDateMap.get(employeeId)
            if self.getDateFromStr(joiningDate) <= currDate:
                return 'absent'
            return 'before_join'
        return 'absent'

    def _is_duty_not_started(self, day_date, duty_start_datetime):
        """Return True when selected date is today and duty start is still in future."""
        if not duty_start_datetime:
            return False
        user_now = fields.Datetime.context_timestamp(self, fields.Datetime.now())
        if getattr(user_now, 'tzinfo', None):
            user_now = user_now.replace(tzinfo=None)
        return user_now.date() == day_date and user_now < duty_start_datetime

    def get_duty_start_for_daily_dashboard(self, employee, day_date):
        """Get expected duty start for one day, prioritizing alter duty over normal roster."""
        att_utility_pool = self.env['attendance.utility']
        day = datetime.timedelta(days=1)
        currDate = datetime.datetime.combine(day_date, datetime.time.min)
        preStartDate = currDate - day
        postEndDate = currDate + day

        dutyTimeMap = att_utility_pool.getDutyTimeByEmployeeId(employee.id, preStartDate, postEndDate)
        if len(dutyTimeMap) == 0:
            return None, 'no_roster'

        alterTimeMap = att_utility_pool.buildAlterDutyTime(day_date, day_date, employee.id)
        alter_duty = alterTimeMap.get(self.getStrFromDate(currDate))
        if alter_duty:
            return alter_duty.startDutyTime, 'alter'

        roster_duty = dutyTimeMap.get(self.getStrFromDate(currDate))
        if roster_duty:
            return roster_duty.startDutyTime, 'roster'

        return None, 'no_duty'

    def classify_day_for_daily_dashboard(self, employee, day_date):
        """Classify one calendar day using the same branch order as get_summary_data (read-only).

        :param employee: hr.employee record
        :param day_date: datetime.date
        :return: str label (absent, present, paid_leave, unpaid_leave, long_tour, holiday_off,
                 weekend, nis, no_roster, present_unmonitored, before_join, duty_not_started, not_processed)
        """
        att_utility_pool = self.env['attendance.utility']
        day = datetime.timedelta(days=1)
        currDate = datetime.datetime.combine(day_date, datetime.time.min)

        if employee.initial_employment_date:
            initial_employment_date = self.getDateFromStr(employee.initial_employment_date)
        else:
            initial_employment_date = False
        if employee.last_employment_date:
            last_employment_date = self.getDateFromStr(employee.last_employment_date)
        else:
            last_employment_date = False
        if initial_employment_date and day_date < initial_employment_date.date():
            return 'nis'
        if last_employment_date and day_date > last_employment_date.date():
            return 'nis'

        preStartDate = currDate - day
        postEndDate = currDate + day
        dutyTimeMap = att_utility_pool.getDutyTimeByEmployeeId(employee.id, preStartDate, postEndDate)
        if len(dutyTimeMap) == 0:
            return 'no_roster'

        operating_unit_id = employee.default_operating_unit_id.id if employee.default_operating_unit_id else False
        holidayMap = att_utility_pool.getHolidaysByUnitDateRange(operating_unit_id, currDate, currDate)
        long_tour_map = att_utility_pool.getLongTourByEmployeeId(employee.id, currDate, currDate)
        alterTimeMap = att_utility_pool.buildAlterDutyTime(day_date, day_date, employee.id)
        holidayAlwMap = att_utility_pool.getHolidayAlwByEmployee(employee.id, currDate, currDate)
        attendance_data = self.getAttendanceData(dutyTimeMap, employee.id, postEndDate, preStartDate)

        join_start = datetime.datetime.combine(day_date, datetime.time.min)
        join_end = datetime.datetime.combine(day_date, datetime.time.max)
        empJoiningDateMap = self.getJoiningDate(join_start, join_end, [employee.id])
        policy_ids = employee.get_late_attendance_policies(emp_id=employee.id)
        number_of_late_days = 0

        if att_utility_pool.checkOnPersonalLeave(employee, currDate):
            return 'paid_leave'
        if att_utility_pool.checkOnUnpaidLeave(employee.id, currDate):
            return 'unpaid_leave'
        if alterTimeMap.get(self.getStrFromDate(currDate)):
            alterDayDutyTime = alterTimeMap.get(self.getStrFromDate(currDate))
            if self._is_duty_not_started(day_date, alterDayDutyTime.startDutyTime):
                return 'duty_not_started'
            attendanceDayList = att_utility_pool.getAttendanceListByAlterDay(
                alterDayDutyTime, day, dutyTimeMap, employee.id)
            return self._dashboard_make_decision_label(
                employee, currDate, attendanceDayList, alterDayDutyTime,
                holidayMap, empJoiningDateMap, att_utility_pool, policy_ids, number_of_late_days)
        if holidayAlwMap.get(currDate.strftime('%Y-%m-%d')):
            return 'not_processed'
        if long_tour_map and self.check_long_tour(currDate, long_tour_map, att_utility_pool):
            return 'long_tour'

        attendance_for_date = self.get_attendance_for_date(attendance_data, currDate)
        currentDaydutyTime = dutyTimeMap.get(self.getStrFromDate(currDate))

        if attendance_for_date:
            if currentDaydutyTime:
                attendanceDayList = att_utility_pool.getAttendanceListByDay(
                    attendance_data, currDate, currentDaydutyTime, day, dutyTimeMap)
                if (not attendanceDayList
                        and self._is_public_holiday_applicable(
                            currDate, holidayMap, employee, att_utility_pool)):
                    return 'holiday_off'
                return self._dashboard_make_decision_label(
                    employee, currDate, attendanceDayList, currentDaydutyTime,
                    holidayMap, empJoiningDateMap, att_utility_pool, policy_ids, number_of_late_days)
            previousDayDutyTime = dutyTimeMap.get(self.getStrFromDate(currDate - day))
            if previousDayDutyTime is not None:
                weekendDaydutyTime = self.createDutyTimeForCurrentDate(previousDayDutyTime, currDate)
                if weekendDaydutyTime is None:
                    return 'weekend'
                attendanceDayList = att_utility_pool.getAttendanceListByDay(
                    attendance_data, currDate, weekendDaydutyTime, day, dutyTimeMap,
                    unpaired_evening_as_checkout=True)
                return self._dashboard_make_decision_label(
                    employee, currDate, attendanceDayList, weekendDaydutyTime,
                    holidayMap, empJoiningDateMap, att_utility_pool, policy_ids, number_of_late_days)
            return 'not_processed'

        if (self.checkOnHolidays(currDate, holidayMap, employee, att_utility_pool) is True
                and employee.contract_id
                and employee.contract_id.is_public_holiday_applicable):
            return 'holiday_off'
        if currentDaydutyTime:
            if self._is_duty_not_started(day_date, currentDaydutyTime.startDutyTime):
                return 'duty_not_started'
            attendanceDayList = att_utility_pool.getAttendanceListByDay(
                attendance_data, currDate, currentDaydutyTime, day, dutyTimeMap)
            return self._dashboard_make_decision_label(
                employee, currDate, attendanceDayList, currentDaydutyTime,
                holidayMap, empJoiningDateMap, att_utility_pool, policy_ids, number_of_late_days)
        return 'weekend'

    def _unlink_summary_lines_fast(self, lines):
        """Unlink summary lines after dropping chatter rows in bulk (avoids per-line mail cleanup)."""
        if not lines:
            return
        line_ids = lines.ids
        self.env.cr.execute(
            "DELETE FROM mail_tracking_value WHERE mail_message_id IN "
            "(SELECT id FROM mail_message WHERE model = %s AND res_id = ANY(%s))",
            ['hr.attendance.summary.line', line_ids],
        )
        self.env.cr.execute(
            "DELETE FROM mail_message WHERE model = %s AND res_id = ANY(%s)",
            ['hr.attendance.summary.line', line_ids],
        )
        self.env.cr.execute(
            "DELETE FROM mail_followers WHERE res_model = %s AND res_id = ANY(%s)",
            ['hr.attendance.summary.line', line_ids],
        )
        lines.invalidate_recordset()
        lines.with_context(
            tracking_disable=True,
            mail_notrack=True,
            mail_create_nolog=True,
        ).unlink()

    def process(self, employeeIds, summaryId, operating_unit_id):
        if employeeIds:
            employeeIds = self.env['hr.employee'].search(
                [('id', 'in', list(employeeIds))],
                order='employee_sequence, name, id',
            ).ids
            att_utility_pool = self.env['attendance.utility']
            # graceTime = att_utility_pool.getGraceTime(datetime.datetime.now(), employeeIds)

            dates = self.getAccountPeriodDate(summaryId)
            if dates:
                startDate = dates['startDate']
                endDate = dates['endDate']

                if startDate and endDate:

                    empJoiningDateMap = self.getJoiningDate(startDate, endDate, employeeIds)
                    processor = self.with_context(
                        tracking_disable=True,
                        mail_notrack=True,
                        mail_create_nolog=True,
                    )
                    existing_lines = processor.env['hr.attendance.summary.line'].search([
                        ('employee_id', 'in', list(employeeIds)),
                        ('att_summary_id', '=', summaryId),
                    ])
                    processor._unlink_summary_lines_fast(existing_lines)

                    for empId in employeeIds:
                        res = processor.get_summary_data(
                            empId, startDate, endDate, operating_unit_id, att_utility_pool,
                            empJoiningDateMap, summary_id=summaryId,
                        )
                        if res and res.att_summary_id.id != summaryId:
                            res.write({'att_summary_id': summaryId})

    ############################# Utility Methods ####################################################################

    def checkOnHolidays(self, startDate, holidayMap, employee, att_utility_pool):

        compensatoryLeaveMap = {}
        oTMap = {}
        todayIsHoliday = False
        start_date = att_utility_pool.getStrFromDate2(startDate)
        if holidayMap and holidayMap.get(start_date, False):
            lineId = holidayMap.get(start_date)
            todayIsHoliday = True
            return todayIsHoliday

            # Blocked by Matiar Rahman
            # compensatoryLeaveMap = att_utility_pool.getCompensatoryLeaveEmpByHolidayLineId(lineId)
            # oTMap = att_utility_pool.getOTEmpByHolidayLineId(lineId)

        # if todayIsHoliday and not employee.is_monitor_attendance:
        #     return True
        # else:
        #     return att_utility_pool.checkOnHolidays(employee.id, todayIsHoliday, compensatoryLeaveMap, oTMap)

        return todayIsHoliday

    def _is_public_holiday_applicable(self, currDate, holidayMap, employee, att_utility_pool):
        """True when the date is a public holiday and the employee's contract includes PH."""
        return (
            self.checkOnHolidays(currDate, holidayMap, employee, att_utility_pool)
            and employee.contract_id
            and employee.contract_id.is_public_holiday_applicable
        )

    def check_long_tour(self, start_date, long_tour_map, att_utility_pool):
        """
        Check if the given date is a long tour date.
        :param start_date: The date to check.
        :param long_tour_map: A map of long tour dates.
        :param att_utility_pool: The attendance utility pool.
        :return: True if the date is a long tour date, False otherwise.
        """
        start_date_str = att_utility_pool.getStrFromDate2(start_date)
        return start_date_str in long_tour_map.keys()

    def calculateScheduleOtHrs(self, attSummaryLine, currentDayDutyTime):

        if currentDayDutyTime.isot is True:
            attSummaryLine.schedule_ot_hrs = attSummaryLine.schedule_ot_hrs + currentDayDutyTime.otDutyMinutes / 60
        return attSummaryLine

    def buildHolidayWithoutWorkDetails(self, attSummaryLine, currDate, employee, att_utility_pool):
        """Build holiday day details for holidays without work"""
        # Store holiday date in temp list for later processing
        attSummaryLine.holiday_without_work_list.append(currDate)
        return attSummaryLine

    def buildPresentDayListDetails(self, attSummaryLine, startDate, attendanceDayList, currentDaydutyTime, employee=None, holidayMap=None, att_utility_pool=None, day_type='regular'):
        # Calculate scheduled OT hours using currentDaydutyTime
        scheduled_ot_hours = 0
        if currentDaydutyTime.isot is True:
            scheduled_ot_hours = currentDaydutyTime.otDutyMinutes / 60
        
        # Only calculate OT if scheduled OT is configured
        if scheduled_ot_hours > 0:
            # Calculate total working hours beyond scheduled hours
            total_working_hours = attendanceDayList[0].duration
            scheduled_working_hours = currentDaydutyTime.dutyMinutes / 60
            
            # Calculate total OT as the difference between actual duration and scheduled working hours
            total_ot = total_working_hours - scheduled_working_hours
            if total_ot < 0:
                total_ot = 0
            
            # Calculate additional OT hours (beyond scheduled OT)
            additional_ot_hours = 0
            if total_ot > scheduled_ot_hours:
                additional_ot_hours = total_ot - scheduled_ot_hours
        else:
            # No scheduled OT configured - no OT calculation
            total_ot = 0
            additional_ot_hours = 0
        
        # Determine day type - check if it's a holiday
        if employee and holidayMap:
            # Check if it's a holiday
            is_holiday = self.checkOnHolidays(startDate, holidayMap, employee, att_utility_pool)
            if is_holiday:
                day_type = 'holiday'
        
        attSummaryLine.present_day_list.append(
            present_day.TempPresentDay(startDate, attendanceDayList[0].check_in, attendanceDayList[0].check_out,
                                       attendanceDayList[0].duration, currentDaydutyTime.startDutyTime,
                                       currentDaydutyTime.endDutyTime, currentDaydutyTime.dutyMinutes / 60,
                                       currentDaydutyTime.daily_break_hours, scheduled_ot_hours, additional_ot_hours, total_ot, day_type))
        return attSummaryLine

    def build_long_tour_day_details(self, attSummaryLine, startDate):
        attSummaryLine.long_tour_day_list.append(
            long_tour_day.TempLongTourDay(startDate)
        )
        return attSummaryLine

    def buildLateDetails(self, attSummaryLine, currentDayDutyTime, startDate, totalPresentTime, attendanceDayList,
                         late_checkin):

        attSummaryLine = self.calculateScheduleOtHrs(attSummaryLine, currentDayDutyTime)

        # Get check_in, check_out, and duration from attendanceDayList if available
        check_in = None
        check_out = None
        duration = None
        if attendanceDayList and len(attendanceDayList) > 0:
            check_in = attendanceDayList[0].check_in
            check_out = attendanceDayList[0].check_out
            duration = attendanceDayList[0].duration
        
        attSummaryLine.late_days.append(late_day.TempLateDay(startDate, currentDayDutyTime.startDutyTime,
                                                             currentDayDutyTime.endDutyTime,
                                                             currentDayDutyTime.otStartDutyTime,
                                                             currentDayDutyTime.otEndDutyTime,
                                                             check_in, check_out, duration,
                                                             (
                                                                     currentDayDutyTime.dutyMinutes + currentDayDutyTime.otDutyMinutes) / 60,
                                                             totalPresentTime / 60, attendanceDayList, late_checkin))
        return attSummaryLine

    def buildAbsentDetails(self, attSummaryLine, currentDayDutyTime, startDate, totalPresentTime, attendanceDayList):

        attSummaryLine.absent_days.append(absent_day.TempAbsentDay(startDate, currentDayDutyTime.startDutyTime,
                                                                   currentDayDutyTime.endDutyTime,
                                                                   currentDayDutyTime.otStartDutyTime,
                                                                   currentDayDutyTime.otEndDutyTime,
                                                                   (
                                                                           currentDayDutyTime.dutyMinutes + currentDayDutyTime.otDutyMinutes) / 60,
                                                                   totalPresentTime / 60, attendanceDayList))
        return attSummaryLine

    def buildWeekEnd(self, attSummaryLine, startDate):
        attSummaryLine.weekend_days.append(weekend_day.TempWeekendDay(startDate))
        return attSummaryLine

    def getAttendanceData(self, dutyTimeMap, employeeId, postEndDate, preStartDate):
        dutyTime_s = dutyTimeMap.get(self.getStrFromDate(preStartDate))
        if dutyTime_s:
            att_time_start = dutyTime_s.endDutyTime
        else:
            att_time_start = preStartDate + timedelta(hours=23)

        dutyTime_e = dutyTimeMap.get(self.getStrFromDate(postEndDate))
        if dutyTime_e:
            att_time_end = dutyTime_e.startDutyTime
        else:
            att_time_end = postEndDate + timedelta(hours=1)
        # att_time_end = dutyTimeMap.get(self.getStrFromDate(postEndDate)).startDutyTime
        self._cr.execute(self.attendance_query, (employeeId, att_time_start, att_time_end, att_time_start, att_time_end))
        attendance_data = self._cr.fetchall()

        return attendance_data

    def getDayWorkingMinutesForManagement(self, attendanceDayList, currentDaydutyTime):

        first_check_in = self.getDateTimeFromStr(attendanceDayList[0].check_in)
        last_check_out = self.getDateTimeFromStr(attendanceDayList[len(attendanceDayList) - 1].check_out)
        if first_check_in is None or last_check_out is None:
            return 0
        if currentDaydutyTime.startDutyTime > first_check_in:
            first_check_in = currentDaydutyTime.startDutyTime

        totalMinute = (last_check_out - first_check_in).total_seconds() / 60
        return totalMinute

    def getDayWorkingMinutesForNonManagement(self, attendanceDay, currentDaydutyTime, totalMinute):
        ch_in = attendanceDay.check_in
        ch_out = attendanceDay.check_out

        # Skip calculation for open attendance or leftover checkout-only punches
        if ch_out is None or ch_in is None:
            return totalMinute
            
        if ch_in < currentDaydutyTime.startDutyTime:
            ch_in = currentDaydutyTime.startDutyTime
        if ch_out > currentDaydutyTime.endActualDutyTime:
            ch_out = currentDaydutyTime.endActualDutyTime
        totalMinute = totalMinute + (ch_out - ch_in).total_seconds() / 60
        return totalMinute

    def saveAttSummary(self, employeeId, noOfDays, attSummaryLine, get_extra_ot, startDate, endDate,
                       summary_id=None):

        summary_line_pool = self.env['hr.attendance.summary.line']
        weekend_pool = self.env['hr.attendance.weekend.day']
        absent_pool = self.env['hr.attendance.absent.day']
        absent_time_pool = self.env['hr.attendance.absent.time']
        present_day_list_pool = self.env['hr.attendance.present.day']
        long_tour_day_pool = self.env['hr.attendance.long.tour.day']
        ot_request_day_pool = self.env['hr.attendance.ot.request.day']
        att_utility = self.env['attendance.utility']
        attendance_line_pool = self.env['hr.attendance.line']

        ############## Save Summary Lines ######################
        salaryDays = noOfDays - len(attSummaryLine.absent_days)

        calOtHours = 0.0

        deductionRule = self.getLateSalaryDeductionRule()

        if deductionRule == 0:
            deduction_days = 0
        else:
            late_days_len = len(attSummaryLine.late_days) if hasattr(attSummaryLine, 'late_days') and attSummaryLine.late_days else 0
            deduction_days = int(late_days_len / deductionRule)

        vals = {'employee_id': employeeId,
                'salary_days': salaryDays,
                'present_days': attSummaryLine.present_days,
                'nis_days': attSummaryLine.nis_days,
                'holidays_days': attSummaryLine.holidays_days,
                'leave_days': attSummaryLine.leave_days,
                'unpaid_holidays': attSummaryLine.unpaid_holidays,
                'absent_deduction_days': len(attSummaryLine.absent_days),
                'deduction_days': deduction_days,
                'late_hrs': attSummaryLine.late_hrs,
                'schedule_ot_hrs': attSummaryLine.schedule_ot_hrs,
                'cal_ot_hrs': calOtHours,
                'extra_ot': get_extra_ot,
                'is_entered_rostering': attSummaryLine.is_entered_rostering
                }
        if summary_id:
            vals['att_summary_id'] = summary_id

        res = summary_line_pool.create(vals)
        return_res = res
        att_summary_line_id = res.id

        ############## Save Present Days ######################
        present_vals_list = [
            {
                'date': present.date,
                'check_in': att_utility.convert_utc_datetime(present.check_in),
                'check_out': att_utility.convert_utc_datetime(present.check_out),
                'break_time': present.break_time,
                'schedule_time_start': att_utility.convertDateTime(present.schedule_time_start),
                'schedule_time_end': att_utility.convertDateTime(present.schedule_time_end),
                'working_hours': present.working_hours,
                'duration': present.duration,
                'scheduled_ot_hours': present.scheduled_ot_hours,
                'day_type': present.day_type,
                'att_summary_line_id': att_summary_line_id,
            }
            for present in attSummaryLine.present_day_list
        ]
        saved_present_days = present_day_list_pool.create(present_vals_list) if present_vals_list else present_day_list_pool.browse()

        # calculate cal_ot_hrs from the saved present days (computed fields)
        calOtHours = 0.0
        calAdditionalOtHours = 0.0
        for present_day_rec in saved_present_days:
            if present_day_rec.ot_hours:
                calOtHours += present_day_rec.ot_hours
            if present_day_rec.additional_ot_hours:
                calAdditionalOtHours += present_day_rec.additional_ot_hours

        # Add extra OT hours to scheduled OT
        calOtHours += get_extra_ot

        # Update the summary line with the calculated OT hours
        summary_line_pool.browse(att_summary_line_id).write({
            'cal_ot_hrs': calOtHours,
            'cal_additional_ot': calAdditionalOtHours
        })

        ############## Save Long Tour Days ######################
        if attSummaryLine.long_tour_day_list:
            long_tour_day_pool.create([
                {'date': long_tour.date, 'att_summary_line_id': att_summary_line_id}
                for long_tour in attSummaryLine.long_tour_day_list
            ])

        ############## Save Weekend Days ######################
        if attSummaryLine.weekend_days:
            weekend_pool.create([
                {'date': weekend.date, 'att_summary_line_id': att_summary_line_id}
                for weekend in attSummaryLine.weekend_days
            ])

        ############## Save Absent Days ######################
        if attSummaryLine.absent_days:
            absent_recs = absent_pool.create([
                {
                    'date': absent.date,
                    'schedule_time_start': self.convertDateTime(absent.schedule_time_start),
                    'schedule_time_end': self.convertDateTime(absent.schedule_time_end),
                    'ot_time_start': self.convertDateTime(absent.ot_time_start),
                    'ot_time_end': self.convertDateTime(absent.ot_time_end),
                    'schedule_working_hours': absent.schedule_working_hours,
                    'working_hours': absent.working_hours,
                    'att_summary_line_id': att_summary_line_id,
                }
                for absent in attSummaryLine.absent_days
            ])
            absent_time_vals = []
            for absent_rec, absent in zip(absent_recs, attSummaryLine.absent_days):
                for time in absent.attendance_day_list:
                    absent_time_vals.append({
                        'check_in': self.convertStrDateTime(time.check_in),
                        'check_out': self.convertStrDateTime(time.check_out),
                        'duration': time.duration,
                        'absent_day_id': absent_rec.id,
                    })
            if absent_time_vals:
                absent_time_pool.create(absent_time_vals)

        ############## Save OT Request Days ######################
        if startDate and endDate:
            ot_requests = self.getOTRequestData(startDate, endDate, employeeId)
            if ot_requests:
                ot_request_day_pool.create([
                    {
                        'date': ot_request.from_datetime.date(),
                        'from_datetime': ot_request.from_datetime,
                        'to_datetime': ot_request.to_datetime,
                        'total_hours': ot_request.total_hours,
                        'att_summary_line_id': att_summary_line_id,
                    }
                    for ot_request in ot_requests
                ])

        # Create attendance line records from detailed records first
        summary_line_record = summary_line_pool.browse(att_summary_line_id)
        if summary_line_record.exists():
            summary_line_record._populate_attendance_lines()

        ############## Save Leave Days + leave attendance lines ######################
        if startDate and endDate:
            period_start = startDate.date()
            period_end = endDate.date()
            leaves = self.env['hr.leave'].search([
                ('employee_id', '=', employeeId),
                ('state', 'in', ['validate']),
                ('request_date_from', '<=', period_end),
                ('request_date_to', '>=', period_start),
                ('holiday_status_id.request_unit', '=', 'day'),
                ('holiday_status_id.unpaid', '=', False),
            ])
            leave_day_vals = []
            leave_attendance_vals = []
            work_calendar_id = False
            if (summary_line_record.employee_id.contract_id
                    and summary_line_record.employee_id.contract_id.resource_calendar_id):
                work_calendar_id = summary_line_record.employee_id.contract_id.resource_calendar_id.id
            period_id = (
                summary_line_record.att_summary_id.period.id
                if summary_line_record.att_summary_id.period else False
            )
            for leave in leaves:
                overlap_start = max(leave.request_date_from, period_start)
                overlap_end = min(leave.request_date_to, period_end)
                days_in_period = (overlap_end - overlap_start).days + 1 if overlap_end >= overlap_start else 0
                leave_day_vals.append({
                    'date_from': leave.date_from,
                    'date_to': leave.date_to,
                    'number_of_days': days_in_period,
                    'leave_type_id': leave.holiday_status_id.id,
                    'leave_id': leave.id,
                    'att_summary_line_id': att_summary_line_id,
                })
                current_date = overlap_start
                while current_date <= overlap_end:
                    leave_attendance_vals.append({
                        'duty_date': current_date,
                        'status': 'leave',
                        'employee_id': employeeId,
                        'period_id': period_id,
                        'work_calendar_id': work_calendar_id,
                        'att_summary_line_id': att_summary_line_id,
                        'remarks': leave.holiday_status_id.name,
                    })
                    current_date += datetime.timedelta(days=1)
            if leave_day_vals:
                self.env['hr.attendance.leave.day'].create(leave_day_vals)
            if leave_attendance_vals:
                attendance_line_pool.create(leave_attendance_vals)

            ############## Create Holiday Without Work Attendance Lines ######################
            if hasattr(attSummaryLine, 'holiday_without_work_list') and attSummaryLine.holiday_without_work_list:
                attendance_line_pool.create([
                    {
                        'duty_date': holiday_date,
                        'status': 'holiday_off',
                        'employee_id': employeeId,
                        'period_id': period_id,
                        'work_calendar_id': work_calendar_id,
                        'att_summary_line_id': att_summary_line_id,
                    }
                    for holiday_date in attSummaryLine.holiday_without_work_list
                ])

        # Set Unpaid Leaves
        self._create_unpaid_leave_attendance_lines(attSummaryLine, summary_line_record)
        # Set short tours and leaves
        self._set_short_leaves(return_res.attendance_lines)
        self._set_short_tours(return_res.attendance_lines)
        # calculate scheduled work hours
        self._calculate_scheduled_work_hours(return_res.attendance_lines)
        # Calculate late hours
        self._calculate_late_and_early_minutes(return_res.attendance_lines)

        return return_res

    def _check_short_tour(self, duty_start, check_in, employee_id):
        start_of_day = duty_start.replace(hour=0, minute=0, second=0, microsecond=0)
        check_in_with_tz = check_in + timedelta(hours=6)

        tour_domain = [
            ('state', '=', 'validate'),
            ('employee_id', '=', employee_id.id),
            ('span_of_tour', '=', 'short'),
            ('short_tour_time_from', '>=', start_of_day),
            ('short_tour_time_to', '<=', check_in_with_tz),
        ]
        tour_ids = self.env['hr.employee.tour'].search(tour_domain)
        
        return tour_ids

    def _check_short_leave(self, duty_start, employee_id):
        # Look for short leave (non-daily leave) on this date
        start_of_day = duty_start.date()

        short_leaves = self.env['hr.leave'].search([
            ('employee_id', '=', employee_id.id),
            ('date_from', '<=', start_of_day),
            ('date_to', '>=', start_of_day),
            ('state', '=', 'validate'),  # Only validate state
            ('holiday_status_id.request_unit', '!=', 'day'),  # Not full day leave
        ])

        return short_leaves

    def _set_short_tours(self, attendance_lines):
        for attendance_line in attendance_lines:
            start_of_day = datetime.datetime.combine(attendance_line.duty_date, datetime.time.min)
            end_of_day = datetime.datetime.combine(attendance_line.duty_date, datetime.time.max)

            short_tour_ids = self._check_short_tour(start_of_day, end_of_day, attendance_line.employee_id)
            for tour_id in short_tour_ids:
                if tour_id.id not in attendance_line.short_tour_ids.ids:
                    attendance_line.short_tour_ids = [(4, tour_id.id)]

    def _set_short_leaves(self, attendance_lines):
        for attendance_line in attendance_lines:
            start_of_day = datetime.datetime.combine(attendance_line.duty_date, datetime.time.min)

            short_leave_ids = self._check_short_leave(start_of_day, attendance_line.employee_id)
            for short_leave_id in short_leave_ids:
                if short_leave_id.id not in attendance_line.short_leave_ids.ids:
                    attendance_line.short_leave_ids = [(4, short_leave_id.id)]

    def _calculate_scheduled_work_hours(self, attendance_lines):
        for attendance_line in attendance_lines:
            adjusted_scheduled_work_hours = 0.0

            if attendance_line.duty_start and attendance_line.duty_end:
                adjusted_scheduled_work_hours = (attendance_line.duty_end - attendance_line.duty_start).total_seconds() / 3600

                if attendance_line.work_calendar_id:
                    adjusted_scheduled_work_hours -= attendance_line.work_calendar_id.daily_break_hours

                if attendance_line.short_tour_ids:
                    total_short_tour_hours = 0.0

                    for tour in attendance_line.short_tour_ids:
                        tour_duration_seconds = (tour.short_tour_time_to - tour.short_tour_time_from).total_seconds()
                        tour_duration_hours = tour_duration_seconds / 3600.0
                        total_short_tour_hours += tour_duration_hours
                    
                    adjusted_scheduled_work_hours -= total_short_tour_hours

                if attendance_line.short_leave_ids:
                    total_short_leave_hours = sum(attendance_line.short_leave_ids.mapped('number_of_hours_display'))

                    adjusted_scheduled_work_hours -= total_short_leave_hours

            attendance_line.scheduled_work_hours = adjusted_scheduled_work_hours if adjusted_scheduled_work_hours > 0 else 0.0

    def _calculate_early_out_minutes(self, check_out, duty_end, short_tour_ids, short_leave_ids):
        """
        Calculate early out minutes based on required parameters.
        
        Logic:
        1. If no short tour/leave ends after checkout: early out = duty_end - check_out
        2. If short tour/leave ends after checkout: early out = tour/leave_start - check_out
        
        :param check_out: datetime - Employee's actual check out time
        :param duty_end: datetime - Scheduled duty end time
        :param short_tour_ids: recordset - Short tours for the day
        :param short_leave_ids: recordset - Short leaves for the day
        :return: float - early out minutes (0 if no early out)
        """
        early_minutes = 0.0
        
        # Only calculate if we have both check_out and duty_end (scheduled day)
        if duty_end and check_out:
            if check_out < duty_end:
                adjusted_duty_end = duty_end
                
                # Find tours that end after checkout
                tours_ending_after_checkout = short_tour_ids.filtered(
                    lambda t: t.short_tour_time_to > check_out and t.state == 'validate'
                )
                
                # Find leaves that end after checkout  
                leaves_ending_after_checkout = short_leave_ids.filtered(
                    lambda l: l.date_to > check_out and l.state == 'validate'
                )
                
                # If any tour or leave ends after checkout, adjust duty_end to earliest start time
                if tours_ending_after_checkout or leaves_ending_after_checkout:
                    earliest_start_times = []
                    
                    # Get earliest start time from tours
                    if tours_ending_after_checkout:
                        earliest_start_times.extend(tours_ending_after_checkout.mapped('short_tour_time_from'))
                    
                    # Get earliest start time from leaves
                    if leaves_ending_after_checkout:
                        earliest_start_times.extend(leaves_ending_after_checkout.mapped('date_from'))
                    
                    # Use the earliest start time
                    if earliest_start_times:
                        adjusted_duty_end = min(earliest_start_times)
                
                # Calculate early out minutes
                if check_out < adjusted_duty_end:
                    early_minutes = (adjusted_duty_end - check_out).total_seconds() / 60
        
        return early_minutes

    def _set_remarks(self, attendance_line):
        # Late
        if attendance_line.late_minutes > 0:
            if attendance_line.remarks:
                attendance_line.remarks += f', Late'
            else:
                attendance_line.remarks = f'Late'
        # Early Out
        if attendance_line.early_minutes > 0:
            if attendance_line.remarks:
                attendance_line.remarks += f', Early Out'
            else:
                attendance_line.remarks = f'Early Out'
        # Short Tour
        if attendance_line.short_tour_ids:
            if attendance_line.remarks:
                attendance_line.remarks += f', Short Tour'
            else:
                attendance_line.remarks = f'Short Tour'
        # Short Leave
        if attendance_line.short_leave_ids:
            if attendance_line.remarks:
                attendance_line.remarks += f', Short Leave'
            else:
                attendance_line.remarks = f'Short Leave'

    def _calculate_late_and_early_minutes(self, attendance_lines):
        late_day_pool = self.env['hr.attendance.late.day']

        late_day_vals = []
        policy_cache = {}

        for attendance_line in attendance_lines:
            attendance_line.late_minutes = 0
            late_minutes = 0
            emp_id = attendance_line.employee_id.id
            if emp_id not in policy_cache:
                applicable_policies = self.env['hr.employee'].get_late_attendance_policies(emp_id=emp_id)
                policy_cache[emp_id] = self.env['hr.late.attendance.policy'].search(
                    [('id', 'in', applicable_policies)]
                )
            policy_ids = policy_cache[emp_id]
            late_days = {}
            # have duty_start, check_in meaning it is a scheduled day
            if attendance_line.duty_start and attendance_line.check_in:
                if attendance_line.check_in > attendance_line.duty_start:
                    adjusted_check_in = attendance_line.check_in
                    adjusted_duty_start = attendance_line.duty_start

                    # Pick latest ending tour
                    tour_id = attendance_line.short_tour_ids.filtered(
                        lambda t: t.short_tour_time_from <= adjusted_duty_start and 
                                t.short_tour_time_to >= adjusted_duty_start and
                                t.state == 'validate'
                    ).sorted(lambda t: t.short_tour_time_to, reverse=True)[:1]
                    if tour_id:
                        if tour_id.short_tour_time_from <= adjusted_duty_start:
                            adjusted_duty_start = tour_id.short_tour_time_to

                    # Pick latest ending leave
                    short_leave_id = short_leave_id = attendance_line.short_leave_ids.filtered(
                        lambda l: l.date_from <= adjusted_duty_start and 
                                l.date_to >= adjusted_duty_start and
                                l.state == 'validate'
                    ).sorted(lambda l: l.date_to, reverse=True)[:1]
                    if short_leave_id:
                        if short_leave_id.date_from <= adjusted_duty_start:
                            adjusted_duty_start = short_leave_id.date_to

                    if adjusted_check_in > adjusted_duty_start:
                        late_minutes = (adjusted_check_in - adjusted_duty_start).total_seconds() / 60

                    if late_minutes > 0:
                        match_time = 0

                        for policy in policy_ids:
                            if not late_days.get(policy.id, False):
                                late_days[policy.id] = 0

                            match_time += policy.grace_time
                            
                            # If within grace period, check if policy allows grace for this day
                            if match_time >= late_minutes:
                                if policy.everyday:
                                    # Everyday policy - always allow grace time
                                    late_minutes = 0
                                    break
                                else:
                                    # Limited days policy - check if still within allowed days
                                    if policy.number_of_days > late_days[policy.id]:
                                        # Still within allowed days - NOT LATE (grace time applies)
                                        late_minutes = 0
                                        late_days[policy.id] = late_days[policy.id] + 1
                                        break
                    attendance_line.late_minutes = late_minutes

                    # TEMPORARY CODE TO ADD LATE DAYS TO THE MODEL hr.attendance.late.day
                    if late_minutes > 0 and attendance_line.att_summary_line_id:
                        late_day_vals.append({
                            'date': attendance_line.duty_date,
                            'schedule_time_start': attendance_line.duty_start,
                            'schedule_time_end': attendance_line.duty_end,
                            'check_in': attendance_line.check_in,
                            'check_out': attendance_line.check_out,
                            'duration': attendance_line.work_hours,
                            'late_checkin': late_minutes,
                            'working_hours': attendance_line.work_hours,
                            'att_summary_line_id': attendance_line.att_summary_line_id.id
                        })

            # Calculate early out minutes (no grace time applied).
            # Checkout-only leftover punches are not an early-out from the inherited overnight.
            if attendance_line.check_in:
                early_minutes = self._calculate_early_out_minutes(
                    attendance_line.check_out,
                    attendance_line.duty_end,
                    attendance_line.short_tour_ids,
                    attendance_line.short_leave_ids
                )
            else:
                early_minutes = 0.0
            attendance_line.early_minutes = early_minutes

            self._set_remarks(attendance_line)
                        
        # Create late day records
        if late_day_vals:
            late_day_pool.create(late_day_vals)
            
            # Recalculate deduction_days for affected summary lines
            # Get unique summary line IDs that had late days created
            summary_line_ids = set([ldv['att_summary_line_id'] for ldv in late_day_vals])
            
            # Recalculate deduction_days for each summary line
            deductionRule = self.getLateSalaryDeductionRule()
            summary_line_pool = self.env['hr.attendance.summary.line']
            
            for summary_line_id in summary_line_ids:
                summary_line = summary_line_pool.browse(summary_line_id)
                if summary_line.exists():
                    # Count late days from database records
                    late_days_count = len(summary_line.late_days)
                    
                    if deductionRule == 0:
                        deduction_days = 0
                    else:
                        deduction_days = int(late_days_count / deductionRule)
                    
                    # Update deduction_days
                    summary_line.write({'deduction_days': deduction_days})

    def _create_unpaid_leave_attendance_lines(self, attSummaryLine, summary_line_record):
        """Create hr.attendance.line records for unpaid leaves"""
        if not hasattr(attSummaryLine, 'unpaid_leave_list') or not attSummaryLine.unpaid_leave_list:
            return

        attendance_line_pool = self.env['hr.attendance.line']

        # Get employee and summary line IDs from the record
        employeeId = summary_line_record.employee_id.id
        att_summary_line_id = summary_line_record.id

        # Get work calendar info for unpaid leave lines
        work_calendar_id = False
        if summary_line_record.employee_id.contract_id and summary_line_record.employee_id.contract_id.resource_calendar_id:
            work_calendar_id = summary_line_record.employee_id.contract_id.resource_calendar_id.id

        # Get period info for unpaid leave lines
        period_id = summary_line_record.att_summary_id.period.id if summary_line_record.att_summary_id.period else False

        unpaid_vals = []
        for unpaid_leave_date in attSummaryLine.unpaid_leave_list:
            # Convert datetime to date if needed
            if isinstance(unpaid_leave_date, datetime.datetime):
                duty_date = unpaid_leave_date.date()
            else:
                duty_date = unpaid_leave_date
            unpaid_vals.append({
                'duty_date': duty_date,
                'status': 'unpaid_leave',
                'employee_id': employeeId,
                'period_id': period_id,
                'work_calendar_id': work_calendar_id,
                'remarks': 'Leave without Pay',
                'att_summary_line_id': att_summary_line_id,
            })
        if unpaid_vals:
            attendance_line_pool.create(unpaid_vals)

    def getExtraOT(self, startDate, endDate, employeeId):

        startDateTime = startDate + datetime.timedelta(seconds=1)
        endDateTime = endDate + datetime.timedelta(hours=23, minutes=59)

        self._cr.execute(self.getExtraOTQuery, (startDateTime, endDateTime, employeeId))
        get_query_extra_ot = self._cr.fetchone()

        get_extra_ot = get_query_extra_ot[0]
        if get_extra_ot:
            return get_extra_ot
        else:
            return 0

    def getOTRequestData(self, startDate, endDate, employeeId):
        """
        Get OT request data from hr.ot.requisition for the given employee and date range
        """
        startDateTime = startDate + datetime.timedelta(seconds=1)
        endDateTime = endDate + datetime.timedelta(hours=23, minutes=59)

        ot_requests = self.env['hr.ot.requisition'].search([
            ('employee_id', '=', employeeId),
            ('state', '=', 'approved'),
            ('from_datetime', '>=', startDateTime),
            ('to_datetime', '<=', endDateTime),
        ])

        return ot_requests

    def getJoiningDate(self, startDate, endDate, employeeIds):
        query = """SELECT 
                        initial_employment_date, id 
                   FROM 
                        hr_employee
                   WHERE 
                        initial_employment_date > %s AND initial_employment_date <= %s AND id IN %s"""
        self._cr.execute(query, (self.getStrFromDate(startDate), self.getStrFromDate(endDate), tuple(employeeIds)))
        query_res = self._cr.fetchall()
        query_res_map = {}
        for i, line in enumerate(query_res):
            query_res_map[line[1]] = line[0]

        return query_res_map

    def getLateSalaryDeductionRule(self):

        query = """SELECT 
                         late_salary_deduction_rule
                    FROM
                         res_config_settings 
                    order by id desc limit 1"""

        self._cr.execute(query, (tuple([])))
        deduction_rule_value = self._cr.fetchone()

        if not deduction_rule_value:
            return 0

        return deduction_rule_value[0]

    def getAccountPeriodDate(self, summaryId):
        self._cr.execute(self.period_query, (summaryId,))
        accountPeriod = self._cr.fetchall()
        if accountPeriod:
            result = {
                'startDate': self.getDateFromStr(accountPeriod[0][0]),
                'endDate': self.getDateFromStr(accountPeriod[0][1])
            }

            return result

    def getStrFromDate(self, date):
        return date.strftime('%Y.%m.%d')

    def getDateTimeFromStr(self, dateStr):
        if not dateStr:
            return None
        if isinstance(dateStr, datetime.datetime):
            return dateStr.replace(microsecond=0)
        return datetime.datetime.strptime(str(dateStr)[:19], "%Y-%m-%d %H:%M:%S")

    def convertDateTime(self, dateStr):
        if dateStr:
            return dateStr + timedelta(hours=-6)

    def convertStrDateTime(self, dateStr):
        if dateStr:
            return dateStr + timedelta(hours=-6)

    def getDateFromStr(self, dateStr):
        if dateStr:
            return datetime.datetime.strptime(str(dateStr), "%Y-%m-%d")
        else:
            return datetime.datetime.now()

    WEEKEND_PUNCH_STATUSES = ('weekend', 'weekend_off', 'holiday', 'holiday_off')
    WEEKEND_PUNCH_STATUS_LABELS = {
        'weekend': 'Weekend Work',
        'weekend_off': 'Weekend',
        'holiday': 'Public Holiday Work',
        'holiday_off': 'Public Holiday',
    }

    def _format_hour_minute(self, value, as_utc=True):
        if not value:
            return ''
        local_dt = value
        if as_utc:
            local_dt = fields.Datetime.context_timestamp(self, value)
        return '%s.%02d' % (local_dt.hour, local_dt.minute)

    def _company_short_name(self, company):
        if not company:
            return ''
        return getattr(company, 'short_code', None) or company.name or ''

    def _raw_attendance_for_local_date(self, employee_id, duty_date):
        """Attendances whose local check-in date equals the weekend/holiday duty date."""
        start_utc = datetime.datetime.combine(duty_date, datetime.time.min) - timedelta(hours=6)
        end_utc = start_utc + timedelta(days=1)
        return self.env['hr.attendance'].search([
            ('employee_id', '=', employee_id),
            ('check_in', '>=', start_utc),
            ('check_in', '<', end_utc),
        ], order='check_in asc')

    @api.model
    def get_weekend_punch_report_data(self, start_date, end_date, employee_ids):
        """Weekend / applicable PH days that have punches, from attendance summary."""
        if isinstance(start_date, str):
            start_date = fields.Date.from_string(start_date)
        if isinstance(end_date, str):
            end_date = fields.Date.from_string(end_date)
        if not start_date or not end_date or not employee_ids:
            return []

        att_utility_pool = self.env['attendance.utility']
        start_datetime = datetime.datetime.combine(start_date, datetime.time.min)
        end_datetime = datetime.datetime.combine(end_date, datetime.time.max)
        day = datetime.timedelta(days=1)
        employees = self.env['hr.employee'].browse(employee_ids).exists()
        empJoiningDateMap = self.getJoiningDate(start_datetime, end_datetime, employees.ids)
        rows = []

        for employee in employees:
            operating_unit_id = employee.default_operating_unit_id.id
            summary_data = self.get_summary_data(
                employee.id, start_datetime, end_datetime, operating_unit_id,
                att_utility_pool, empJoiningDateMap
            )
            attendance_lines = summary_data.attendance_lines if summary_data else self.env['hr.attendance.line']
            dutyTimeMap = None

            for line in attendance_lines:
                if line.status not in self.WEEKEND_PUNCH_STATUSES:
                    continue
                if not line.duty_date or not (start_date <= line.duty_date <= end_date):
                    continue

                raw_atts = self._raw_attendance_for_local_date(employee.id, line.duty_date)
                if not raw_atts:
                    continue
                in_times = [att.check_in for att in raw_atts if att.check_in]
                out_times = [att.check_out for att in raw_atts if att.check_out]
                check_in = min(in_times) if in_times else False
                check_out = max(out_times) if out_times else False
                if not check_in:
                    continue

                schedule_start = line.duty_start
                schedule_end = line.duty_end
                schedule_start_display = self._format_hour_minute(schedule_start)
                schedule_end_display = self._format_hour_minute(schedule_end)
                if not schedule_start or not schedule_end:
                    if dutyTimeMap is None:
                        dutyTimeMap = att_utility_pool.getDutyTimeByEmployeeId(
                            employee.id, start_datetime - day, end_datetime + day
                        )
                    curr_dt = datetime.datetime.combine(line.duty_date, datetime.time.min)
                    inherited = att_utility_pool.createDutyTimeForCurrentDate(
                        dutyTimeMap.get(att_utility_pool.getStrFromDate(curr_dt - day)),
                        curr_dt
                    )
                    if inherited:
                        if not schedule_start:
                            schedule_start_display = self._format_hour_minute(
                                inherited.startDutyTime, as_utc=False
                            )
                        if not schedule_end:
                            schedule_end_display = self._format_hour_minute(
                                inherited.endDutyTime, as_utc=False
                            )

                department = employee.department_id
                rows.append({
                    'date': str(line.duty_date),
                    'day_of_week': line.duty_date.strftime('%A') if line.duty_date else '',
                    'id': employee.identification_id or '',
                    'name': employee.name or '',
                    'department': department.name if department else '',
                    'designation': employee.job_id.name if employee.job_id else '',
                    'work_location': employee.work_location_id.name if employee.work_location_id else '',
                    'in_time': self._format_hour_minute(check_in),
                    'out_time': self._format_hour_minute(check_out),
                    'schedule_start': schedule_start_display,
                    'schedule_end': schedule_end_display,
                    'status': self.WEEKEND_PUNCH_STATUS_LABELS.get(line.status, line.status),
                    'note': 'PH' if line.status in ('holiday', 'holiday_off') else 'W',
                    'company': self._company_short_name(employee.company_id),
                    'dept_seq': department.sequence if department else 9999,
                    'dept_name': department.name if department else 'zzzz',
                    'emp_seq': getattr(employee, 'employee_sequence', 0) or 0,
                    'emp_name': employee.name or '',
                })

        rows.sort(key=lambda row: (
            row['company'],
            row['dept_seq'],
            row['dept_name'],
            row['emp_seq'],
            row['emp_name'],
            row['date'],
        ))
        return rows

    ############################# Utility Methods ####################################################################

class Shift(object):
    def __init__(self, effectiveDtStr=None, effectiveDtEnd=None, shiftId=None, shiftLines=None):
        self.effectiveDtStr = effectiveDtStr
        self.effectiveDtEnd = effectiveDtEnd
        self.shiftId = shiftId
        self.shiftLines = shiftLines

class ShiftLine(object):
    def __init__(self, weekDay=None, startTime=None, endTime=None, isot=None, otStartTime=None, otEndTime=None,
                 graceTime=None):
        self.weekDay = int(weekDay)
        self.startTime = startTime
        self.endTime = endTime
        self.isot = isot
        self.otStartTime = otStartTime
        self.otEndTime = otEndTime
        self.graceTime = graceTime

class DutyTime(object):
    def __init__(self, startDutyTime=None, endDutyTime=None, isot=None, otStartDutyTime=None, otEndDutyTime=None,
                 graceTime=None):
        self.startDutyTime = startDutyTime
        self.endDutyTime = endDutyTime
        self.endActualDutyTime = endDutyTime
        self.isot = isot
        self.otStartDutyTime = otStartDutyTime
        self.otEndDutyTime = otEndDutyTime
        self.graceTime = graceTime * 60
        if isot is True:
            self.dutyMinutes = (endDutyTime - startDutyTime).total_seconds() / 60
            self.otDutyMinutes = (otEndDutyTime - otStartDutyTime).total_seconds() / 60
            self.endActualDutyTime = otEndDutyTime
        else:
            self.dutyMinutes = (endDutyTime - startDutyTime).total_seconds() / 60
            self.otDutyMinutes = 0