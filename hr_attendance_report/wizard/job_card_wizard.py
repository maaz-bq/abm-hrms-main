# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
import datetime
import pytz
import time
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import AccessError

PRIVILEGED_GROUPS = [
    'hr_attendance.group_hr_attendance_manager',
    'hr_staged_approval.group_hr_approver',
    'hr_staged_approval.group_audit_approver',
    'hr_staged_approval.group_head_hr_approver',
]


class JobCardWizard(models.TransientModel):
    _name = 'job.card.wizard'
    _description = 'Generate other allowance for all selected employees'

    start_date = fields.Date('Start Date')
    end_date = fields.Date('End Date')
    type = fields.Selection([
        ('op_type', 'Operating Unit wise'),
        ('department_type', 'Department wise'),
        ('employee_type', 'Employee wise'),
        ('company_type', 'Company wise'),
    ], string='Type', required=True, default='employee_type')
    operating_unit_id = fields.Many2one('operating.unit', 'Select Operating Unit', required=True,
                                        default=lambda self: self.env.user.default_operating_unit_id)
    department_id = fields.Many2one("hr.department", string="Department")
    employee_ids = fields.Many2many('hr.employee', string='Employees', default=lambda self: self.env.user.employee_ids)
    is_privileged_user = fields.Boolean(
        default=lambda self: any(
            self.env.user.has_group(g) for g in PRIVILEGED_GROUPS
        ),
    )
    allowed_employee_ids = fields.Many2many(
        'hr.employee',
        'job_card_wizard_allowed_employee_rel',
        'wizard_id',
        'employee_id',
        string='Allowed Employees',
        default=lambda self: self._default_allowed_employee_ids(),
    )
    allowed_company_ids = fields.Many2many(
        'res.company',
        'job_card_wizard_allowed_company_rel',
        'wizard_id',
        'company_id',
        string='Allowed Companies',
        default=lambda self: self.env.user.company_ids,
        readonly=True,
    )
    report_company_ids = fields.Many2many(
        'res.company',
        'job_card_wizard_report_company_rel',
        'wizard_id',
        'company_id',
        string='Companies',
    )

    def _is_privileged(self):
        return any(self.env.user.has_group(g) for g in PRIVILEGED_GROUPS)

    @api.model
    def _default_is_privileged(self):
        return self._is_privileged()

    @api.model
    def _default_allowed_employee_ids(self):
        """Regular users: self + supervised employees."""
        if self._is_privileged():
            return False
        user = self.env.user
        own = user.employee_ids
        supervised = self.env['hr.employee'].sudo().search([
            ('holidays_approvers.approver.user_id', '=', user.id),
        ])
        return own | supervised

    @api.model
    def fields_get(self, allfields=None, attributes=None):
        res = super().fields_get(allfields=allfields, attributes=attributes)
        if not self._is_privileged() and 'employee_ids' in res:
            allowed = self._default_allowed_employee_ids()
            res['employee_ids']['domain'] = [('id', 'in', allowed.ids if allowed else [])]
        return res

    def _get_allowed_employee_ids(self):
        """Return the set of employee IDs the current user may report on."""
        if self._is_privileged():
            return None
        user = self.env.user
        own = user.employee_ids
        supervised = self.env['hr.employee'].sudo().search([
            ('holidays_approvers.approver.user_id', '=', user.id),
        ])
        return (own | supervised).ids

    def _enforce_employee_access(self, employee_ids):
        """Filter employee_ids to only allowed ones for non-privileged users."""
        allowed = self._get_allowed_employee_ids()
        if allowed is None:
            return employee_ids
        filtered = [eid for eid in employee_ids if eid in allowed]
        if not filtered:
            raise AccessError(
                _('You can only generate job card reports for yourself and employees you supervise.')
            )
        return filtered

    def convert_minutes_into_time(self, t):
        n = t * 60
        time_format = time.strftime("%H:%M:%S", time.gmtime(n))
        return time_format

    def check_early_or_late(self, emp_id, date_variable, calendar_time, in_or_out, attendance_summary):

        local_tz = pytz.timezone(self.env.user.partner_id.tz or 'GMT')
        local_dt = local_tz.localize(datetime.datetime.combine(date_variable,datetime.time(0)), is_dst=None)
        utc_dt = local_dt.astimezone(pytz.utc)
        utc_dt = utc_dt.strftime("%Y-%m-%d %H:%M:%S")
        gmt_time = datetime.datetime.strptime(utc_dt, "%Y-%m-%d %H:%M:%S")

        local_dt = local_tz.localize(datetime.datetime.combine(date_variable, datetime.time(23,59,59)), is_dst=None)
        utc_dt2 = local_dt.astimezone(pytz.utc)
        utc_dt2 = utc_dt2.strftime("%Y-%m-%d %H:%M:%S")
        gmt_time2 = datetime.datetime.strptime(utc_dt2, "%Y-%m-%d %H:%M:%S")

        if in_or_out != 0:
            att_records = self.env['hr.attendance'].search(
                [('employee_id', '=', emp_id),
                 ('check_out', '<=', utc_dt2),
                 ('check_out', '>=', utc_dt)],
                order='check_out desc')
            if att_records:
                check_in_out = att_records.read()[0]['check_out']
            else:
                check_in_out = False
                return False, ['-', 'No Check-out time'], attendance_summary
        else:
            att_records = self.env['hr.attendance'].search(
                [('employee_id', '=', emp_id),
                 ('check_in', '>=', utc_dt),
                 ('check_in', '<=', utc_dt2)],
                order='check_in')
            if att_records:
                check_in_out = att_records.read()[0].get('check_in')
            else:
                check_in_out = False
                return False, ['-', 'No Check-in time'], attendance_summary

        check_in_out = check_in_out.astimezone(pytz.timezone(
            self.env['hr.employee'].search([('id', '=', emp_id)]).resource_calendar_id.tz)).strftime(
            '%Y-%m-%d %H:%M:%S')

        in_out_times = datetime.datetime.strptime(check_in_out, '%Y-%m-%d %H:%M:%S').time()
        in_out_times = in_out_times.strftime("%H:%M:%S%p")

        access_time = str(check_in_out).split(" ")[1]

        access_time = float(access_time.replace(access_time[-3:], "").replace(":", "."))
        access_time = int(access_time) + ((access_time - int(access_time)) / 0.60)
        time = round((calendar_time - access_time) * 60)
        if time < 0:
            if in_or_out == 0:
                attendance_summary['late'] = attendance_summary['late'] + 1
                attendance_summary['total_late_in'] = attendance_summary['total_late_in'] + abs(time)
                return in_out_times, [abs(time), 'Late'], attendance_summary
            attendance_summary['total_overtime'] = attendance_summary['total_overtime'] + abs(time)
            return in_out_times, [abs(time), 'Over Time'], attendance_summary
        elif time == 0:
            return in_out_times, [abs(time), 'On Time'], attendance_summary
        else:
            if in_or_out == 0:
                attendance_summary['total_early_in'] = attendance_summary['total_early_in'] + abs(time)
                return in_out_times, [abs(time), 'Early'], attendance_summary
            attendance_summary['total_early_out'] = attendance_summary['total_early_out'] + abs(time)
            return in_out_times, [abs(time), 'Early'], attendance_summary

    def prepare_attendance_details(self, attendance_details, strDate, allowUpdate, state, note=None, in_time=None,
                                   out_time=None):

        index = None
        for i, entry in enumerate(attendance_details):
            if entry['date'] == strDate:
                index = i
                break

        if index is not None:
            #### Update record
            if attendance_details[index].get('allow_update', False):
                attendance_details[index]['in_time'] = in_time
                attendance_details[index]['out_time'] = out_time
                attendance_details[index]['state'] = state
                attendance_details[index]['note'] = note
        else:
            #### Add record
            attendance_details.append({
                'date': strDate,
                'in_time': in_time,
                'out_time': out_time,
                'state': state,
                'note': note,
                'allow_update': allowUpdate
            })

        return attendance_details

    def _transform_attendance_data_to_report_format(self, emp_dict, start_date, end_date):
        """
        Transform attendance data from load_attendance_calendar_data_v2 format to report format
        """
        employee = self.env['hr.employee'].browse(emp_dict['id'])
        attendance = emp_dict.get('attendance', {})
        summary = emp_dict.get('summary', {})
        
        # Build attendance_details list from attendance dict
        attendance_details = []
        curr_date = start_date
        
        while curr_date <= end_date:
            # Find the day number (1-based) for this date
            day_num = (curr_date - start_date).days + 1
            day_data = attendance.get(day_num, {})
            
            # Get status and times
            status = day_data.get('status', 'absent')
            check_in = day_data.get('check_in', '-')
            check_out = day_data.get('check_out', '-')
            
            # Map status to exact labels from hr.attendance.line model
            status_map = {
                'present': 'Present',
                'absent': 'Absent',
                'alter': 'Alter Duty',
                'weekend': 'Weekend Work',
                'weekend_off': 'Weekend',
                'long_tour': 'Long Tour',
                'holiday': 'Holiday Work',
                'holiday_off': 'Holiday',
                'leave': 'On Leave'
            }
            # Handle 'late' status (treated as present in some cases)
            if status == 'late':
                display_status = 'Present'
            else:
                display_status = status_map.get(status, 'Absent')
            
            # Determine note based on status
            note = ''
            if status in ['present', 'late', 'long_tour']:
                # Check for late/early indicators
                late_minutes = day_data.get('late_minutes', 0)
                ot_hours = day_data.get('ot_hours', 0)
                if late_minutes > 0 and ot_hours > 0:
                    note = 'LE'  # Late and Overtime
                elif late_minutes > 0:
                    note = 'L'   # Late
                elif ot_hours > 0:
                    note = 'OT'  # Overtime
                else:
                    note = 'P'   # Present
            elif status == 'leave':
                # Get leave type abbreviation
                leave_type = day_data.get('remarks', '')
                if leave_type:
                    note = ''.join([chars[0] for chars in leave_type.split(' ') if chars])
                else:
                    note = 'L'
            elif status in ['holiday', 'holiday_off']:
                note = 'PH'
            elif status in ['weekend', 'weekend_off']:
                note = 'W'
            elif status == 'absent':
                note = 'A'
            else:
                note = ''
            
            # Format in_time and out_time (keep them clean, without late/early info)
            in_time = check_in if check_in != '-' else ''
            out_time = check_out if check_out != '-' else ''
            
            # Calculate late-in and early-out separately
            late_in_minutes = 0.0
            early_out_minutes = 0.0
            
            if status in ['present', 'late', 'long_tour'] and check_in != '-':
                late_minutes = day_data.get('late_minutes', 0)
                if late_minutes > 0:
                    late_in_minutes = round(float(late_minutes), 2)
            
            if status in ['present', 'late', 'long_tour'] and check_out != '-':
                # Check for early_out_minutes field first
                early_out_minutes = day_data.get('early_out_minutes', 0)
                if early_out_minutes == 0:
                    # If not available, check if ot_hours is negative (indicating early checkout)
                    ot_hours = day_data.get('ot_hours', 0)
                    if ot_hours < 0:
                        early_out_minutes = round(abs(ot_hours) * 60, 2)
                else:
                    early_out_minutes = round(float(early_out_minutes), 2)
            
            attendance_details.append({
                'date': str(curr_date),
                'in_time': in_time,
                'out_time': out_time,
                'late_in': late_in_minutes,
                'early_out': early_out_minutes,
                'state': display_status,
                'note': note,
                'allow_update': False
            })
            
            curr_date += timedelta(days=1)
        
        # Build attendance_summary
        days_count = (end_date - start_date).days + 1
        attendance_summary = {
            'present': summary.get('p', 0),
            'absent': summary.get('a', 0),
            'leave': summary.get('l', 0),
            'late': summary.get('late', 0),
            'holiday': summary.get('h', 0),
            'day_off': summary.get('w', 0),
            'payable_day': days_count,
            'present_percentage': 0,
            'total_early_in': 0,  # These would need to be calculated from attendance data
            'total_late_in': 0,
            'total_early_out': 0,
            'total_overtime': 0
        }
        
        # Calculate present percentage
        total_days = (attendance_summary['present'] + 
                     attendance_summary['holiday'] + 
                     attendance_summary['leave'] + 
                     attendance_summary['day_off'] + 
                     attendance_summary['absent'])
        if total_days > 0:
            attendance_summary['present_percentage'] = round(
                ((attendance_summary['present'] + 
                  attendance_summary['holiday'] + 
                  attendance_summary['leave'] + 
                  attendance_summary['day_off']) / total_days) * 100
            )
        
        # Calculate totals from attendance data directly
        total_early_in = 0.0
        total_late_in = 0.0
        total_early_out = 0.0
        total_overtime = 0.0
        
        # Iterate through attendance data to calculate totals
        curr_date = start_date
        while curr_date <= end_date:
            day_num = (curr_date - start_date).days + 1
            day_data = attendance.get(day_num, {})
            status = day_data.get('status', 'absent')
            
            # Only calculate for present days
            if status in ['present', 'late', 'long_tour']:
                late_minutes = day_data.get('late_minutes', 0)
                ot_hours = day_data.get('ot_hours', 0)
                early_out_minutes = day_data.get('early_out_minutes', 0)
                
                # Late check-in (positive late_minutes means late)
                if late_minutes > 0:
                    total_late_in += float(late_minutes)
                # Early check-in (negative late_minutes means early)
                elif late_minutes < 0:
                    total_early_in += abs(float(late_minutes))
                
                # Early checkout
                if early_out_minutes > 0:
                    total_early_out += float(early_out_minutes)
                elif ot_hours < 0:
                    # If ot_hours is negative, it indicates early checkout
                    total_early_out += abs(ot_hours) * 60
                
                # Overtime (positive ot_hours, convert hours to minutes)
                if ot_hours > 0:
                    total_overtime += ot_hours * 60
            
            curr_date += timedelta(days=1)
        
        attendance_summary['total_early_in'] = round(total_early_in, 2)
        attendance_summary['total_late_in'] = round(total_late_in, 2)
        attendance_summary['total_early_out'] = round(total_early_out, 2)
        attendance_summary['total_overtime'] = round(total_overtime, 2)
        
        # Build personal_info
        personal_info = {
            'name': emp_dict.get('name', employee.name),
            'company_name': employee.company_id.name if employee.company_id else '',
            'start_date': str(start_date),
            'end_date': str(end_date),
            'employee_identification': employee.identification_id or '',
            'department': employee.department_id.name if employee.department_id else '',
            'work_location': employee.work_location_id.name if employee.work_location_id else '',
            'job_position': employee.job_id.name if employee.job_id else '',
            'joining_date': str(employee.initial_employment_date) if employee.initial_employment_date else ''
        }
        
        return {
            'personal_info': personal_info,
            'attendance_summary': attendance_summary,
            'attendance_details': attendance_details
        }

    def prepare_report_data(self, start_date, end_date, employee_ids):
        """
        Prepare report data using load_attendance_calendar_data_v2 from bquick_attendance_dashboard
        """
        if len(employee_ids) == 0:
            print(f"No employee found in this {self.type}")
            return []

        employee_data = []
        
        # Convert dates to date objects if they are strings
        if isinstance(start_date, str):
            start_date = fields.Date.from_string(start_date)
        if isinstance(end_date, str):
            end_date = fields.Date.from_string(end_date)
        
        # Call load_attendance_calendar_data_v2 for each employee
        for employee_id in employee_ids:
            try:
                # Call the method from hr.employee model (which has the method via inheritance)
                result = self.env['hr.employee'].load_attendance_calendar_data_v2(
                    start_date, end_date, employee_id
                )
                
                # Result format: [[emp_dict], {'days': days}]
                if result and len(result) > 0 and len(result[0]) > 0:
                    emp_dict = result[0][0]  # Get first employee dict
                    
                    # Transform to report format
                    transformed_data = self._transform_attendance_data_to_report_format(
                        emp_dict, start_date, end_date
                    )
                    employee_data.append(transformed_data)
                else:
                    # If no data returned, create empty entry
                    employee = self.env['hr.employee'].browse(employee_id)
                    employee_data.append({
                        'personal_info': {
                            'name': employee.name,
                            'company_name': employee.company_id.name if employee.company_id else '',
                            'start_date': str(start_date),
                            'end_date': str(end_date),
                            'employee_identification': employee.identification_id or '',
                            'department': employee.department_id.name if employee.department_id else '',
                            'work_location': employee.work_location_id.name if employee.work_location_id else '',
                            'job_position': employee.job_id.name if employee.job_id else '',
                            'joining_date': str(employee.initial_employment_date) if employee.initial_employment_date else ''
                        },
                        'attendance_summary': {
                            'present': 0,
                            'absent': 0,
                            'leave': 0,
                            'late': 0,
                            'holiday': 0,
                            'day_off': 0,
                            'payable_day': (end_date - start_date).days + 1,
                            'present_percentage': 0,
                            'total_early_in': 0,
                            'total_late_in': 0,
                            'total_early_out': 0,
                            'total_overtime': 0
                        },
                        'attendance_details': []
                    })
            except Exception as e:
                # Log error and continue with next employee
                import logging
                _logger = logging.getLogger(__name__)
                _logger.error(f"Error processing employee {employee_id}: {str(e)}")
                continue
        
        return employee_data

    def prepare_report_data_old(self, start_date, end_date, employee_ids):
        """Old method kept for reference - not used anymore"""
        if len(employee_ids) == 0:
            print(f"No employee found in this {self.type}")
            return

        att_utility_pool = self.env['attendance.utility']

        employee_data = []
        for employeeId in employee_ids:
            currDate = start_date
            attendance_summary = {
                'present': 0,
                'absent': 0,
                'leave': 0,
                'late': 0,
                'holiday': 0,
                'day_off': 0,
                'payable_day': 0,
                'present_percentage': 0,
                'total_early_in': 0,
                'total_late_in': 0,
                'total_early_out': 0,
                'total_overtime': 0
            }
            attendance_details = []
            day = datetime.timedelta(days=1)
            preStartDate = att_utility_pool.getDateTimeFromDate(start_date) - day
            postEndDate = att_utility_pool.getDateTimeFromDate(end_date) + day
            dutyTimeMap = att_utility_pool.getDutyTimeByEmployeeId(employeeId, preStartDate, postEndDate)
            # dtStartDate = att_utility_pool.getDateTimeFromStr(start_date)
            # dtEndDate = att_utility_pool.getDateTimeFromStr(end_date)
            alterTimeMap = att_utility_pool.buildAlterDutyTime(start_date, end_date, employeeId)

            while currDate <= end_date:
                if alterTimeMap.get(att_utility_pool.getStrFromDate(currDate)):  # Check this date is alter date
                    alterDayDutyTime = alterTimeMap.get(att_utility_pool.getStrFromDate(currDate))
                    dtAlterDate = datetime.date(
                        alterDayDutyTime.startDutyTime.year,
                        alterDayDutyTime.startDutyTime.month,
                        alterDayDutyTime.startDutyTime.day)
                    alterDutyStart = alterDayDutyTime.startDutyTime
                    alterDutyEnd = alterDayDutyTime.endDutyTime
                    attendanceDayList = att_utility_pool.getAttendanceListByAlterDay(alterDayDutyTime, day, dutyTimeMap,
                                                                                     employeeId)
                    # altCurrDate = datetime.datetime.strptime(alterDayDutyTime.startDutyTime.strftime('%Y-%m-%d'),
                    #                                          '%Y-%m-%d')
                    attendance_details = self.prepare_attendance_details(attendance_details,
                                                                         str(currDate),
                                                                         True,
                                                                         'Duty Alter',
                                                                         '',
                                                                         '',
                                                                         '')
                    attendance_summary['present'] = attendance_summary['present'] + 1
                    if attendanceDayList and attendanceDayList[0] and attendanceDayList[0].check_in and \
                            attendanceDayList[0].check_out:
                        hour_from = alterDutyStart.hour + alterDutyStart.minute / 60.0 + alterDutyStart.second / 3600.0
                        in_times, my_checkin_data, attendance_summary = self.check_early_or_late(employeeId,
                                                                                                 dtAlterDate,
                                                                                                 hour_from,
                                                                                                 0,
                                                                                                 attendance_summary)
                        hour_to = alterDutyEnd.hour + alterDutyEnd.minute / 60.0 + alterDutyEnd.second / 3600.0
                        out_times, my_checkout_data, attendance_summary = self.check_early_or_late(employeeId,
                                                                                                   dtAlterDate,
                                                                                                   hour_to,
                                                                                                   1,
                                                                                                   attendance_summary)
                        attendance_details = self.prepare_attendance_details(attendance_details,
                                                                             str(dtAlterDate),
                                                                             False,
                                                                             'Present',
                                                                             '',
                                                                             str(in_times) + f' - 0H {str(my_checkin_data[0])}M 0S {my_checkin_data[1]}',
                                                                             str(out_times) + f' - 0H {str(my_checkout_data[0])}M 0S {my_checkout_data[1]}')
                    else:
                        attendance_details = self.prepare_attendance_details(attendance_details,
                                                                             str(dtAlterDate),
                                                                             True,
                                                                             'Absent',
                                                                             '',
                                                                             '',
                                                                             '')

                    # attSummaryLine = self.makeDecision(attSummaryLine, attendanceDayList, altCurrDate, alterDayDutyTime,
                    #                                    employee, graceTime, holidayMap, empJoiningDateMap,
                    #                                    att_utility_pool)

                elif self.env['hr.holidays.public.line'].search([('date', '=', currDate)]):
                    attendance_summary['holiday'] = attendance_summary['holiday'] + 1
                    attendance_details = self.prepare_attendance_details(attendance_details,
                                                                         str(currDate),
                                                                         True,
                                                                         'Holiday',
                                                                         'PH',
                                                                         '',
                                                                         '')
                    # attendance_details.append({
                    #     'date': str(currDate),
                    #     'in_time': '',
                    #     'out_time': '',
                    #     'state': 'Holiday',
                    #     'note': ''
                    # })

                elif self.env['hr.leave'].search(
                        [('employee_id', '=', employeeId), ('request_date_from', '<=', currDate),
                         ('request_date_to', '>=', currDate)]):
                    attendance_summary['leave'] = attendance_summary['leave'] + 1
                    leave = self.env['hr.leave'].search(
                        [('employee_id', '=', employeeId), ('request_date_from', '<=', currDate),
                         ('request_date_to', '>=', currDate)])
                    strState = leave.holiday_status_id.name
                    strNote = str.join("", [chars[0] for chars in strState.split(' ')])
                    attendance_details = self.prepare_attendance_details(attendance_details,
                                                                         str(currDate),
                                                                         True,
                                                                         strState,
                                                                         strNote,
                                                                         '',
                                                                         '')
                    # attendance_details.append({
                    #     'date': str(currDate),
                    #     'in_time': '',
                    #     'out_time': '',
                    #     'state': self.env['hr.leave'].search(
                    #         [('employee_id', '=', employeeId), ('request_date_from', '<=', currDate),
                    #          ('request_date_to', '>=', currDate)]).name,
                    #     'note': ''
                    # })

                elif not self.env['hr.shifting.history'].search(
                        [('employee_id', '=', employeeId), ('effective_from', '<=', currDate),
                         ('effective_end', '>=', currDate)]).shift_id.attendance_ids:
                    attendance_details = self.prepare_attendance_details(attendance_details,
                                                                         str(currDate),
                                                                         True,
                                                                         "No Roster found",
                                                                         '',
                                                                         '',
                                                                         '')
                    # attendance_details.append({
                    #     'date': str(currDate),
                    #     'in_time': '',
                    #     'out_time': '',
                    #     'state': "No Roster found",
                    #     'note': ''
                    # })

                elif not self.env['hr.shifting.history'].search(
                        [('employee_id', '=', employeeId), ('effective_from', '<=', currDate),
                         ('effective_end', '>=', currDate)]).shift_id.attendance_ids.filtered(
                    lambda l: l.dayofweek == str(currDate.weekday())):
                    attendance_summary['day_off'] = attendance_summary['day_off'] + 1
                    attendance_details = self.prepare_attendance_details(attendance_details,
                                                                         str(currDate),
                                                                         True,
                                                                         'Off Day',
                                                                         'W',
                                                                         '',
                                                                         '')
                    # attendance_details.append({
                    #     'date': str(currDate),
                    #     'in_time': '',
                    #     'out_time': '',
                    #     'state': 'Off Day',
                    #     'note': ''
                    # })

                else:
                    local_tz = pytz.timezone(self.env.user.partner_id.tz or 'GMT')
                    local_dt = local_tz.localize(datetime.datetime.combine(currDate, datetime.time(0)),
                                                 is_dst=None)
                    utc_dt = local_dt.astimezone(pytz.utc)
                    utc_dt = utc_dt.strftime("%Y-%m-%d %H:%M:%S")

                    local_dt = local_tz.localize(datetime.datetime.combine(currDate, datetime.time(23, 59, 59)),
                                                 is_dst=None)
                    utc_dt2 = local_dt.astimezone(pytz.utc)
                    utc_dt2 = utc_dt2.strftime("%Y-%m-%d %H:%M:%S")

                    if self.env['hr.attendance'].search([('employee_id', '=', employeeId),
                                                         ('check_in', '>=', utc_dt),
                                                         ('check_in', '<=', utc_dt2),
                                                         ('check_out', '>=', utc_dt),
                                                         ('check_out', '<=', utc_dt2),
                                                         ], order='check_in'):
                        attendance_summary['present'] = attendance_summary['present'] + 1

                        get_shifting = self.env['hr.employee'].search(
                            [('id', '=', employeeId)]).shift_ids
                        for shift in get_shifting:
                            if shift.effective_from <= currDate <= shift.effective_end:
                                roster_data = shift.shift_id.attendance_ids.filtered(
                                    lambda l: l.dayofweek == str(currDate.weekday()))

                        for roster in roster_data:
                            in_times, my_checkin_data, attendance_summary = self.check_early_or_late(employeeId,
                                                                                                     currDate,
                                                                                                     roster['hour_from'],
                                                                                                     0,
                                                                                                     attendance_summary)  ### 0 means check in and 1 means check_out

                        for roster in roster_data:
                            out_times, my_checkout_data, attendance_summary = self.check_early_or_late(employeeId,
                                                                                                       currDate,
                                                                                                       roster['hour_to'],
                                                                                                       1,
                                                                                                       attendance_summary)
                        strNote = ''
                        if my_checkin_data[1] == 'Late' and my_checkout_data[1] == 'Early':
                            strNote = 'LE'
                        elif my_checkin_data[1] == 'Late':
                            strNote = 'L'
                        elif my_checkout_data[1] == 'Early':
                            strNote = 'E'
                        elif my_checkout_data[1] == 'Over Time':
                            strNote = 'OT'
                        else:
                            strNote = 'P'
                        attendance_details = self.prepare_attendance_details(attendance_details,
                                                                             str(currDate),
                                                                             False,
                                                                             'Present',
                                                                             strNote,
                                                                             str(in_times) + f' - 0H {str(my_checkin_data[0])}M 0S {my_checkin_data[1]}',
                                                                             str(out_times) + f' - 0H {str(my_checkout_data[0])}M 0S {my_checkout_data[1]}')
                        # attendance_details.append({
                        #     'date': str(currDate),
                        #     'in_time': str(in_times) + f' - 0H {str(my_checkin_data[0])}M 0S {my_checkin_data[1]}',
                        #     'out_time': str(out_times) + f' - 0H {str(my_checkout_data[0])}M 0S {my_checkout_data[1]}',
                        #     'state': 'Present',
                        #     'note': ''
                        # })

                    else:
                        attendance_summary['absent'] = attendance_summary['absent'] + 1
                        attendance_details = self.prepare_attendance_details(attendance_details,
                                                                             str(currDate),
                                                                             True,
                                                                             'Absent',
                                                                             'A',
                                                                             '',
                                                                             '')
                        # attendance_details.append({
                        #     'date': str(currDate),
                        #     'in_time': '',
                        #     'out_time': '',
                        #     'state': 'Absent',
                        #     'note': ''
                        # })
                currDate = currDate + datetime.timedelta(days=1)

            # attendance_summary['payable_day'] = attendance_summary['present'] + attendance_summary['holiday'] + \
            #                                     attendance_summary['leave'] + attendance_summary['day_off']
            attendance_summary['payable_day'] = abs((start_date - end_date).days) + 1
            if attendance_summary['present'] > 0:
                attendance_summary['present_percentage'] = round(((attendance_summary['present'] + attendance_summary[
                    'holiday'] + attendance_summary['leave'] + attendance_summary['day_off']) / (
                                                                          attendance_summary['present'] +
                                                                          attendance_summary['holiday'] +
                                                                          attendance_summary['leave'] +
                                                                          attendance_summary[
                                                                              'absent'] + attendance_summary[
                                                                              'day_off'])) * 100)
            else:
                attendance_summary['present_percentage'] = 0

            # attendance_summary['total_overtime'] = str(
            #     self.convert_minutes_into_time(attendance_summary['total_overtime']))
            # attendance_summary['total_early_in'] = str(
            #     self.convert_minutes_into_time(attendance_summary['total_early_in']))
            # attendance_summary['total_late_in'] = str(
            #     self.convert_minutes_into_time(attendance_summary['total_late_in']))
            # attendance_summary['total_early_out'] = str(
            #     self.convert_minutes_into_time(attendance_summary['total_early_out']))

            emp = self.env['hr.employee'].search([('id', '=', employeeId)])
            employee_data.append({
                'personal_info': {'name': emp.display_name,
                                  'company_name': emp.company_id.name,
                                  'start_date': str(start_date),
                                  'end_date': str(end_date),
                                  'employee_identification': emp.identification_id,
                                  'department': emp.department_id.name,
                                  'joining_date': emp.initial_employment_date,
                                  },

                'attendance_summary': attendance_summary,
                'attendance_details': attendance_details}
            )

        return employee_data

    def _collect_employee_ids(self):
        """Resolve employee IDs from wizard filters, enforcing access for regular users."""
        if self.type == 'employee_type':
            employee_ids = self.employee_ids.ids
        elif self.type == 'department_type':
            employee_ids = self.env['hr.employee'].search(
                [('department_id', '=', self.department_id.id)]).ids
        elif self.type == 'company_type':
            employee_ids = self.env['hr.employee'].search(
                [('company_id', 'in', self.report_company_ids.ids)]).ids
        else:
            employee_ids = self.env['hr.employee'].search(
                [('default_operating_unit_id', '=', self.operating_unit_id.id)]).ids
        return self._enforce_employee_access(employee_ids)

    def process_report(self):
        data = {'start_date': self.start_date, 'end_date': self.end_date}
        employee_ids = self._collect_employee_ids()
        data['result'] = self.sudo().prepare_report_data(
            self.start_date, self.end_date, employee_ids)
        return self.env.ref(
            'hr_attendance_report.action_job_card_doc').report_action(None, data=data)

    def process_report_xlsx(self):
        data = {'start_date': self.start_date, 'end_date': self.end_date}
        employee_ids = self._collect_employee_ids()
        data['result'] = self.sudo().prepare_report_data(
            self.start_date, self.end_date, employee_ids)
        return self.env.ref(
            'hr_attendance_report.action_job_card_xlsx').report_action(self, data=data)
