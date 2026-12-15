# -*- coding: utf-8 -*-
##############################################################################
#
#    OpenERP, Open Source Management Solution
#    Copyright (C) 2015 DevIntelle Consulting Service Pvt.Ltd (<http://www.devintellecs.com>).
#
#    For Module Support : devintelle@gmail.com  or Skype : devintelle
#
##############################################################################
# import datetime
# from odoo import http
# from odoo.http import request
# import math, calendar
# import pytz
# from odoo import models, fields, api, _
# import datetime,calendar
# from dateutil.relativedelta import relativedelta
# from odoo.tools import DEFAULT_SERVER_DATE_FORMAT
# import itertools
# from operator import itemgetter
# import operator
# from io import BytesIO
# import base64
# import xlsxwriter
# from datetime import date, timedelta
# from datetime import datetime
# from calendar import monthrange

from odoo import models, fields, api, http, _
from odoo.exceptions import AccessError
from odoo.http import request
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT

import base64
import calendar
from calendar import monthrange
import pytz
import xlsxwriter
from io import BytesIO
from datetime import datetime, date, timedelta
from dateutil.relativedelta import relativedelta
import logging

_logger = logging.getLogger(__name__)


class AttendanceDashboard(models.Model):
    _inherit = 'hr.employee'

    def _get_user_date_time_formats(self):
        """Get the user's date and time formats from their language settings"""
        user = self.env.user
        lang = user.lang or 'en_US'
        lang_obj = self.env['res.lang']._lang_get(lang)
        
        # Get date and time formats from language settings
        date_format = lang_obj.date_format or '%Y-%m-%d'
        time_format = lang_obj.time_format or '%H:%M:%S'
        
        return date_format, time_format

    def _get_duty_times_from_schedule(self, employee, check_in_date):
        """Helper method to get duty start and end times from employee's work schedule"""
        duty_start_time = '-'
        duty_end_time = '-'

        if employee.resource_calendar_id and employee.resource_calendar_id.attendance_ids:
            weekday = check_in_date.weekday()
            for schedule in employee.resource_calendar_id.attendance_ids:
                if int(schedule.dayofweek) == weekday and schedule.day_period == 'morning':
                    duty_start_hour = int(schedule.hour_from)
                    duty_start_minute = int((schedule.hour_from - duty_start_hour) * 60)
                    duty_end_hour = int(schedule.hour_to)
                    duty_end_minute = int((schedule.hour_to - duty_end_hour) * 60)

                    duty_start_time = f"{duty_start_hour:02d}:{duty_start_minute:02d}"
                    duty_end_time = f"{duty_end_hour:02d}:{duty_end_minute:02d}"
                    break

        return duty_start_time, duty_end_time

    @api.model
    def generate_attendance_xlsx(self, vals={}):
        def safe_int(value):
            try:
                return int(value)
            except (ValueError, TypeError):
                return 0

        department_id = safe_int(vals.get('department_id'))
        employee_id = safe_int(vals.get('employee_id'))
        period_id = vals.get('period_id')

        # Period is now required - validate it exists
        if not period_id:
            return {
                'error': 'Period is required',
                'message': 'Please select a period to generate Excel report'
            }

        try:
            period = self.env['date.range'].browse(int(period_id))
            if not period.exists():
                return {
                    'error': 'Invalid period',
                    'message': 'Selected period does not exist'
                }
            
            # Use period dates
            start_date = period.date_start
            end_date = period.date_end
            # Calculate days in the period
            days = (end_date - start_date).days + 1
        except (ValueError, TypeError):
            return {
                'error': 'Invalid period ID',
                'message': 'Please select a valid period'
            }

        employee_domain = [('id', '=', employee_id)] if employee_id else []
        department_domain = [('department_id', '=', department_id)] if department_id else []

        employees = self.env['hr.employee'].search(employee_domain + department_domain)

        employee_name = self.env['hr.employee'].browse(employee_id).name if employee_id else ''
        department_name = self.env['hr.department'].browse(department_id).name if department_id else ''

        output = BytesIO()
        workbook = xlsxwriter.Workbook(output)
        sheet = workbook.add_worksheet('Attendance Report')

        # Styles
        bold = workbook.add_format({'bold': True, 'align': 'center'})
        center_format = workbook.add_format({'align': 'center'})
        header_format = workbook.add_format({'align': 'center', 'bold': True})
        present_format = workbook.add_format({'bg_color': 'green', 'align': 'center', 'border': 1})
        absent_format = workbook.add_format({'bg_color': '#f27f74', 'align': 'center', 'border': 1})
        leave_format = workbook.add_format({'bg_color': '#f7bb59', 'align': 'center', 'border': 1})
        weekend_format = workbook.add_format({'bg_color': '#e0dfdc', 'align': 'center', 'border': 1})
        holiday_format = workbook.add_format({'bg_color': '#a2bbf5', 'align': 'center', 'border': 1})
        bold_wrap = workbook.add_format({'bold': True, 'bg_color': '#a1a2a6'})

        # Get user's date format
        date_format, time_format = self._get_user_date_time_formats()
        
        # Filter Info
        sheet.write('A1', 'Employee', bold)
        sheet.write('B1', employee_name or 'All', center_format)
        sheet.write('A2', 'Department', bold)
        sheet.write('B2', department_name or 'All', center_format)
        sheet.write('A3', 'Period', bold)
        sheet.write('B3', period.name if period else 'N/A', center_format)
        sheet.write('A4', 'Date Range', bold)
        sheet.write('B4', f"{start_date.strftime(date_format)} to {end_date.strftime(date_format)}", center_format)

        # Legend
        sheet.write('D1', '[W - Weekend]', bold_wrap)
        sheet.write('D2', '[P - Present]', bold_wrap)
        sheet.write('D3', '[A - Absent]', bold_wrap)
        sheet.write('D4', '[H - Holiday]', bold_wrap)
        sheet.write('D5', '[L - Leave]', bold_wrap)

        # Headers
        sheet.write('A7', 'Seq.', bold)
        sheet.write('B7', 'Employee', bold)
        sheet.set_column('A:A', 15)
        sheet.set_column('B:B', 25)

        # days variable is already calculated above based on period or month/year
        # Write dates as headers
        for day in range(1, days + 1):
            # For period-based filtering, calculate the actual date
            current_date = start_date + timedelta(days=day-1)
            weekday = calendar.day_name[current_date.weekday()][:3].upper()
            col = 2 + day - 1
            sheet.write(6, col, f'{current_date.strftime(date_format)} - {weekday}', header_format)
            sheet.set_column(col, col, 18, center_format)

        # Attendance rows
        row = 7
        seq = 1
        for employee in employees:
            sheet.write(row, 0, seq, center_format)
            sheet.write(row, 1, employee.name, center_format)

            for day in range(1, days + 1):
                # For period-based filtering, calculate the actual date
                current_date = datetime.combine(start_date + timedelta(days=day-1), datetime.min.time())
                check_in = current_date.replace(hour=0, minute=0, second=1)
                check_out = current_date.replace(hour=23, minute=59, second=59)
                weekday = current_date.weekday()

                workdays = [int(wd.dayofweek) for wd in employee.resource_calendar_id.attendance_ids]
                is_weekend = weekday not in workdays

                is_holiday = any(
                    h.date_from.date() <= current_date.date() <= h.date_to.date()
                    for h in employee.resource_calendar_id.global_leave_ids
                )

                col = 2 + day - 1

                if is_holiday:
                    sheet.write(row, col, 'H', holiday_format)
                elif is_weekend:
                    sheet.write(row, col, 'W', weekend_format)
                else:
                    leave_ids = self.env['hr.leave'].search([
                        ('employee_id', '=', employee.id),
                        ('request_date_from', '<=', check_in.date()),
                        ('request_date_to', '>=', check_out.date()),
                        ('state', '=', 'validate')
                    ])
                    if leave_ids:
                        sheet.write(row, col, 'L', leave_format)
                    else:
                        attendance_ids = self.env['hr.attendance'].search([
                            ('employee_id', '=', employee.id),
                            ('check_in', '>=', check_in),
                            ('check_out', '<=', check_out)
                        ])
                        if attendance_ids:
                            total_seconds = sum(
                                (att.check_out - att.check_in).total_seconds()
                                for att in attendance_ids if att.check_in and att.check_out
                            )
                            hours = int(total_seconds // 3600)
                            minutes = int((total_seconds % 3600) // 60)
                            hours_worked = f"{hours:02}:{minutes:02}"
                            sheet.write(row, col, f"{hours_worked} Hours", present_format)
                        else:
                            sheet.write(row, col, 'A', absent_format)

            row += 1
            seq += 1

        workbook.close()
        output.seek(0)

        return {
            'filename': 'attendance_report.xlsx',
            'file': base64.b64encode(output.read()).decode(),
        }

    @api.model
    def send_attendance_email(self, vals):
        try:
            def safe_int(value):
                try:
                    return int(value)
                except (ValueError, TypeError):
                    return 0

            department_id = safe_int(vals.get('department_id'))
            employee_id = safe_int(vals.get('employee_id'))
            period_id = vals.get('period_id')

            # Period is now required - validate it exists
            if not period_id:
                return {'success': False, 'message': 'Period is required to send email report'}

            try:
                period = self.env['date.range'].browse(int(period_id))
                if not period.exists():
                    return {'success': False, 'message': 'Selected period does not exist'}
                
                # Use period dates
                start_date = period.date_start
                end_date = period.date_end
                days_in_month = (end_date - start_date).days + 1
                _logger.info(f"Using period={period.name}, start_date={start_date}, end_date={end_date}, days={days_in_month}")
            except (ValueError, TypeError):
                return {'success': False, 'message': 'Invalid period ID'}

            # Prepare domain based on filter
            domain = []
            if employee_id:
                domain.append(('id', '=', employee_id))
            elif department_id:
                domain.append(('department_id', '=', department_id))

            employees = self.env['hr.employee'].search(domain)
            # employees = self.env['hr.employee'].search(domain)

            if not employees:
                return {'success': False, 'message': 'No matching employees found.'}

            local = pytz.timezone(self.env.user.tz or 'UTC')
            
            # Get user's date and time formats
            date_format, time_format = self._get_user_date_time_formats()

            for employee in employees:
                summary = {'p': 0, 'a': 0, 'l': 0, 'W': 0, 'h': 0}
                attendance_table_rows = ""
                public_holidays = employee.resource_calendar_id.global_leave_ids
                working_days = [int(x.dayofweek) for x in employee.resource_calendar_id.attendance_ids]

                for day in range(1, days_in_month + 1):
                    # For period-based filtering, calculate the actual date
                    current_date = start_date + timedelta(days=day-1)
                    dt_in = datetime.combine(current_date, datetime.min.time().replace(second=1))
                    dt_out = datetime.combine(current_date, datetime.max.time().replace(second=59))
                    date_str = dt_in.strftime(f"{date_format} - %A")

                    status = "-"
                    details = "-"
                    color = "black"
                    holiday_found = False

                    for holiday in public_holidays:
                        from_date = holiday.date_from.astimezone(local).date()
                        to_date = holiday.date_to.astimezone(local).date()
                        if from_date <= dt_in.date() <= to_date:
                            status = "Holiday"
                            details = holiday.name or "Public Holiday"
                            color = "blue"
                            summary['h'] += 1
                            holiday_found = True
                            break

                    if holiday_found:
                        pass
                    elif dt_in.weekday() not in working_days:
                        status = "Week Off"
                        details = "-"
                        color = "gray"
                        summary['W'] += 1
                    else:
                        leave = self.env['hr.leave'].search([
                            ('employee_id', '=', employee.id),
                            ('request_date_from', '<=', dt_in.date()),
                            ('request_date_to', '>=', dt_out.date()),
                            ('state', '=', 'validate')
                        ], limit=1)

                        if leave:
                            status = "Leave"
                            details = leave.holiday_status_id.name or "Leave"
                            color = "orange"
                            summary['l'] += 1
                        else:
                            attendance = self.env['hr.attendance'].search([
                                ('employee_id', '=', employee.id),
                                ('check_in', '>=', dt_in),
                                ('check_out', '<=', dt_out),
                            ], limit=1)

                            if attendance:
                                status = "Present"
                                worked_hours = attendance.worked_hours or 0
                                hours = int(worked_hours)
                                minutes = int((worked_hours - hours) * 60)
                                details = f"{hours} hour{'s' if hours != 1 else ''} {minutes} minute{'s' if minutes != 1 else ''}"
                                color = "green"
                                summary['p'] += 1
                            else:
                                status = "Absent"
                                details = "-"
                                color = "red"
                                summary['a'] += 1

                    attendance_table_rows += f"""
                        <tr>
                            <td style="text-align:center;">{date_str}</td>
                            <td style="color:{color}; font-weight:bold; text-align:center;">{status}</td>
                            <td style="text-align:center;">{details}</td>
                        </tr>
                    """

                email_body = f"""
                    <div style="font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; color: #2c3e50; padding: 20px;">
                        <h2 style="background-color: #4A90E2; color: white; text-align: center; padding: 15px; border-radius: 8px;">
                            Monthly Attendance Report
                        </h2>

                        <div style="background-color: #f7f9fc; border: 1px solid #dcdfe6; border-radius: 8px; padding: 15px; margin-top: 20px;">
                            <p><strong>Employee:</strong> {employee.name}</p>
                            <p><strong>Period:</strong> {period.name if period else 'N/A'}</p>
                            <p><strong>Date Range:</strong> {start_date.strftime(date_format)} to {end_date.strftime(date_format)}</p>
                            <p><strong>Job Position:</strong> {employee.job_id.name or 'N/A'}</p>
                            <p><strong>Department:</strong> {employee.department_id.name or 'N/A'}</p>
                        </div>

                        <h3 style="color: #4A90E2; margin-top: 30px;">Summary</h3>
                        <table border='1' style="width: 100%; border-collapse: collapse; margin-bottom: 20px; text-align: center;">
                            <thead style="background-color: #e9eff7;">
                                <tr>
                                    <th style="padding: 8px;">Present</th>
                                    <th style="padding: 8px;">Absent</th>
                                    <th style="padding: 8px;">Leave</th>
                                    <th style="padding: 8px;">Week Off</th>
                                    <th style="padding: 8px;">Holiday</th>
                                </tr>
                            </thead>
                            <tbody>
                                <tr>
                                    <td style="padding: 8px;">{summary['p']}</td>
                                    <td style="padding: 8px;">{summary['a']}</td>
                                    <td style="padding: 8px;">{summary['l']}</td>
                                    <td style="padding: 8px;">{summary['W']}</td>
                                    <td style="padding: 8px;">{summary['h']}</td>
                                </tr>
                            </tbody>
                        </table>

                        <h3 style="color: #4A90E2; margin-top: 30px;">Daily Attendance</h3>
                        <table border='1' cellpadding='9' cellspacing='0' style='border-collapse: collapse; width: 100%; font-size: 14px;'>
                            <thead style="background-color: #e9eff7;">
                                <tr>
                                    <th style="width: 33%; text-align: center;">Date</th>
                                    <th style="width: 33%; text-align: center;">Status</th>
                                    <th style="width: 34%; text-align: center;">Details</th>
                                </tr>
                            </thead>
                            <tbody>
                                {attendance_table_rows}
                            </tbody>
                        </table>
                    </div>
                """

                if employee.work_email:
                    self.env['mail.mail'].sudo().create({
                        'subject': f"Attendance Report - {period.name if period else 'Period'} ({start_date.strftime(date_format)} to {end_date.strftime(date_format)})",
                        'email_to': employee.work_email,
                        'body_html': email_body,
                        'email_from': self.env.user.email or 'noreply@example.com',
                    }).send()

                    employee.message_post(
                        body=f"Attendance report for {period.name if period else 'Period'} ({start_date.strftime(date_format)} to {end_date.strftime(date_format)}) sent to {employee.work_email}.",
                        subject="Attendance Report Sent",
                        message_type='notification',
                        subtype_xmlid='mail.mt_note'
                    )

            return {'success': True}

        except Exception as e:
            _logger.exception("Error in send_attendance_email")
            return {'success': False, 'message': str(e)}

    @api.model
    def getEmployeesByDepartment(self, department_id=None):
        user = request.env.user
        is_admin = user.has_group('base.group_system')

        # Get current employee
        current_employee = request.env['hr.employee'].sudo().search([('user_id', '=', user.id)], limit=1)
        allowed_dept_id = current_employee.department_id.id if current_employee else False

        domain = [('id', '=', -1)]  # Default: no employees

        if is_admin:
            if department_id and department_id != 'all':
                domain = [('department_id', '=', int(department_id))]
            else:
                domain = []  # All employees
        else:
            if department_id and department_id != 'all':
                if int(department_id) == allowed_dept_id:
                    domain = [('department_id', '=', allowed_dept_id)]
            elif allowed_dept_id:
                domain = [('department_id', '=', allowed_dept_id)]

        employees = request.env['hr.employee'].sudo().search_read(domain, ['id', 'name'])
        return employees

    # ===========
    @api.model
    def getUserDepartments(self):
        user = self.env.user
        is_admin = user.has_group('base.group_system')

        if is_admin:
            # Admins see all departments
            departments = self.env['hr.department'].sudo().search_read([], ['id', 'name'])
        else:
            # Regular users only see their own department
            current_employee = self.env['hr.employee'].sudo().search([('user_id', '=', user.id)], limit=1)
            if current_employee and current_employee.department_id:
                departments = [{
                    'id': current_employee.department_id.id,
                    'name': current_employee.department_id.name
                }]
            else:
                # If a regular user is not linked to an employee or has no department, return an empty list
                departments = []

        return departments

    @api.model
    def roomDashboardFilterApply(self, vals):
        user = request.env.user
        user_department = user.employee_id.department_id
        is_admin = user.has_group('base.group_system')
        user_tz = user.tz or 'UTC'

        today = date.today()
        local = pytz.timezone(user_tz)

        dept_val = vals.get('department_id')
        emp_val = vals.get('employee_id')
        month_val = int(vals.get('month_id') or today.month)
        year_val = int(vals.get('year_id') or today.year)

        # Domain construction
        employee_domain = []
        department_domain = []
        if dept_val and dept_val != 'all':
            department_domain.append(('department_id', '=', int(dept_val)))
            employee_domain.append(('department_id', '=', int(dept_val)))
        else:
            if not is_admin and user_department:
                department_domain = [('department_id', '=', user_department.id)]
                employee_domain.append(('department_id', '=', user_department.id))
            # else: admin can see all — domain remains empty

        if emp_val and emp_val != 'all':
            employee_domain = [('id', '=', int(emp_val))]  # override department filter

        return {
            'employee_domain': employee_domain,
            'department_domain': department_domain
        }

    @api.model
    def load_attendance_calendar_data(self, vals={}):
        attendance_lines = []
        user_tz = self.env.user.tz or pytz.utc
        local = pytz.timezone(user_tz)
        dept_val = vals.get('department_id')
        emp_val = vals.get('employee_id')
        period_id = vals.get('period_id')
        summary_data = []

        # Period is now required - validate it exists
        if not period_id:
            return {
                'error': 'Period is required',
                'message': 'Please select a period to view attendance data'
            }

        try:
            period = self.env['date.range'].browse(int(period_id))
            if not period.exists():
                return {
                    'error': 'Invalid period',
                    'message': 'Selected period does not exist'
                }
            
            # Use period dates
            start_date = period.date_start
            end_date = period.date_end
            # Calculate days in the period
            days = (end_date - start_date).days + 1
        except (ValueError, TypeError):
            return {
                'error': 'Invalid period ID',
                'message': 'Please select a valid period'
            }

        # If no employee is selected, return empty data
        if not emp_val or emp_val == 'all':
            response = [[]]
            response.append({'days': days})
            return response

        employee_domain = []
        if dept_val and dept_val != 'all':
            dept_id = int(dept_val)
            employee_domain += [('department_id', '=', dept_id)]
        if emp_val and emp_val != 'all':
            employee_id = int(emp_val)
            employee_domain += [('id', '=', employee_id)]

        response = [[]]
        employee_ids = self.env['hr.employee'].search(employee_domain)
        
        # Add period start date to response for frontend date calculation
        if period_id:
            try:
                period = self.env['date.range'].browse(int(period_id))
                if period.exists():
                    response.append({'period_start_date': period.date_start.strftime('%Y-%m-%d')})
            except (ValueError, TypeError):
                pass

        # Call hr.attendance.summary.temp.get_summary_data() if emp_val exists
        summary_data = None
        if emp_val and emp_val != 'all':
            try:
                # get_summary_data(self, employeeId, startDate, endDate, operating_unit_id, att_utility_pool,
                #                          empJoiningDateMap)
                # start_date and end_date are already set above based on period or month/year

                # Convert date to datetime for the getJoiningDate call
                start_datetime = datetime.combine(start_date, datetime.min.time())
                end_datetime = datetime.combine(end_date, datetime.max.time())
                
                empJoiningDateMap = self.env['hr.attendance.summary.temp'].getJoiningDate(start_datetime, end_datetime,
                                                                                          [int(emp_val)])

                # Get operating_unit_id and att_utility_pool (you may need to adjust these based on your requirements)
                operating_unit_id = employee_ids.default_operating_unit_id.id  # Set this based on your business logic
                att_utility_pool = self.env['attendance.utility']  # or appropriate utility pool

                summary_data = self.env['hr.attendance.summary.temp'].get_summary_data(
                    int(emp_val),  # employeeId
                    start_datetime,  # startDate
                    end_datetime,  # endDate
                    operating_unit_id,  # operating_unit_id
                    att_utility_pool,  # att_utility_pool
                    empJoiningDateMap  # empJoiningDateMap
                )
                _logger.info(f"Summary data retrieved for employee {emp_val}: {summary_data}")

            except Exception as e:
                _logger.warning(f"Could not retrieve summary data for employee {emp_val}: {str(e)}")
                summary_data = None

        for employee in employee_ids:
            emp_dict = {}
            att_dict = {}
            all_leaves = []
            all_present = []
            all_holidays = []
            leave = 0
            absent = 0
            present = 0
            weekoff = 0
            t_holiday = 0
            late = 0
            emp_dict['id'] = employee.id
            emp_img = ""

            if employee.avatar_128 and len(employee.avatar_128) > 1000:
                emp_img = employee.avatar_128
            else:
                emp_img = False
            emp_dict['img'] = emp_img
            emp_dict['name'] = employee.name
            emp_dict['job'] = employee.job_id.name

            # Use summary_data if available, otherwise fall back to original logic
            attendance_lines = []
            if summary_data and summary_data.attendance_lines:
                _logger.info(f"Using summary_data for employee {employee.id}")

                # Get attendance lines from the summary_data record
                attendance_lines = summary_data.attendance_lines
            else:
                _logger.info(f"No summary_data or attendance_lines for employee {employee.id}, will create empty attendance entries")

        # Get user's date and time formats
        date_format, time_format = self._get_user_date_time_formats()
        
        # Create a dictionary of attendance data by date for quick lookup
        attendance_by_date = {}
        for attendance_line in attendance_lines:
            if attendance_line.duty_date:
                attendance_by_date[attendance_line.duty_date] = attendance_line
        
        # Iterate through each day in the period
        for day in range(1, days + 1):
            # Calculate the actual date for this day
            actual_date = start_date + timedelta(days=day-1)
            
            # Check if there's attendance data for this date
            attendance_line = attendance_by_date.get(actual_date)
            
            if attendance_line:
                # There's attendance data for this date
                # Map attendance line data to our format
                checkin_time = attendance_line.check_in.astimezone(local).strftime(
                    time_format) if attendance_line.check_in else '-'
                checkout_time = attendance_line.check_out.astimezone(local).strftime(
                    time_format) if attendance_line.check_out else '-'

                # Add duty start and end times
                duty_start_time = attendance_line.duty_start.astimezone(local).strftime(
                    time_format) if attendance_line.duty_start else '-'
                duty_end_time = attendance_line.duty_end.astimezone(local).strftime(
                    time_format) if attendance_line.duty_end else '-'

                # Use work_hours from attendance line
                work_hours = attendance_line.work_hours or 0
                td = timedelta(hours=work_hours)
                hours, remainder = divmod(td.total_seconds(), 3600)
                minutes = remainder // 60

                # Use original status from attendance line
                status = attendance_line.status
                
                # Get day of week
                day_of_week = actual_date.strftime('%A')
                
                att_dict[day] = {
                    'remarks': attendance_line.remarks if attendance_line.remarks != False else '',
                    'status': status,
                    'hours': '{:02}:{:02}'.format(int(hours), int(minutes)),
                    'check_in': checkin_time,
                    'check_out': checkout_time,
                    'duty_start': duty_start_time,
                    'duty_end': duty_end_time,
                    'ids': [attendance_line.id],
                    'day_of_week': day_of_week,
                    'late_minutes': attendance_line.late_minutes or 0,
                    'early_minutes': attendance_line.early_minutes or 0,
                    'early_out_minutes': attendance_line.early_minutes or 0,  # Alias for compatibility
                    'ot_hours': attendance_line.ot_hours or 0,
                    'date': actual_date.strftime(date_format),  # Use user's date format
                    'day': actual_date.day,
                    'month': actual_date.month,
                    'year': actual_date.year
                }

                # Update counters based on status
                if status in ['present', 'late', 'long_tour']:
                    present += 1
                    all_present.append(attendance_line.id)
                elif status == 'leave':
                    leave += 1
                    all_leaves.append(attendance_line.id)
                elif status in ['weekend', 'weekend_off']:
                    weekoff += 1
                elif status in ['holiday', 'holiday_off']:
                    t_holiday += 1
                    all_holidays.append(attendance_line.id)
                elif status == 'absent':
                    absent += 1
                # Note: 'late', 'long_tour' are counted as present above
            else:
                # No attendance data for this date.
                # If employee is not in service for that day (before joining / after last employment),
                # show NIS instead of absent to align with Attendance Summary logic.
                day_of_week = actual_date.strftime('%A')

                join_date = employee.initial_employment_date
                last_date = employee.last_employment_date
                if isinstance(join_date, str):
                    join_date = fields.Date.from_string(join_date)
                if isinstance(last_date, str):
                    last_date = fields.Date.from_string(last_date)

                is_not_in_service = (
                    (join_date and actual_date < join_date)
                    or (last_date and actual_date > last_date)
                )

                if is_not_in_service:
                    att_dict[day] = {
                        'remarks': '',
                        'status': 'nis',
                        'hours': '-',
                        'check_in': '-',
                        'check_out': '-',
                        'duty_start': '-',
                        'duty_end': '-',
                        'ids': [],
                        'day_of_week': day_of_week,
                        'late_minutes': 0,
                        'early_minutes': 0,
                        'early_out_minutes': 0,  # Alias for compatibility
                        'ot_hours': 0,
                        'date': actual_date.strftime(date_format),  # Use user's date format
                        'day': actual_date.day,
                        'month': actual_date.month,
                        'year': actual_date.year
                    }
                else:
                    att_dict[day] = {
                        'remarks': '',
                        'status': 'absent',
                        'hours': '00:00',
                        'check_in': '-',
                        'check_out': '-',
                        'duty_start': '-',
                        'duty_end': '-',
                        'ids': [],
                        'day_of_week': day_of_week,
                        'late_minutes': 0,
                        'early_minutes': 0,
                        'early_out_minutes': 0,  # Alias for compatibility
                        'ot_hours': 0,
                        'date': actual_date.strftime(date_format),  # Use user's date format
                        'day': actual_date.day,
                        'month': actual_date.month,
                        'year': actual_date.year
                    }

                    # Count as absent
                    absent += 1

        # Use summary data for counters as backup
        if summary_data:
            present_days = summary_data.present_days or 0
            leave_days = summary_data.leave_days or 0
            absent_days_count = summary_data.absent_days_count or 0
            weekend_days_count = summary_data.weekend_days_count or 0
            holidays_days = summary_data.holidays_days or 0
            late_days_count = summary_data.late_days_count or 0

            # Update counters from summary data if not already calculated from attendance lines
            if not att_dict:  # If no attendance lines processed, use summary data
                present = present_days
                leave = leave_days
                absent = absent_days_count
                weekoff = weekend_days_count
                t_holiday = holidays_days

            _logger.info(
                f"Line No:768 Summary data for employee {employee.id}: present={present}, leave={leave}, absent={absent}, weekend={weekoff}, holiday={t_holiday}, late={late_days_count}")
        else:
            # Handle case when no summary_data - use calculated values from attendance lines
            _logger.info(f"No summary data found for employee {employee.id}, using calculated values from attendance lines")

        # Add attendance data to employee dictionary
        emp_dict['attendance'] = att_dict
        if all_leaves:
            emp_dict['all_leave'] = list(set(all_leaves))
        if all_present:
            emp_dict['all_present'] = all_present
        if all_holidays:
            emp_dict['all_holidays'] = all_holidays

        # Get standard check-in time from work schedule
        standard_checkin_hour = 9.0  # Default 9:00 AM
        if employee.resource_calendar_id and employee.resource_calendar_id.attendance_ids:
            morning_schedules = [s for s in employee.resource_calendar_id.attendance_ids if
                                 s.day_period == 'morning']
            if morning_schedules:
                standard_checkin_hour = morning_schedules[0].hour_from

        # Always create summary - use summary_data if available, otherwise use calculated values
        emp_dict['summary'] = {
            'w': summary_data.weekend_days_count if summary_data else weekoff,
            'l': summary_data.leave_days if summary_data else leave,
            'p': summary_data.present_days if summary_data else present,
            'a': summary_data.absent_days_count if summary_data else absent,
            'h': summary_data.holidays_days if summary_data else t_holiday,
            'late': summary_data.late_days_count if summary_data else late,
            'standard_checkin_hour': standard_checkin_hour
        }
        response[0].append(emp_dict)
        response.append({'days': days})
        return response

    @api.model
    def load_attendance_api(self, vals={}):
        # Runs as superuser below, so the caller may only load their own employee.
        vals = dict(vals or {})
        try:
            employee_id = int(vals.get('employee_id'))
        except (TypeError, ValueError):
            employee_id = False
        if not self.env.su and employee_id not in self.env.user.employee_ids.ids:
            raise AccessError(_("You can only view your own attendance."))
        vals.pop('department_id', None)
        return self.sudo().load_attendance_calendar_data(vals)


    @api.model
    def load_attendance_calendar_data_v2(self, start_date, end_date, employee_id):
        attendance_lines = []
        user_tz = self.env.user.tz or pytz.utc
        local = pytz.timezone(user_tz)
        # period_id = vals.get('period_id')
        start_date = start_date
        end_date = end_date
        days = (end_date - start_date).days + 1

        summary_data = []

        # Period is now required - validate it exists
        # if not period_id:
        #     return {
        #         'error': 'Period is required',
        #         'message': 'Please select a period to view attendance data'
        #     }
        #
        # try:
        #     period = self.env['date.range'].browse(int(period_id))
        #     if not period.exists():
        #         return {
        #             'error': 'Invalid period',
        #             'message': 'Selected period does not exist'
        #         }
        #
        #     # Use period dates
        #     start_date = period.date_start
        #     end_date = period.date_end
        #     # Calculate days in the period
        #     days = (end_date - start_date).days + 1
        # except (ValueError, TypeError):
        #     return {
        #         'error': 'Invalid period ID',
        #         'message': 'Please select a valid period'
        #     }

        # If no employee is selected, return empty data

        response = [[]]
        employee_ids = self.env['hr.employee'].search([('id', '=', employee_id)])

        # Add period start date to response for frontend date calculation
        # if period_id:
        #     try:
        #         period = self.env['date.range'].browse(int(period_id))
        #         if period.exists():
        #             response.append({'period_start_date': period.date_start.strftime('%Y-%m-%d')})
        #     except (ValueError, TypeError):
        #         pass

        # Call hr.attendance.summary.temp.get_summary_data() if emp_val exists
        summary_data = None
        if employee_id:
            try:
                # get_summary_data(self, employeeId, startDate, endDate, operating_unit_id, att_utility_pool,
                #                          empJoiningDateMap)
                # start_date and end_date are already set above based on period or month/year

                # Convert date to datetime for the getJoiningDate call
                start_datetime = datetime.combine(start_date, datetime.min.time())
                end_datetime = datetime.combine(end_date, datetime.max.time())

                empJoiningDateMap = self.env['hr.attendance.summary.temp'].getJoiningDate(start_datetime, end_datetime,
                                                                                          [employee_id])

                # Get operating_unit_id and att_utility_pool (you may need to adjust these based on your requirements)
                operating_unit_id = employee_ids.default_operating_unit_id.id  # Set this based on your business logic
                att_utility_pool = self.env['attendance.utility']  # or appropriate utility pool

                summary_data = self.env['hr.attendance.summary.temp'].get_summary_data(
                    employee_id,  # employeeId
                    start_datetime,  # startDate
                    end_datetime,  # endDate
                    operating_unit_id,  # operating_unit_id
                    att_utility_pool,  # att_utility_pool
                    empJoiningDateMap  # empJoiningDateMap
                )
                _logger.info(f"Summary data retrieved for employee {employee_id}: {summary_data}")

            except Exception as e:
                _logger.warning(f"Could not retrieve summary data for employee {employee_id}: {str(e)}")
                summary_data = None

        for employee in employee_ids:
            emp_dict = {}
            att_dict = {}
            all_leaves = []
            all_present = []
            all_holidays = []
            leave = 0
            absent = 0
            present = 0
            weekoff = 0
            t_holiday = 0
            late = 0
            emp_dict['id'] = employee.id
            emp_img = ""

            if employee.avatar_128 and len(employee.avatar_128) > 1000:
                emp_img = employee.avatar_128
            else:
                emp_img = False
            emp_dict['img'] = emp_img
            emp_dict['name'] = employee.name
            emp_dict['job'] = employee.job_id.name

            # Use summary_data if available, otherwise fall back to original logic
            attendance_lines = []
            if summary_data and summary_data.attendance_lines:
                _logger.info(f"Using summary_data for employee {employee.id}")

                # Get attendance lines from the summary_data record
                attendance_lines = summary_data.attendance_lines
            else:
                _logger.info(
                    f"No summary_data or attendance_lines for employee {employee.id}, will create empty attendance entries")

        # Get user's date and time formats
        date_format, time_format = self._get_user_date_time_formats()

        # Create a dictionary of attendance data by date for quick lookup
        attendance_by_date = {}
        for attendance_line in attendance_lines:
            if attendance_line.duty_date:
                attendance_by_date[attendance_line.duty_date] = attendance_line

        # Iterate through each day in the period
        for day in range(1, days + 1):
            # Calculate the actual date for this day
            actual_date = start_date + timedelta(days=day - 1)

            # Check if there's attendance data for this date
            attendance_line = attendance_by_date.get(actual_date)

            if attendance_line:
                # There's attendance data for this date
                # Map attendance line data to our format
                checkin_time = attendance_line.check_in.astimezone(local).strftime(
                    time_format) if attendance_line.check_in else '-'
                checkout_time = attendance_line.check_out.astimezone(local).strftime(
                    time_format) if attendance_line.check_out else '-'

                # Add duty start and end times
                duty_start_time = attendance_line.duty_start.astimezone(local).strftime(
                    time_format) if attendance_line.duty_start else '-'
                duty_end_time = attendance_line.duty_end.astimezone(local).strftime(
                    time_format) if attendance_line.duty_end else '-'

                # Use work_hours from attendance line
                work_hours = attendance_line.work_hours or 0
                td = timedelta(hours=work_hours)
                hours, remainder = divmod(td.total_seconds(), 3600)
                minutes = remainder // 60

                # Use original status from attendance line
                status = attendance_line.status

                # Get day of week
                day_of_week = actual_date.strftime('%A')

                att_dict[day] = {
                    'remarks': attendance_line.remarks if attendance_line.remarks != False else '',
                    'status': status,
                    'hours': '{:02}:{:02}'.format(int(hours), int(minutes)),
                    'check_in': checkin_time,
                    'check_out': checkout_time,
                    'duty_start': duty_start_time,
                    'duty_end': duty_end_time,
                    'ids': [attendance_line.id],
                    'day_of_week': day_of_week,
                    'late_minutes': attendance_line.late_minutes or 0,
                    'early_minutes': attendance_line.early_minutes or 0,
                    'early_out_minutes': attendance_line.early_minutes or 0,  # Alias for compatibility
                    'ot_hours': attendance_line.ot_hours or 0,
                    'date': actual_date.strftime(date_format),  # Use user's date format
                    'day': actual_date.day,
                    'month': actual_date.month,
                    'year': actual_date.year
                }

                # Update counters based on status
                if status in ['present', 'late', 'long_tour']:
                    present += 1
                    all_present.append(attendance_line.id)
                elif status == 'leave':
                    leave += 1
                    all_leaves.append(attendance_line.id)
                elif status in ['weekend', 'weekend_off']:
                    weekoff += 1
                elif status in ['holiday', 'holiday_off']:
                    t_holiday += 1
                    all_holidays.append(attendance_line.id)
                elif status == 'absent':
                    absent += 1
                # Note: 'late', 'long_tour' are counted as present above
            else:
                # No attendance data for this date.
                # If employee is not in service for that day (before joining / after last employment),
                # show NIS instead of absent to align with Attendance Summary logic.
                day_of_week = actual_date.strftime('%A')

                join_date = employee.initial_employment_date
                last_date = employee.last_employment_date
                if isinstance(join_date, str):
                    join_date = fields.Date.from_string(join_date)
                if isinstance(last_date, str):
                    last_date = fields.Date.from_string(last_date)

                is_not_in_service = (
                    (join_date and actual_date < join_date)
                    or (last_date and actual_date > last_date)
                )

                if is_not_in_service:
                    att_dict[day] = {
                        'remarks': '',
                        'status': 'nis',
                        'hours': '-',
                        'check_in': '-',
                        'check_out': '-',
                        'duty_start': '-',
                        'duty_end': '-',
                        'ids': [],
                        'day_of_week': day_of_week,
                        'late_minutes': 0,
                        'early_minutes': 0,
                        'early_out_minutes': 0,  # Alias for compatibility
                        'ot_hours': 0,
                        'date': actual_date.strftime(date_format),  # Use user's date format
                        'day': actual_date.day,
                        'month': actual_date.month,
                        'year': actual_date.year
                    }
                else:
                    att_dict[day] = {
                        'remarks': '',
                        'status': 'absent',
                        'hours': '00:00',
                        'check_in': '-',
                        'check_out': '-',
                        'duty_start': '-',
                        'duty_end': '-',
                        'ids': [],
                        'day_of_week': day_of_week,
                        'late_minutes': 0,
                        'early_minutes': 0,
                        'early_out_minutes': 0,  # Alias for compatibility
                        'ot_hours': 0,
                        'date': actual_date.strftime(date_format),  # Use user's date format
                        'day': actual_date.day,
                        'month': actual_date.month,
                        'year': actual_date.year
                    }

                    # Count as absent
                    absent += 1

        # Use summary data for counters as backup
        if summary_data:
            present_days = summary_data.present_days or 0
            leave_days = summary_data.leave_days or 0
            absent_days_count = summary_data.absent_days_count or 0
            weekend_days_count = summary_data.weekend_days_count or 0
            holidays_days = summary_data.holidays_days or 0
            late_days_count = summary_data.late_days_count or 0

            # Update counters from summary data if not already calculated from attendance lines
            if not att_dict:  # If no attendance lines processed, use summary data
                present = present_days
                leave = leave_days
                absent = absent_days_count
                weekoff = weekend_days_count
                t_holiday = holidays_days

            _logger.info(
                f"Line No:768 Summary data for employee {employee.id}: present={present}, leave={leave}, absent={absent}, weekend={weekoff}, holiday={t_holiday}, late={late_days_count}")
        else:
            # Handle case when no summary_data - use calculated values from attendance lines
            _logger.info(
                f"No summary data found for employee {employee.id}, using calculated values from attendance lines")

        # Add attendance data to employee dictionary
        emp_dict['attendance'] = att_dict
        if all_leaves:
            emp_dict['all_leave'] = list(set(all_leaves))
        if all_present:
            emp_dict['all_present'] = all_present
        if all_holidays:
            emp_dict['all_holidays'] = all_holidays

        # Get standard check-in time from work schedule
        standard_checkin_hour = 9.0  # Default 9:00 AM
        if employee.resource_calendar_id and employee.resource_calendar_id.attendance_ids:
            morning_schedules = [s for s in employee.resource_calendar_id.attendance_ids if
                                 s.day_period == 'morning']
            if morning_schedules:
                standard_checkin_hour = morning_schedules[0].hour_from

        # Always create summary - use summary_data if available, otherwise use calculated values
        emp_dict['summary'] = {
            'w': summary_data.weekend_days_count if summary_data else weekoff,
            'l': summary_data.leave_days if summary_data else leave,
            'p': summary_data.present_days if summary_data else present,
            'a': summary_data.absent_days_count if summary_data else absent,
            'h': summary_data.holidays_days if summary_data else t_holiday,
            'late': summary_data.late_days_count if summary_data else late,
            'standard_checkin_hour': standard_checkin_hour
        }
        response[0].append(emp_dict)
        response.append({'days': days})
        return response


    @api.model
    def get_tiles_data(self, vals={}):
        user_tz = request.env.user.tz or 'UTC'
        local = pytz.timezone(user_tz)

        dept_val = vals.get('department_id')
        emp_val = vals.get('employee_id')
        period_id = vals.get('period_id')

        # Period is now required - validate it exists
        if not period_id:
            return {
                'all_employee_data': [],
                'all_present': [],
                'all_absent': [],
                'on_leave': [],
                'late_checkin': [],
                'summary': {
                    'present': 0,
                    'absent': 0,
                    'leave': 0,
                    'late': 0,
                    'weekend': 0,
                    'holiday': 0
                }
            }

        try:
            period = self.env['date.range'].browse(int(period_id))
            if not period.exists():
                return {
                    'all_employee_data': [],
                    'all_present': [],
                    'all_absent': [],
                    'on_leave': [],
                    'late_checkin': [],
                    'summary': {
                        'present': 0,
                        'absent': 0,
                        'leave': 0,
                        'late': 0,
                        'weekend': 0,
                        'holiday': 0
                    }
                }
            
            # Use period dates
            start_date = period.date_start
            end_date = period.date_end
        except (ValueError, TypeError):
            return {
                'all_employee_data': [],
                'all_present': [],
                'all_absent': [],
                'on_leave': [],
                'late_checkin': [],
                'summary': {
                    'present': 0,
                    'absent': 0,
                    'leave': 0,
                    'late': 0,
                    'weekend': 0,
                    'holiday': 0
                }
            }

        # If no employee is selected, return empty data
        if not emp_val or emp_val == 'all':
            return {
                'all_employee_data': [],
                'all_present': [],
                'all_absent': [],
                'on_leave': [],
                'late_checkin': [],
                'summary': {
                    'present': 0,
                    'absent': 0,
                    'leave': 0,
                    'late': 0,
                    'weekend': 0,
                    'holiday': 0
                }
            }

        employee_domain = []
        if dept_val and dept_val != 'all':
            employee_domain += [('department_id', '=', int(dept_val))]
        if emp_val and emp_val != 'all':
            employee_domain += [('id', '=', int(emp_val))]

        # Call hr.attendance.summary.temp.get_summary_data() if emp_val exists
        summary_data = None
        if emp_val and emp_val != 'all':
            try:
                # get_summary_data(self, employeeId, startDate, endDate, operating_unit_id, att_utility_pool,
                #                          empJoiningDateMap)
                # start_date and end_date are already set above based on period or month/year
                # Convert date to datetime for the summary data call
                start_datetime = datetime.combine(start_date, datetime.min.time())
                end_datetime = datetime.combine(end_date, datetime.max.time())

                empJoiningDateMap = self.env['hr.attendance.summary.temp'].getJoiningDate(start_datetime, end_datetime,
                                                                                          [int(emp_val)])

                # Get operating_unit_id and att_utility_pool (you may need to adjust these based on your requirements)
                operating_unit_id = None  # Set this based on your business logic
                att_utility_pool = self.env['hr.attendance.summary.temp']  # or appropriate utility pool

                summary_data = self.env['hr.attendance.summary.temp'].get_summary_data(
                    int(emp_val),  # employeeId
                    start_datetime,  # startDate
                    end_datetime,  # endDate
                    operating_unit_id,  # operating_unit_id
                    att_utility_pool,  # att_utility_pool
                    empJoiningDateMap  # empJoiningDateMap
                )
                _logger.info(f"Summary data retrieved for employee {emp_val} in get_tiles_data: {summary_data}")

            except Exception as e:
                _logger.warning(f"Could not retrieve summary data for employee {emp_val} in get_tiles_data: {str(e)}")

        # start_date and end_date are already set above from period

        all_present = []
        all_absent = []
        on_leave = []
        late_checkin = []

        all_employee_data = self.env['hr.employee'].search(employee_domain)

        # Use summary_data if available, otherwise fall back to original logic
        if summary_data:
            _logger.info(f"Using summary_data for summary calculation in get_tiles_data")

            # Get employee ID from summary_data
            employee_id = summary_data.employee_id.id if summary_data.employee_id else None

            if employee_id:
                # Process attendance lines for detailed calculation
                attendance_lines = summary_data.attendance_lines

                for attendance_line in attendance_lines:
                    if attendance_line.status in ['present', 'late', 'long_tour']:
                        all_present.append(employee_id)
                        # Check for late check-in
                        if attendance_line.late_minutes and attendance_line.late_minutes > 0:
                            late_checkin.append(employee_id)
                    elif attendance_line.status == 'leave':
                        on_leave.append(employee_id)
                    elif attendance_line.status == 'absent':
                        all_absent.append(employee_id)
                    # Note: 'weekend', 'weekend_off', 'holiday', 'holiday_off' are not counted in present/absent/leave

                # Also use summary data for counters as backup
                present_days = summary_data.present_days or 0
                leave_days = summary_data.leave_days or 0
                absent_days_count = summary_data.absent_days_count or 0
                weekend_days_count = summary_data.weekend_days_count or 0
                holidays_days = summary_data.holidays_days or 0
                late_days_count = summary_data.late_days_count or 0
                summary = {
                    'present': summary_data.present_days,
                    'absent': summary_data.absent_days_count,
                    'leave': summary_data.leave_days,
                    'late': summary_data.late_days_count,
                    'weekend': weekend_days_count,  # Will be calculated from summary_data if available
                    'holiday': holidays_days  # Will be calculated from summary_data if available
                }

                _logger.info(
                    f"Line no:977 Summary data for employee {employee_id}: present={present_days}, leave={leave_days}, absent={absent_days_count}, weekend={weekend_days_count}, holiday={holidays_days}, late={late_days_count}")
                return {
                    'all_present': present_days,
                    'all_absent': absent_days_count,
                    'on_leave': leave_days,
                    'late_checkin': late_days_count,
                    'summary': summary
                }
        else:
            # Fallback to original logic if summary_data is not available
            _logger.info(f"Using original summary calculation logic in get_tiles_data")
            for employee in all_employee_data:
                attendances = self.env['hr.attendance'].search([
                    ('employee_id', '=', employee.id),
                    ('check_in', '>=', start_date),
                    ('check_in', '<=', end_date)
                ], order='check_in asc', limit=1)

                if attendances:
                    check_in = attendances[0]
                    all_present.append(employee.id)

                    checkin_dt = check_in.check_in.astimezone(local)
                    checkin_hour = checkin_dt.hour + checkin_dt.minute / 60.0
                    weekday = checkin_dt.weekday()

                    calendar = employee.resource_calendar_id
                    if calendar:
                        for schedule in calendar.attendance_ids:
                            if int(schedule.dayofweek) == weekday and schedule.day_period == 'morning':
                                if checkin_hour > schedule.hour_from:
                                    late_checkin.append(employee.id)
                else:
                    leaves = self.env['hr.leave'].search([
                        ('employee_id', '=', employee.id),
                        ('request_date_from', '<=', end_date),
                        ('request_date_to', '>=', start_date),
                        ('state', '=', 'validate'),
                    ])
                    if leaves:
                        on_leave.append(employee.id)
                    else:
                        all_absent.append(employee.id)

        # Calculate summary from the lists
        summary = {
            'present': len(set(all_present)),
            'absent': len(set(all_absent)),
            'leave': len(set(on_leave)),
            'late': len(set(late_checkin)),
            'weekend': 0,  # Will be calculated from summary_data if available
            'holiday': 0  # Will be calculated from summary_data if available
        }

        # If we have summary_data, use it for weekend and holiday counts
        if summary_data and hasattr(summary_data, 'weekend_days_count'):
            summary['weekend'] = summary_data.weekend_days_count or 0
            summary['holiday'] = summary_data.holidays_days or 0

        return {
            'all_employee_data': all_employee_data.ids,
            'all_present': all_present,
            'all_absent': all_absent,
            'on_leave': on_leave,
            'late_checkin': late_checkin,
            'summary': summary
        }

    @api.model
    def load_attendance_list_data(self, vals={}):
        dept_val = vals.get('department_id')
        emp_val = vals.get('employee_id')
        period_id = vals.get('period_id')

        if not period_id:
            return []

        try:
            period = self.env['date.range'].browse(int(period_id))
            if not period.exists():
                return []
            start_date = period.date_start
            end_date = period.date_end
        except Exception:
            return []

        employee_domain = []
        if dept_val and dept_val != 'all':
            dept_id = int(dept_val)
            employee_domain += [('employee_id.department_id', '=', dept_id)]
        if emp_val and emp_val != 'all':
            employee_id = int(emp_val)
            employee_domain += [('employee_id', '=', employee_id)]

        domain = employee_domain + [
            ('request_date_from', '<=', end_date),
            ('request_date_to', '>=', start_date),
            ('state', 'in', ['validate'])
        ]

        return self.env['hr.leave'].search_read(
            domain,
            ['employee_id', 'holiday_status_id', 'request_date_from', 'request_date_to', 'number_of_days', 'name', 'state'],
            order='request_date_from asc'
        )

    @api.model
    def load_leave_allocation_summary(self, vals={}):
        """Get leave allocation summary for selected employee and period"""
        emp_val = vals.get('employee_id')
        period_id = vals.get('period_id')

        if not period_id or not emp_val or emp_val == 'all':
            return []

        try:
            period = self.env['date.range'].browse(int(period_id))
            if not period.exists():
                return []
            start_date = period.date_start
            end_date = period.date_end
        except Exception:
            return []

        employee_id = int(emp_val)
        
        # Get all leave types
        leave_types = self.env['hr.leave.type'].search([])
        summary_data = []
        
        for leave_type in leave_types:
            # Get allocated days for this leave type
            allocation = self.env['hr.leave.allocation'].search([
                ('employee_id', '=', employee_id),
                ('holiday_status_id', '=', leave_type.id),
                ('state', '=', 'validate')
            ], limit=1)
            
            allocated_days = allocation.number_of_days if allocation else 0
            
            # Get taken days in the selected period
            taken_leaves = self.env['hr.leave'].search([
                ('employee_id', '=', employee_id),
                ('holiday_status_id', '=', leave_type.id),
                ('state', 'in', ['validate'])
            ])
            
            taken_days = sum(taken_leaves.mapped('number_of_days'))
            remaining_days = allocated_days - taken_days
            
            summary_data.append({
                'leave_type_name': leave_type.name,
                'allocated': allocated_days,
                'taken': taken_days,
                'remaining': remaining_days
            })
        
        return summary_data

    @api.model
    def load_users_and_partners(self):
        # Get periods filtered by is_holiday_month and company_id
        periods = []
        # Get all companies the user has access to
        user_companies = self.env.user.company_ids
        period_domain = []
        
        # Filter by company_id (all user companies)
        if user_companies:
            period_domain.append(('company_id', 'in', user_companies.ids))
        
        # Check if is_holiday_month field exists on date.range.type model
        date_range_type_model = self.env['date.range.type']
        has_holiday_month_field = 'holiday_month' in date_range_type_model._fields
        
        if has_holiday_month_field:
            # Filter by type where is_holiday_month is True
            period_domain.append(('type_id.holiday_month', '=', True))
        
        try:
            periods = self.env['date.range'].sudo().search_read(period_domain, ['id', 'name', 'date_start'], order='date_start desc', limit=50)
        except (ValueError, Exception) as e:
            _logger.warning('Could not load date ranges with filters: %s', str(e))
            # Fallback: try without is_holiday_month filter if field doesn't exist or filter fails
            try:
                fallback_domain = []
                if user_companies:
                    fallback_domain.append(('company_id', 'in', user_companies.ids))
                periods = self.env['date.range'].sudo().search_read(fallback_domain, ['id', 'name', 'date_start'], order='date_start desc', limit=50)
            except Exception as e2:
                _logger.warning('Could not load date ranges with company filter: %s', str(e2))
                # Final fallback: try without any filters
                try:
                    periods = self.env['date.range'].sudo().search_read([], ['id', 'name', 'date_start'], order='date_start desc', limit=50)
                except Exception as e3:
                    _logger.error('Could not load any date ranges: %s', str(e3))

        return {
            'department': self.env['hr.department'].sudo().search_read([], ['name']),
            'employee': self.env['hr.employee'].sudo().search_read([], ['name', 'job_id', 'identification_id']),
            'period': periods,
            'user_name': self.env.user.name,
            'user_img': False
        }

    @api.model
    def get_daily_summary_info(self, date=None):
        """
        Get daily attendance summary for a specific date.
        
        Args:
            date: Date string (YYYY-MM-DD) or date object. If None, uses today's date.
        
        Returns:
            Dictionary containing daily attendance summary
        """
        _logger.info(f"get_daily_summary_info called with date: {date}, type: {type(date)}")

        # Normalize date input
        if date is None:
            date = fields.Date.today()
            _logger.info(f"Date was None, using today: {date}")
        elif isinstance(date, str):
            # convert string to date
            try:
                date = fields.Date.from_string(date)
                _logger.info(f"Converted date string to date object: {date}")
            except Exception as e:
                _logger.error(f"Error converting date string '{date}': {e}")
                date = fields.Date.today()
        elif isinstance(date, datetime.date):  # Fixed: use datetime.date instead of date
            _logger.info(f"Date is already a date object: {date}")
            pass  # already a date
        else:
            _logger.warning(f"Invalid date type: {type(date)}, using today's date")
            date = fields.Date.today()

        # Convert date to string for API calls
        date_str = fields.Date.to_string(date)

        # Fetch full leave, short leave, and long tour data using string date
        full_leave_data = self.get_employee_full_leave_for_day(date_str)
        short_leave_data = self.get_employee_short_leave_for_day(date_str)
        long_tour_data = self.get_employee_long_tour_for_day(date_str)
        short_tour_data = self.get_employee_short_tour_for_day(date_str)
        absent_data = self.get_employee_absent_for_day(date_str)
        # TODO: Uncomment when ready to release duty not started feature
        # duty_not_start_data = self.get_employee_duty_not_start_for_day(date_str)
        
        # Get total employees count
        total_employees = self.search_count([('company_id','=',self.env.company.id),'|',('last_employment_date','>=', date), ('last_employment_date','=', False)])

        # Helper function to transform leave data to template format
        def transform_leave_data(leave, index=0):
            """Transform leave data to match template format"""
            # Generate a unique ID: prefer employee_id, fallback to identification_id, then index
            employee_id = leave.get('employee_id')
            if not employee_id:
                identification_id = leave.get('identification_id', '')
                # Use identification_id as ID if available, otherwise use index
                employee_id = identification_id if identification_id else index
            
            return {
                'id': employee_id,
                'name': leave.get('employee_name', ''),
                'department': leave.get('department_name', '') or 'N/A',
                'identification_id': leave.get('identification_id', '') or 'N/A',
                'job_position': leave.get('job_position', '') or 'N/A',
            }
        
        # Transform full leave data to match template format
        employees_on_full_leave = []
        if full_leave_data and isinstance(full_leave_data, dict):
            full_leaves = full_leave_data.get('full_leaves', [])
            for index, leave in enumerate(full_leaves):
                employees_on_full_leave.append(transform_leave_data(leave, index))
        
        # Transform short leave data to match template format
        employees_on_short_leave = []
        if short_leave_data and isinstance(short_leave_data, dict):
            short_leaves = short_leave_data.get('short_leaves', [])
            for index, leave in enumerate(short_leaves):
                employees_on_short_leave.append(transform_leave_data(leave, index))
        
        # Transform long tour data to match template format
        employees_on_long_tour = []
        if long_tour_data and isinstance(long_tour_data, dict):
            long_tours = long_tour_data.get('long_tours', [])
            for index, tour in enumerate(long_tours):
                employees_on_long_tour.append(transform_leave_data(tour, index))
        
        # Transform short tour data to match template format
        employees_on_short_tour = []
        if short_tour_data and isinstance(short_tour_data, dict):
            short_tours = short_tour_data.get('short_tours', [])
            for index, tour in enumerate(short_tours):
                employees_on_short_tour.append(transform_leave_data(tour, index))

        employees_absent = []
        if absent_data and isinstance(absent_data, dict):
            for index, row in enumerate(absent_data.get('absences', [])):
                employees_absent.append({
                    'id': row.get('id'),
                    'name': row.get('name', ''),
                    'department': row.get('department', '') or 'N/A',
                    'identification_id': row.get('identification_id', '') or 'N/A',
                    'job_position': row.get('job_position', '') or 'N/A',
                })
        
        # TODO: Uncomment when ready to release duty not started feature
        # Transform duty not started data to match template format
        # employees_duty_not_started = []
        # if duty_not_start_data and isinstance(duty_not_start_data, dict):
        #     duty_not_started = duty_not_start_data.get('duty_not_started', [])
        #     for index, duty in enumerate(duty_not_started):
        #         employees_duty_not_started.append(transform_leave_data(duty, index))
        
        # Build summary dictionary with separate arrays and counts
        summary = {
            'date': fields.Date.to_string(date),
            'total_employees': total_employees,
            'employees_on_full_leave': employees_on_full_leave,
            'employees_on_full_leave_count': len(employees_on_full_leave),
            'employees_on_short_leave': employees_on_short_leave,
            'employees_on_short_leave_count': len(employees_on_short_leave),
            'employees_on_long_tour': employees_on_long_tour,
            'employees_on_long_tour_count': len(employees_on_long_tour),
            'employees_on_short_tour': employees_on_short_tour,
            'employees_on_short_tour_count': len(employees_on_short_tour),
            'employees_absent': employees_absent,
            'employees_absent_count': len(employees_absent),
            # TODO: Uncomment when ready to release duty not started feature
            # 'employees_duty_not_started': employees_duty_not_started,
            # 'employees_duty_not_started_count': len(employees_duty_not_started),
        }
        
        _logger.info(
            f"Returning summary with date: {summary.get('date')}, total_employees: {total_employees}, "
            f"full_leave_count: {len(employees_on_full_leave)}, short_leave_count: {len(employees_on_short_leave)}, "
            f"long_tour_count: {len(employees_on_long_tour)}, short_tour_count: {len(employees_on_short_tour)}, "
            f"absent_count: {len(employees_absent)}"
        )  # TODO: Add duty_not_started_count when ready
        
        return summary