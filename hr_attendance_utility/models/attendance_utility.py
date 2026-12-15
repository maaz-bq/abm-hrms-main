import datetime
import logging
from datetime import timedelta

from odoo import fields, models
from pytz import timezone

from . import utility_class
from . import utility_class as uc

_logger = logging.getLogger(__name__)


# from utility_class import Shift, ShiftLine, DutyTime, TempLateTime, Employee


class AttendanceUtility(models.TransientModel):
    _name = "attendance.utility"
    _description = "Attendance Utility"
    # _auto = False

    employee_shift_history_query = """SELECT effective_from, shift_id
                                    FROM hr_shifting_history
                                    WHERE employee_id = %s AND (%s BETWEEN effective_from AND effective_end
                                    OR %s BETWEEN effective_from AND effective_end
                                    OR (%s <= effective_from AND effective_end <= %s))
                                    ORDER BY effective_from ASC"""

    daily_attendance_query = """SELECT (check_in + interval '6h') AS check_in, (check_out + interval '6h') AS check_out, worked_hours
                                        FROM hr_attendance
                                      WHERE employee_id = %s AND check_in between %s and %s AND (check_out IS NULL OR check_out > %s)
                                      ORDER BY check_in ASC LIMIT 1"""

    # alter_attendance_query = """SELECT (check_in + interval '6h') AS check_in,
    #                                 (check_out + interval '6h') AS check_out,
    #                                 worked_hours, 1 AS att_type
    #                                 FROM hr_attendance
    #                             WHERE (check_in BETWEEN %s AND %s) AND (check_out BETWEEN %s AND %s) AND employee_id = %s
    #                             UNION
    #                             SELECT (check_in + interval '6h') AS check_in,
    #                                (check_out + interval '6h') AS check_out,
    #                                0 AS worked_hours, 2 AS att_type
    #                             FROM hr_manual_attendance
    #                             WHERE state = 'validate' AND sign_type = 'both' AND
    #                                   (check_in BETWEEN %s AND %s) AND (check_out BETWEEN %s AND %s) AND employee_id = %s
    #                             ORDER BY check_in, att_type ASC"""
    alter_attendance_query = """SELECT (check_in + interval '6h') AS check_in, 
                                        (check_out + interval '6h') AS check_out, 
                                        worked_hours, 1 AS att_type
                                        FROM hr_attendance
                                    WHERE (check_in BETWEEN %s AND %s) AND (check_out BETWEEN %s AND %s) AND employee_id = %s
                                    ORDER BY check_in, att_type ASC"""

    error_attendance_for_management_emp = """SELECT 
                                                (check_in + interval '6h') AS check_in, 
                                                (check_out + interval '6h') AS check_out
                                              FROM hr_attendance
                                              WHERE 	
                                                employee_id = %s AND
                                                ((
                                                (check_out = NULL AND DATE(check_in + interval '6h') = DATE(%s)) OR
                                                (DATE(check_out + interval '6h') = DATE(%s))
                                                ) OR (
                                                (check_in = NULL AND DATE(check_out + interval '6h') = DATE(%s)) OR
                                                (DATE(check_in + interval '6h') = DATE(%s))
                                                ))
                                               ORDER BY CASE 
                                                WHEN(check_in IS NOT NULL) THEN check_in 
                                                WHEN(check_out IS NOT NULL) THEN check_out END ASC"""

    def getDutyTimeByEmployeeId(self, employeeId, preStartDate, postEndDate):
        # Getting Shift Ids for an employee
        self._cr.execute(self.employee_shift_history_query,
                         (employeeId, preStartDate, postEndDate, preStartDate, postEndDate))
        calendarList = self._cr.fetchall()
        shiftList = self.getShiftList(calendarList, postEndDate)
        dutyTimeMap = self.buildDutyTime(preStartDate, postEndDate, shiftList)
        # self.printDutyTime(preStartDate, postEndDate, dutyTimeMap)
        return dutyTimeMap

    def getHolidayAlwByEmployee(self, employeeID, fromDate, toDate):
        result = {}

        # lines = self.env['hr.holiday.allowance.line'].search([('emp_allowance_date', '>=', fromDate),
        #                                                       ('emp_allowance_date', '<=', toDate),
        #                                                       ('state', '=', 'approved'),
        #                                                       ('employee_id', '=', employeeID)])
        # if lines:
        #     for l in lines:
        #         result[l.emp_allowance_date] = True

        return result

    def isSetRosterByEmployeeId(self, employeeId, preStartDate, postEndDate):
        # Getting Shift Ids for an employee
        self._cr.execute(self.employee_shift_history_query,
                         (employeeId, preStartDate, postEndDate, preStartDate, postEndDate))
        calendarList = self._cr.fetchall()
        if calendarList:
            return True
        else:
            return False

    def buildAlterDutyTime(self, startDate, endDate, employeeId):
        att_query = """SELECT alter_date, (duty_start+ interval '6h') AS duty_start,
                        (duty_end+ interval '6h') AS duty_end,
                        is_included_ot, (ot_start+ interval '6h') AS ot_start,
                         (ot_end+ interval '6h') AS ot_end, grace_time
                        FROM hr_shift_alter
                        WHERE employee_id = %s AND state = 'approved' AND
                        alter_date BETWEEN %s AND %s
                        ORDER BY alter_date ASC"""
        self._cr.execute(att_query, (employeeId, startDate, endDate))
        alterLines = self._cr.fetchall()
        alterTimeMap = {}
        for i, alter in enumerate(alterLines):
            alterTimeMap[self.getStrFromDate(self.getDateFromStr(alter[0]))] = utility_class.DutyTime(
                self.getDateTimeFromStr(alter[1]),
                self.getDateTimeFromStr(alter[2]),
                alter[3], self.getDateTimeFromStr(alter[4]),
                self.getDateTimeFromStr(alter[5]), alter[6])

        return alterTimeMap

    def getDailyAttByDateAndUnit(self, requestedDate, operating_unit_id):
        att_query = """SELECT employee_id, MIN(check_in) + interval '6h' AS check_in FROM hr_attendance att
                        JOIN hr_employee emp ON emp.id = att.employee_id
                        WHERE duty_date = %s AND emp.operating_unit_id = %s
                        GROUP BY employee_id ORDER BY employee_id"""
        self._cr.execute(att_query, (requestedDate, operating_unit_id))
        attLines = self._cr.fetchall()
        employeeAttMap = {}
        for i, att in enumerate(attLines):
            employeeAttMap[att[0]] = self.getDateTimeFromStr(att[1])

        return employeeAttMap

    def getDailyAttByDateAndDept(self, requestedDate, dept_id):
        att_query = """SELECT employee_id, MIN(check_in) + interval '6h' AS check_in FROM hr_attendance att
                        JOIN hr_employee emp ON emp.id = att.employee_id
                        WHERE duty_date = %s AND emp.department_id = %s
                        GROUP BY employee_id ORDER BY employee_id"""
        self._cr.execute(att_query, (requestedDate, dept_id))
        attLines = self._cr.fetchall()
        employeeAttMap = {}
        for i, att in enumerate(attLines):
            employeeAttMap[att[0]] = self.getDateTimeFromStr(att[1])

        return employeeAttMap

    def buildAlterDutyTimeForDailyAtt(self, startDate, endDate, employeeId):
        att_query = """SELECT alter_date, (duty_start+ interval '6h') AS duty_start,
                        (duty_end+ interval '6h') AS duty_end,
                        is_included_ot, (ot_start+ interval '6h') AS ot_start,
                         (ot_end+ interval '6h') AS ot_end, grace_time
                        FROM hr_shift_alter
                        WHERE employee_id = %s AND state = 'approved' AND
                        alter_date BETWEEN %s AND %s
                        ORDER BY alter_date ASC"""
        self._cr.execute(att_query, (employeeId, startDate, endDate))
        alterLines = self._cr.fetchall()
        alterTimeMap = {}
        for i, alter in enumerate(alterLines):
            alterTimeMap[self.getStrFromDate(self.getDateTimeFromStr(alter[1]).date())] = utility_class.DutyTime(
                self.getDateTimeFromStr(alter[1]),
                self.getDateTimeFromStr(alter[2]),
                alter[3], self.getDateTimeFromStr(alter[4]),
                self.getDateTimeFromStr(alter[5]), alter[6])

        return alterTimeMap

    def printDutyTime(self, preStartDate, postEndDate, dutyTimeMap):
        day = datetime.timedelta(days=1)
        print(">>>>>>>>>>>>>>>>>> For Test Data >>>>>>>>>>>>>>>>>")
        while preStartDate <= postEndDate:
            dt = dutyTimeMap.get(preStartDate.strftime('%Y.%m.%d'))
            if dt:
                print(
                    preStartDate.strftime('%Y.%m.%d'), "Start:", dt.startDutyTime.strftime('%Y.%m.%d-%H:%M:%S'), "End:",
                    dt.endDutyTime.strftime('%Y.%m.%d-%H:%M:%S'), "Diff:", dt.dutyMinutes / 60, dt.graceTime)
            preStartDate = preStartDate + day
        print(">>>>>>>>>>>>>>>>>> End For Test Data >>>>>>>>>>>>>>>>>")

    def getAttendanceDataForDailyAtt(self, dutyTimeMap, employeeId, preStartDate, postEndDate):
        dutyTime_s = dutyTimeMap.get(self.getStrFromDate(preStartDate))
        if dutyTime_s:
            att_time_pre_end = dutyTime_s.endDutyTime
        else:
            att_time_pre_end = preStartDate + timedelta(hours=23)

        dutyTime_e = dutyTimeMap.get(self.getStrFromDate(postEndDate))
        if dutyTime_e:
            att_time_post_start = dutyTime_e.startDutyTime
            att_time_post_end = dutyTime_e.endDutyTime
        else:
            att_time_post_start = postEndDate + timedelta(hours=1)
            att_time_post_end = postEndDate + timedelta(hours=1)

        self._cr.execute(self.daily_attendance_query,
                         (employeeId, att_time_pre_end, att_time_post_end, att_time_post_start))

        attendance_data = self._cr.fetchall()

        return attendance_data

    def getAttendanceListByAlterDay(self, alterDayDutyTime, day, dutyTimeMap, employeeId):
        attendanceDayList = []

        preEndActualDutyTime = self.convertDateTime(alterDayDutyTime.startDutyTime - timedelta(hours=4))
        endActualDuty = self.convertDateTime(alterDayDutyTime.endActualDutyTime)
        startDutyTime = self.convertDateTime(alterDayDutyTime.startDutyTime)
        nextStartDutyTime = self.convertDateTime(alterDayDutyTime.endActualDutyTime + timedelta(hours=4))

        self._cr.execute(self.alter_attendance_query,
                         (preEndActualDutyTime, endActualDuty, startDutyTime, nextStartDutyTime, employeeId))
        attendance_line = self._cr.fetchall()

        for i, attendance in enumerate(attendance_line):
            att_check_in = attendance[0]
            att_check_out = attendance[1]

            chk_in = self.getDateTimeFromStr(att_check_in)
            chk_out = self.getDateTimeFromStr(att_check_out)

            # Adjust Check_in Check_out time within atutomated, manual and short leave
            if i > 0 and attendance[3] > 1:
                pre_chk_out = self.getDateTimeFromStr(attendance_line[i - 1][1])
                if pre_chk_out > chk_in:
                    chk_in = pre_chk_out
                    att_check_in = attendance_line[i - 1][1]

            if i < (len(attendance_line) - 1) and attendance[3] > 1:
                next_chk_in = self.getDateTimeFromStr(attendance_line[i + 1][0])
                if next_chk_in < chk_out:
                    chk_out = next_chk_in
                    att_check_out = attendance_line[i + 1][0]

            duration = (chk_out - chk_in).total_seconds() / 60 / 60
            attendanceDayList.append(uc.TempLateTime(att_check_in, att_check_out, duration))
        return attendanceDayList

    def getErrorAttendanceListByDay(self, employeeId, currDate, day, dutyTimeMap):

        previousDayDutyTime = self.getPreviousDutyTime(currDate - day, dutyTimeMap)
        nextDayDutyTime = self.getNextDutyTime(currDate + day, dutyTimeMap)

        self._cr.execute(self.error_attendance_for_management_emp,
                         tuple([employeeId, currDate, currDate, currDate, currDate]))

        attendanceDayList = self._cr.fetchall()
        return attendanceDayList

    def _as_naive_datetime(self, value):
        if not value:
            return None
        if isinstance(value, datetime.datetime):
            return value.replace(microsecond=0)
        return datetime.datetime.strptime(str(value)[:19], "%Y-%m-%d %H:%M:%S")

    def _is_overnight_duty(self, duty_time):
        if not duty_time or not duty_time.startDutyTime or not duty_time.endDutyTime:
            return False
        return duty_time.endDutyTime.date() > duty_time.startDutyTime.date()

    def createDutyTimeForCurrentDate(self, previousDutyTime, currDate):
        """Expected off-day schedule: previous rostered day's duty shifted onto currDate."""
        if not previousDutyTime:
            return None

        import copy
        weekendDutyTime = copy.deepcopy(previousDutyTime)

        start_time = weekendDutyTime.startDutyTime.time()
        end_time = weekendDutyTime.endActualDutyTime.time()

        new_start_duty_time = datetime.datetime.combine(currDate.date(), start_time)
        new_end_duty_time = datetime.datetime.combine(currDate.date(), end_time)
        # Overnight (20:00→05:00): end is next calendar morning, not 05:00 the same day
        if new_end_duty_time <= new_start_duty_time:
            new_end_duty_time = new_end_duty_time + datetime.timedelta(days=1)

        weekendDutyTime.startDutyTime = new_start_duty_time
        weekendDutyTime.endDutyTime = new_end_duty_time
        weekendDutyTime.endActualDutyTime = new_end_duty_time
        weekendDutyTime.dutyMinutes = (new_end_duty_time - new_start_duty_time).total_seconds() / 60

        return weekendDutyTime

    def _collect_attendance_punches(self, attendance_data):
        punches = []
        for attendance in attendance_data:
            check_in = self._as_naive_datetime(attendance[0] if attendance else None)
            check_out = self._as_naive_datetime(attendance[1] if attendance else None)
            if check_in:
                punches.append((check_in, 'in'))
            if check_out:
                punches.append((check_out, 'out'))
        punches.sort(key=lambda punch: punch[0])
        return punches

    def _next_day_start_window(self, currDate, day, dutyTimeMap):
        """Day-shift check-in window of the following roster day, if it is not overnight."""
        next_duty = dutyTimeMap.get(self.getStrFromDate(currDate + day)) if dutyTimeMap else None
        if not next_duty or self._is_overnight_duty(next_duty):
            return None, None
        grace_minutes = next_duty.graceTime or 90
        return (
            next_duty.startDutyTime - timedelta(hours=2),
            next_duty.startDutyTime + timedelta(minutes=grace_minutes),
        )

    def _get_overnight_attendance_for_duty(
            self, attendance_data, currentDaydutyTime, currDate=None, day=None, dutyTimeMap=None,
            unpaired_evening_as_checkout=False):
        """Rebuild overnight in/out from punches, even if hr.attendance is calendar-paired.

        Night 20:00→05:00 often lands as same-day rows (07:xx in, 20:xx out). Duty in
        is the evening punch; duty out is the next morning punch.

        Early evening punches (~17:00) are common when devices pair night work as a
        calendar-day 08→17 row; widen start window to 3h so those count as night in.

        On an off day, an unpaired evening punch that is stored as check_out is leftover
        from that calendar pairing — keep it as check-out instead of a new night check-in.
        """
        punches = self._collect_attendance_punches(attendance_data)
        if not punches:
            return []
        grace_minutes = currentDaydutyTime.graceTime or 90
        # 3h covers early arrivals / mispaired day check-outs used as night check-in
        start_lo = currentDaydutyTime.startDutyTime - timedelta(hours=3)
        start_hi = currentDaydutyTime.startDutyTime + timedelta(minutes=grace_minutes)
        end_anchor = currentDaydutyTime.endActualDutyTime or currentDaydutyTime.endDutyTime
        end_lo = end_anchor - timedelta(hours=3)
        end_hi = end_anchor + timedelta(hours=5)
        in_punches = [punch for punch in punches if start_lo <= punch[0] <= start_hi]
        out_punches = [punch[0] for punch in punches if end_lo <= punch[0] <= end_hi]
        next_lo, next_hi = self._next_day_start_window(currDate, day, dutyTimeMap) if currDate and day else (None, None)
        if next_lo and next_hi:
            out_punches = [
                punch for punch in out_punches
                if not (next_lo <= punch <= next_hi)
            ]
        if not in_punches:
            return []
        check_in = in_punches[0][0]
        check_out = out_punches[-1] if out_punches else None
        if check_out and check_out <= check_in:
            check_out = None
        if (
            not check_out
            and unpaired_evening_as_checkout
            and in_punches[0][1] == 'out'
        ):
            return [uc.TempLateTime(None, check_in, 0)]
        duration = (check_out - check_in).total_seconds() / 3600.0 if check_out else 0
        return [uc.TempLateTime(check_in, check_out, duration)]

    def getAttendanceListByDay(
            self, attendance_data, currDate, currentDaydutyTime, day, dutyTimeMap,
            unpaired_evening_as_checkout=False):

        if self._is_overnight_duty(currentDaydutyTime):
            return self._get_overnight_attendance_for_duty(
                attendance_data, currentDaydutyTime, currDate, day, dutyTimeMap,
                unpaired_evening_as_checkout=unpaired_evening_as_checkout
            )

        attendanceDayList = []
        previousDayDutyTime = self.getPreviousDutyTime(currDate - day, dutyTimeMap)
        nextDayDutyTime = self.getNextDutyTime(currDate + day, dutyTimeMap)

        temp_attendance_data = list(attendance_data)

        for i, attendance in enumerate(attendance_data):

            att_check_in = attendance[0]
            att_check_out = attendance[1]

            chk_in = self.getDateTimeFromStr(att_check_in)
            chk_out = self.getDateTimeFromStr(att_check_out)

            # Adjust Check_in Check_out time within atutomated, manual and short leave
            if i > 0 and attendance[3] > 1:
                pre_chk_out = self.getDateTimeFromStr(attendance_data[i - 1][1])
                if pre_chk_out and pre_chk_out > chk_in:
                    chk_in = pre_chk_out
                    att_check_in = attendance_data[i - 1][1]

            if i < (len(attendance_data) - 1) and attendance[3] > 1:
                next_chk_in = self.getDateTimeFromStr(attendance_data[i + 1][0])
                if chk_out and next_chk_in < chk_out:
                    chk_out = next_chk_in
                    att_check_out = attendance_data[i + 1][0]

            chk_out_limit = nextDayDutyTime.startDutyTime

            if currentDaydutyTime.endActualDutyTime >= nextDayDutyTime.startDutyTime:
                chk_out_limit = currentDaydutyTime.endActualDutyTime + timedelta(hours=4, minutes=30)

            # Handle open attendance (check_out is None)
            if not chk_out:
                if previousDayDutyTime.endActualDutyTime < chk_in < chk_out_limit and chk_in.date() == currentDaydutyTime.startDutyTime.date():
                    duration = 0
                    attendanceDayList.append(uc.TempLateTime(att_check_in, att_check_out, duration))
                    temp_attendance_data.remove(attendance)
            # Handle completed attendance
            elif previousDayDutyTime.endActualDutyTime < chk_in < currentDaydutyTime.endActualDutyTime and \
                    currentDaydutyTime.startDutyTime < chk_out < chk_out_limit:
                duration = (chk_out - chk_in).total_seconds() / 60 / 60
                attendanceDayList.append(uc.TempLateTime(att_check_in, att_check_out, duration))
                temp_attendance_data.remove(attendance)
            # Handle same-day early check-in/check-out (check-out before duty start time)
            elif previousDayDutyTime.endActualDutyTime < chk_in < currentDaydutyTime.endActualDutyTime and \
                    chk_in.date() == chk_out.date() == currDate.date() and \
                    chk_out < currentDaydutyTime.startDutyTime and \
                    chk_out < chk_out_limit:
                duration = (chk_out - chk_in).total_seconds() / 60 / 60
                attendanceDayList.append(uc.TempLateTime(att_check_in, att_check_out, duration))
                temp_attendance_data.remove(attendance)
            # If attendance data is greater then 48 hours from current date (startDate) then call break.
            # Means rest of the attendance date are not illegible for current date. Break condition apply for better optimization
            elif (chk_in - currDate).total_seconds() / 60 / 60 > 48:
                break
        attendance_data = temp_attendance_data
        return attendanceDayList

    def getShiftList(self, calendarList, postEndDate):
        shiftList = []
        day = datetime.timedelta(days=1)

        try:
            for i, calendar in enumerate(calendarList):
                if len(calendarList) == i + 1:
                    # shiftList.append(Shift(self.getDateFromStr(calendarList[i][0]), postEndDate,
                    #                        calendarList[i][1], self.getShiftLines(calendarList[i][1])))
                    shiftList.append(utility_class.Shift(calendarList[i][0], postEndDate,
                                                         calendarList[i][1], self.getShiftLines(calendarList[i][1])))
                else:
                    shiftList.append(
                        utility_class.Shift(calendarList[i][0],
                                            self.getDateFromStr(calendarList[i + 1][0]) - day,
                                            calendarList[i][1], self.getShiftLines(calendarList[i][1])))
        except Exception as e:
            _logger.error(e)
            return shiftList

        return shiftList

    def getShiftLines(self, shiftId):

        cal_att_query = """SELECT dayofweek, hour_from, hour_to,
                            "isIncludedOt", ot_hour_from, ot_hour_to, grace_time
                            FROM
                                resource_calendar_attendance
                            WHERE
                                calendar_id = %s
                            ORDER BY dayofweek ASC, id DESC"""

        self._cr.execute(cal_att_query, (shiftId,))
        shiftLines = self._cr.fetchall()

        daily_shift_break_hours = self.env['resource.calendar'].search([('id', '=', shiftId)],
                                                                       limit=1).daily_break_hours

        shiftLinesMap = {}

        for i, shiftLine in enumerate(shiftLines):
            shiftLinesMap[int(shiftLine[0])] = utility_class.ShiftLine(int(shiftLine[0]), shiftLine[1], shiftLine[2],
                                                                       shiftLine[3],
                                                                       shiftLine[4], shiftLine[5], shiftLine[6],
                                                                       daily_shift_break_hours)
        return shiftLinesMap

    def buildDutyTime(self, preStartDate, postEndDate, shiftList):
        dutyTimeMap = {}

        if not shiftList:
            return dutyTimeMap

        day = datetime.timedelta(days=1)
        while preStartDate <= postEndDate:
            for i, shift in enumerate(shiftList):
                effectiveDtStr = datetime.datetime(shift.effectiveDtStr.year, shift.effectiveDtStr.month,
                                                   shift.effectiveDtStr.day)
                if effectiveDtStr <= preStartDate <= shift.effectiveDtEnd:
                    shiftObj = shift.shiftLines.get(preStartDate.weekday())
                    if shiftObj:

                        # To build normal duty time
                        startTime = shiftObj.startTime
                        endTime = shiftObj.endTime
                        startDutyTime = preStartDate + timedelta(hours=startTime)
                        if startTime >= endTime:
                            endDutyTime = preStartDate + timedelta(hours=endTime + 24)
                        else:
                            endDutyTime = preStartDate + timedelta(hours=endTime)

                        # To build OT duty time
                        otStartDutyTime = 0
                        otEndDutyTime = 0
                        otStartTime = shiftObj.otStartTime
                        otEndTime = shiftObj.otEndTime
                        if shiftObj.isot is True:
                            if startTime >= otStartTime:
                                otStartDutyTime = preStartDate + timedelta(hours=otStartTime + 24)
                            else:
                                otStartDutyTime = preStartDate + timedelta(hours=otStartTime)

                            if startTime >= otEndTime:
                                otEndDutyTime = preStartDate + timedelta(hours=otEndTime + 24)
                            else:
                                otEndDutyTime = preStartDate + timedelta(hours=otEndTime)

                        dutyTimeMap[preStartDate.strftime('%Y.%m.%d')] = utility_class.DutyTime(startDutyTime,
                                                                                                endDutyTime,
                                                                                                shiftObj.isot,
                                                                                                otStartDutyTime,
                                                                                                otEndDutyTime,
                                                                                                shiftObj.graceTime,
                                                                                                shiftObj.daily_break_hours)
                        break
            preStartDate = preStartDate + day
        return dutyTimeMap

    # THIS METHOD IS NOT CURRENTLY IN USE
    # def makeDecisionForADays(self, att_summary, employeeAttMap, currDate, currentDaydutyTime, employee, graceTime,
    #                          todayIsHoliday, compensatoryLeaveMap, oTMap):

    #     employeeId = employee.id
    #     check_in = employeeAttMap.get(employeeId)

    #     if check_in:

    #         isLate = self.isLateByInTime(check_in, currentDaydutyTime, graceTime)

    #         if isLate is True:  # Check Absent OR Late
    #             # Check this day is holiday or personal leave
    #             if self.checkOnHolidays(employeeId, todayIsHoliday, compensatoryLeaveMap, oTMap) is True:
    #                 att_summary["holidays"].append(utility_class.Employee(employee))
    #             elif self.checkOnPersonalLeave(employeeId, currDate) is True:
    #                 att_summary["leave"].append(utility_class.Employee(employee))
    #             elif self.checkShortLeave(employeeId, self.convertDateTime(currentDaydutyTime.startDutyTime)) is True:
    #                 att_summary["short_leave"].append(utility_class.Employee(employee))
    #             elif isLate == True:
    #                 att_summary["late"].append(utility_class.Employee(employee, check_in))

    #         else:
    #             att_summary["on_time_present"].append(utility_class.Employee(employee, check_in))

    #     else:
    #         if self.checkOnHolidays(employeeId, todayIsHoliday, compensatoryLeaveMap, oTMap) is True:
    #             att_summary["holidays"].append(utility_class.Employee(employee))
    #         elif self.checkOnPersonalLeave(employeeId, currDate) is True:
    #             att_summary["leave"].append(utility_class.Employee(employee))
    #         elif self.checkShortLeave(employeeId, self.convertDateTime(currentDaydutyTime.startDutyTime)) is True:
    #             att_summary["short_leave"].append(utility_class.Employee(employee))
    #         else:
    #             att_summary["absent"].append(utility_class.Employee(employee))

    #     return att_summary

    # Get previous duty time. If previous duty time is null that means this day was weekend.
    # Then set a default time at previous day
    def getPreviousDutyTime(self, date, dutyTimeMap):
        previousDayDutyTime = dutyTimeMap.get(self.getStrFromDate(date))
        if previousDayDutyTime:
            return previousDayDutyTime
        else:
            previousDayDutyTime = utility_class.DutyTime(date.replace(hour=22, minute=00),
                                                         date.replace(hour=23, minute=00), False, 0,
                                                         0, 0)
            return previousDayDutyTime

    # Get next duty time. If previous duty time is null that means this day was weekend.
    # Then set a default time at previous day
    def getNextDutyTime(self, date, dutyTimeMap):
        nextDutyTime = dutyTimeMap.get(self.getStrFromDate(date))
        if nextDutyTime:
            return nextDutyTime
        else:
            nextDutyTime = utility_class.DutyTime(date + timedelta(hours=23.9), date + timedelta(hours=23.95), False, 0,
                                                  0, 0)
            return nextDutyTime

    def convertDateTime(self, dateStr):
        if dateStr:
            return dateStr + timedelta(hours=-6)

    def convertStrDateTime(self, dateStr):
        if dateStr:
            return self.getDateTimeFromStr(dateStr) + timedelta(hours=-6)

    def convertStrDateTimeInc(self, dateStr):
        if dateStr:
            return self.getDateTimeFromStr(dateStr) + timedelta(hours=6)

    def getDateTimeFromStr(self, dateStr):
        if dateStr:
            return datetime.datetime.strptime(str(dateStr), "%Y-%m-%d %H:%M:%S")
        else:
            return None

    # Utility Methods
    def getDateFromStr(self, dateStr):
        if dateStr:
            return datetime.datetime.strptime(str(dateStr), "%Y-%m-%d")
        else:
            return datetime.datetime.now()

    def getStrFromDate(self, date):
        return date.strftime('%Y.%m.%d')

    def getStrFromDate2(self, date):
        return date.strftime('%Y-%m-%d')

    def getStrFromDateTime(self, date):
        return date.strftime('%Y-%m-%d %H:%M:%S')

        ### Short Leave Check Method

    def getDateTimeFromDate(self, date):
        return datetime.datetime(date.year, date.month, date.day)

    def checkShortLeave(self, employeeId, datetime_sl):
        # leave_pool = self.env['hr.short.leave'].search([('date_from', '<=', self.getStrFromDateTime(datetime_sl)),
        #                                                 ('date_to', '>=', self.getStrFromDateTime(datetime_sl)),
        #                                                 ('employee_id', '=', employeeId)])
        # if leave_pool:
        #     return True
        # else:
        #     return False
        return False

        ### Short Leave Duration

    def getShortLeaveDuration(self, datetime_sl):
        leave_pool = self.env['hr.short.leave'].search([('date_from', '<=', datetime_sl),
                                                        ('date_to', '>=', datetime_sl)])
        if leave_pool:
            start_dt = fields.Datetime.from_string(leave_pool.date_from)
            finish_dt = fields.Datetime.from_string(leave_pool.date_to)
            diff = finish_dt - start_dt
            mins = float(diff.total_seconds() / 60)
            return mins

    def isLateByInTime(self, check_in, currentDayDutyTime, policy_ids, late_days, employee):
        match_time = 0
        late = True
        
        # Check for short tour (leave with request_unit != 'day') on this date
        adjusted_check_in = check_in
        if check_in > currentDayDutyTime.startDutyTime:
            # Get the date for checking short tours
            check_date = check_in.date()
            
            # Look for short tour (non-daily leave) on this date
            short_leave = self.env['hr.leave'].search([
                ('employee_id', '=', employee.id),
                ('date_from', '<=', check_date),
                ('date_to', '>=', check_date),
                ('state', '=', 'validate'),  # Only validate state
                ('holiday_status_id.request_unit', '!=', 'day'),  # Not full day leave
            ], limit=1)
            
            if short_leave and short_leave.date_from < short_leave.date_to:
                # If short tour exists, use leave start time as check_in time
                adjusted_check_in = short_leave.date_from
        
        if adjusted_check_in > currentDayDutyTime.startDutyTime:
            lateMinutes = (adjusted_check_in - currentDayDutyTime.startDutyTime).total_seconds() / 60
            
            # Get all policies at once for better performance
            policies = self.env['hr.late.attendance.policy'].browse(policy_ids)
            
            for policy in policies:
                match_time += policy.grace_time
                
                # If within grace period, check if policy allows grace for this day
                if match_time >= lateMinutes:
                    if policy.everyday:
                        # Everyday policy - always allow grace time
                        late = False
                        return late, late_days, 0
                    else:
                        # Limited days policy - check if still within allowed days
                        if policy.number_of_days > late_days:
                            # Still within allowed days - NOT LATE (grace time applies)
                            late_days = late_days + 1
                            return False, late_days, 0
                        else:
                            # Exceeded allowed days - no more grace time
                            continue
            
            # If beyond all grace periods or exceeded limited days, employee is late
            return late, late_days, lateMinutes
        
        return False, late_days, 0

        ### Get Grace Time

    # def getGraceTime(self, datetime_g):
    #     grace_time_selection = self.env['res.company'].search([], order='id desc', limit=1)
    #     print(grace_time_selection)
    #     grace_time = 0
    #     if grace_time_selection.grace_time_selection and grace_time_selection.grace_time_selection == 'company':
    #         get_grace_time_query = """SELECT grace_time FROM hr_attendance_grace_time
    #                                                              WHERE (%s between effective_from_date and effective_to_date)
    #                                                              OR (%s >= effective_from_date AND effective_to_date IS NULL)"""
    #         self._cr.execute(get_grace_time_query, (datetime_g, datetime_g))
    #         grace_time = self._cr.fetchone()
    #     if grace_time:
    #         mins = grace_time[0] * 60
    #         return mins
    #     else:
    #         return 15.0

    # def getGraceTime(self, datetime_g, employee_id):
    #     grace_time_selection = self.env['res.company'].search([], order='id desc', limit=1)
    #     employee = self.env['hr.employee'].search([('id', '=', employee_id)], limit=1)
    #     if grace_time_selection.grace_time_selection == 'company':
    #         return grace_time_selection.grace_time
    #     if grace_time:
    #         mins = grace_time[0] * 60
    #         return mins
    #     else:
    #         return 15.0

    def checkOnHolidays(self, employeeId, todayIsHoliday, compensatoryLeaveMap, oTMap):

        if todayIsHoliday == False:
            return False

        if compensatoryLeaveMap.get(employeeId):
            return False
        elif oTMap.get(employeeId):
            return False
        else:
            return True

    def checkOnPersonalLeave(self, employee, startDate):
        # Match on the requested leave dates, not the UTC datetimes: leave day
        # details, leave attendance lines and number_of_days all use the request
        # range, and the two can diverge on overnight/multi-day leaves.
        check_date = startDate.date() if hasattr(startDate, 'date') else startDate
        domain = [
            ('employee_id', '=', employee.id),
            ('request_date_from', '<=', check_date),
            ('request_date_to', '>=', check_date),
            ('state', 'in', ('validate1', 'validate')),
            ('holiday_status_id.unpaid', '=', False),
            ('holiday_status_id.request_unit', '=', 'day'),
        ]
        count = self.env['hr.leave'].search_count(domain)
        return count > 0

    def checkOnUnpaidLeave(self, employeeId, startDate):

        query_str = """SELECT COUNT(h.id) FROM hr_leave h
                                LEFT JOIN hr_leave_type hhs ON hhs.id = h.holiday_status_id
                                WHERE h.employee_id = %s
                                AND h.state IN ('validate1','validate') AND
                                hhs.unpaid = TRUE AND
                                %s BETWEEN h.date_from::DATE AND h.date_to::DATE"""

        self._cr.execute(query_str, (employeeId, startDate))
        count = self._cr.fetchall()
        if count[0][0] > 0:
            return True
        else:
            return False

    def getHolidaysByUnit(self, unitId, requested_date):
        holidays_query = """select t1.id,t1.date from hr_holidays_public_line as t1
                            join hr_holidays_public as t2 on t2.id=t1.year_id
                            join public_holiday_operating_unit_rel as t3 on t3.public_holiday_id=t2.id
                            join date_range as t4 on t4.id=t2.year_id
                            where t3.operating_unit_id=%s and %s between t4.date_start and t4.date_end"""
        # key date value id from
        self._cr.execute(holidays_query, (unitId, requested_date))
        holidaysLines = self._cr.fetchall()
        holidaysMap = {}
        for i, line in enumerate(holidaysLines):
            holidaysMap[line[1]] = line[0]

        return holidaysMap

    def getHolidaysByUnitDateRange(self, unitId, from_date, to_date):
        holidaysMap = False
        public_holiday_lines = self.env['hr.holidays.public.line'].search([('date', '>=', from_date),
                                                                           ('date', '<=', to_date),
                                                                           ('year_id.operating_unit_id', '=', unitId)])

        # check if any Public Holiday record is created for that operating unit
        if not public_holiday_lines:
            public_holiday = self.env['hr.holidays.public'].search(
                [('year', '=', from_date.year), ('operating_unit_id', '=', unitId)])

            if not public_holiday:
                public_holiday_lines = self.env['hr.holidays.public.line'].search([('date', '>=', from_date),
                                                                                   ('date', '<=', to_date)])

        if public_holiday_lines:
            holidaysMap = {self.getStrFromDate2(line['date']): line['id'] for line in public_holiday_lines}

        return holidaysMap

    def getLongTourByEmployeeId(self, employee_id, from_date, to_date):
        long_tour_map = {}
        long_tour_lines = self.env['hr.employee.tour'].search([('date_from', '<=', to_date),
                                                               ('date_to', '>=', from_date),
                                                               ('employee_id', '=', employee_id),
                                                               ('state', '=', 'validate'),
                                                               ('span_of_tour', '=', 'long')])
        for line in long_tour_lines:
            currDate = line.date_from
            while currDate <= line.date_to and currDate <= to_date.date():
                long_tour_map[self.getStrFromDate2(currDate)] = line['id']
                currDate = currDate + timedelta(days=1)

        return long_tour_map

    def getCompensatoryLeaveEmpByHolidayLineId(self, lineId):
        holidays_query = """select t1.employee_id from hr_exception_compensatory_leave as t1
                            join hr_holidays_exception_employee_batch as t2 on t1.rel_exception_leave_id=t2.id
                            where t2.public_holidays_line=%s and t2.state='approved'"""
        self._cr.execute(holidays_query, (lineId,))
        holidaysLines = self._cr.fetchall()
        compensatoryLeaveMap = {}
        for i, line in enumerate(holidaysLines):
            compensatoryLeaveMap["employee_id"] = ""

        return compensatoryLeaveMap

    def getOTEmpByHolidayLineId(self, lineId):
        ot_query = """select t1.employee_id from hr_exception_overtime_duty as t1
                            join hr_holidays_exception_employee_batch as t2 on t1.rel_exception_ot_id=t2.id
                            where t2.public_holidays_line=%s and t2.state='approved'"""
        self._cr.execute(ot_query, (lineId,))
        otLines = self._cr.fetchall()
        oTMap = {}
        for i, line in enumerate(otLines):
            oTMap["employee_id"] = ""

        return oTMap

    def convert_utc_datetime(self, date_time):
        if date_time:
            local_tz = timezone(self.env.user.partner_id.tz or 'UTC')
            utc_tz = timezone('UTC')
            local_datetime = local_tz.localize(date_time, is_dst=None)
            utc_date_time = local_datetime.astimezone(utc_tz)

            return utc_date_time.strftime("%Y-%m-%d %H:%M:%S")
        else:
            return None
