from odoo import api, fields, models
from datetime import datetime, timedelta

class HrEmployee(models.Model):
    _inherit = "hr.employee"

    # department_id = fields.Many2one('hr.department', string='Department', required=True)
    # tin_req = fields.Boolean(string='TIN Applicable')
    # tin = fields.Char(string='TIN')
    #
    # employee_sequence = fields.Integer("Employee Sequence")
    last_employment_date = fields.Date(
        string='Last Date of Employment',
        help='Date of last employment.',
        groups="hr.group_hr_user",
    )

    # total_pf = fields.Float(compute='_compute_total_pf', string='Total PF')

    #### Need to implement _compute_months_service considering the last employement date
    # def _compute_months_service(self):

    # @api.multi
    # def name_get(self):
    #     result = []
    #     for record in self:
    #         name = record.name
    #         if record.job_id:
    #             name = "%s [%s]" % (name, record.job_id.name_get()[0][1])
    #         result.append((record.id, name))
    #     return result

    def get_daily_attendance_summary(self, date=None):
        if not date:
            date = fields.Date.today()

        total_employees = self.env['hr.employee'].search_count([
            ('last_employment_date', '=', False)
        ])

        leave_records = self.env['hr.leave'].search([
            ('state', '=', 'validate'),
            ('request_date_from', '<=', date),
            ('request_date_to', '>=', date),
        ])

        employees_on_leave = leave_records.mapped('employee_id')

        employees_on_leave_list = [
            {
                'id': emp.id,
                'name': emp.name,
                'department': emp.department_id.name if emp.department_id else '',
                'identification_id': emp.identification_id if emp.identification_id else '',
            }
            for emp in employees_on_leave
        ]

        summary = {
            'date': date,
            'total_employees': total_employees,
            'employees_on_leave_count': len(employees_on_leave),
            'employees_on_leave': employees_on_leave_list,
        }

        return summary

    @api.model
    def get_employee_count(self,start_date):
        accessible_employees = self.search_count([('company_id','=',self.env.company.id),'|',('last_employment_date','>=', start_date), ('last_employment_date','=', False)])
        return accessible_employees

    @api.model
    def get_employee_full_leave_for_day(self, start_date):
        # Report generation time
        report_generation_time = fields.Datetime.now()

        # Convert string date to date object
        date_from = datetime.strptime(start_date, '%Y-%m-%d').date()

        # Get accessible employees based on record rules
        accessible_employees = self.env['hr.employee'].search([])
        employee_ids = tuple(accessible_employees.ids)

        # SQL query
        query = """
            SELECT 
                he.name AS employee_name,
                he.identification_id,
                hj.name->>'en_US' AS job_position,
                hd.name AS department_name
            FROM hr_leave hl
            JOIN hr_employee he ON he.id = hl.employee_id
            JOIN hr_leave_type hlt ON hlt.id = hl.holiday_status_id
            LEFT JOIN hr_job hj ON hj.id = he.job_id
            LEFT JOIN hr_department hd ON hd.id = he.department_id
            WHERE hl.state = 'validate'
                AND hlt.request_unit = 'day'
                AND %s::date BETWEEN hl.date_from::date AND hl.date_to::date
                AND hl.employee_id IN %s
            ORDER BY hl.date_from DESC
        """
        
        # Execute the query and fetch results
        self.env.cr.execute(query, (date_from, employee_ids))
        full_leaves_data = self.env.cr.dictfetchall()
        
        return {
            'report_generation_time': report_generation_time,
            'full_leaves': full_leaves_data,
        }

    @api.model
    def get_employee_short_leave_for_day(self, start_date):
        # Report generation time
        report_generation_time = fields.Datetime.now()

        # Convert string date to date object
        date_from = datetime.strptime(start_date, '%Y-%m-%d').date()

        # Get accessible employees based on record rules
        accessible_employees = self.env['hr.employee'].search([])
        employee_ids = tuple(accessible_employees.ids)

        # SQL query
        query = """
            SELECT 
                he.name AS employee_name,
                he.identification_id,
                hj.name->>'en_US' AS job_position,
                hd.name AS department_name
            FROM hr_leave hl
            JOIN hr_employee he ON he.id = hl.employee_id
            JOIN hr_leave_type hlt ON hlt.id = hl.holiday_status_id
            LEFT JOIN hr_job hj ON hj.id = he.job_id
            LEFT JOIN hr_department hd ON hd.id = he.department_id
            WHERE hl.state = 'validate'
                AND hlt.request_unit != 'day'
                AND %s::date BETWEEN hl.date_from::date AND hl.date_to::date
                AND hl.employee_id IN %s
            ORDER BY hl.date_from DESC
        """
        
        # Execute the query and fetch results
        self.env.cr.execute(query, (date_from, employee_ids))
        short_leaves_data = self.env.cr.dictfetchall()
        
        return {
            'report_generation_time': report_generation_time,
            'short_leaves': short_leaves_data,
        }

    @api.model
    def get_employee_long_tour_for_day(self, start_date):
        # Report generation time
        report_generation_time = fields.Datetime.now()

        # Convert string date to date object
        date_from = datetime.strptime(start_date, '%Y-%m-%d').date()

        # Get accessible employees based on record rules
        accessible_employees = self.env['hr.employee'].search([])
        employee_ids = tuple(accessible_employees.ids)

        # SQL query
        query = """
            SELECT 
                he.name AS employee_name,
                he.identification_id,
                hj.name->>'en_US' AS job_position,
                hd.name AS department_name
            FROM hr_employee_tour het
            JOIN hr_employee he ON he.id = het.employee_id
            LEFT JOIN hr_job hj ON hj.id = he.job_id
            LEFT JOIN hr_department hd ON hd.id = he.department_id
            WHERE het.state = 'validate'
                AND het.span_of_tour = 'long'
                AND %s::date BETWEEN het.date_from::date AND het.date_to::date
                AND het.employee_id IN %s
            ORDER BY het.date_from DESC
        """
        
        # Execute the query and fetch results
        self.env.cr.execute(query, (date_from, employee_ids))
        long_tour_data = self.env.cr.dictfetchall()
        
        return {
            'report_generation_time': report_generation_time,
            'long_tours': long_tour_data,
        }

    @api.model
    def get_employee_short_tour_for_day(self, start_date):
        # Report generation time
        report_generation_time = fields.Datetime.now()

        # Convert string date to date object
        date_from = datetime.strptime(start_date, '%Y-%m-%d').date()

        # Get accessible employees based on record rules
        accessible_employees = self.env['hr.employee'].search([])
        employee_ids = tuple(accessible_employees.ids)

        # SQL query
        query = """
            SELECT 
                he.name AS employee_name,
                he.identification_id,
                hj.name->>'en_US' AS job_position,
                hd.name AS department_name
            FROM hr_employee_tour het
            JOIN hr_employee he ON he.id = het.employee_id
            LEFT JOIN hr_job hj ON hj.id = he.job_id
            LEFT JOIN hr_department hd ON hd.id = he.department_id
            WHERE het.state = 'validate'
                AND het.span_of_tour = 'short'
                AND %s::date BETWEEN het.short_tour_time_from::date AND het.short_tour_time_to::date
                AND het.employee_id IN %s
            ORDER BY het.date_from DESC
        """
        
        # Execute the query and fetch results
        self.env.cr.execute(query, (date_from, employee_ids))
        short_tour_data = self.env.cr.dictfetchall()
        
        return {
            'report_generation_time': report_generation_time,
            'short_tours': short_tour_data,
        }

    @api.model
    def get_employee_absent_for_day(self, start_date):
        """Employees absent on ``start_date`` using the same logic as Daily Absent Report."""
        report_generation_time = fields.Datetime.now()
        date_from = datetime.strptime(start_date, '%Y-%m-%d').date()
        scoped_employees = self.search([
            ('company_id', '=', self.env.company.id),
            '|', ('last_employment_date', '>=', date_from), ('last_employment_date', '=', False),
        ])
        if not scoped_employees:
            return {
                'report_generation_time': report_generation_time,
                'absences': [],
            }

        sections = self.get_daily_absent_report_data(date_from, date_from, scoped_employees.ids)
        if not sections:
            return {
                'report_generation_time': report_generation_time,
                'absences': [],
            }

        absent_rows = sections[0].get('absent_rows', [])
        absences = []
        for row in absent_rows:
            absences.append({
                'id': row.get('employee_id') or row.get('id'),
                'name': row.get('name') or '',
                'department': row.get('department') or 'N/A',
                'identification_id': row.get('id') or 'N/A',
                'job_position': row.get('designation') or 'N/A',
            })

        return {
            'report_generation_time': report_generation_time,
            'absences': absences,
        }

    @api.model
    def get_daily_absent_report_data(self, start_date, end_date, employee_ids):
        """Build date-wise absent sections for the Daily Absent PDF/XLSX report."""
        if isinstance(start_date, str):
            start_date = fields.Date.from_string(start_date)
        if isinstance(end_date, str):
            end_date = fields.Date.from_string(end_date)
        if not start_date or not end_date:
            return []

        employee_domain = [('id', 'in', employee_ids)] if employee_ids else []
        employees = self.search(employee_domain, order='company_id, name')
        processor = self.env['hr.attendance.summary.temp']
        att_utility_pool = self.env['attendance.utility']

        report_sections = []
        curr_date = start_date
        while curr_date <= end_date:
            absent_rows = []
            day_start = datetime.combine(curr_date, datetime.min.time())
            day_end = day_start + timedelta(days=1)

            scoped_ids = employees.ids
            if not scoped_ids:
                curr_date += timedelta(days=1)
                continue

            attendance_sql = """
                SELECT DISTINCT ha.employee_id
                FROM hr_attendance ha
                WHERE ha.employee_id IN %s
                  AND (
                        (ha.check_in < %s AND COALESCE(ha.check_out, ha.check_in) >= %s)
                        OR (ha.check_out IS NULL AND ha.check_in::date = %s::date)
                      )
            """
            self.env.cr.execute(attendance_sql, (tuple(scoped_ids), day_end, day_start, day_start))
            present_emp_ids = {row[0] for row in self.env.cr.fetchall()}
            candidate_ids = [emp_id for emp_id in scoped_ids if emp_id not in present_emp_ids]
            if not candidate_ids:
                curr_date += timedelta(days=1)
                continue

            for emp in self.browse(candidate_ids):
                # 1) Employment window
                if emp.initial_employment_date and curr_date < emp.initial_employment_date:
                    continue
                if emp.last_employment_date and curr_date > emp.last_employment_date:
                    continue

                curr_dt = datetime.combine(curr_date, datetime.min.time())

                # 2) Holiday status with contract applicability
                operating_unit_id = emp.default_operating_unit_id.id if emp.default_operating_unit_id else False
                holiday_map_for_day = att_utility_pool.getHolidaysByUnitDateRange(operating_unit_id, curr_dt, curr_dt)
                is_holiday = processor.checkOnHolidays(curr_dt, holiday_map_for_day, emp, att_utility_pool)
                if is_holiday and emp.contract_id and emp.contract_id.is_public_holiday_applicable:
                    continue

                # 3) Paid leave
                if att_utility_pool.checkOnPersonalLeave(emp, curr_dt):
                    continue

                # 4) Unpaid leave
                if att_utility_pool.checkOnUnpaidLeave(emp.id, curr_dt):
                    continue

                # 5) Roster existence
                one_day = timedelta(days=1)
                pre_start = curr_dt - one_day
                post_end = curr_dt + one_day
                duty_map = att_utility_pool.getDutyTimeByEmployeeId(emp.id, pre_start, post_end)
                if not duty_map:
                    continue

                # 6) Long tour
                long_tour_map = att_utility_pool.getLongTourByEmployeeId(emp.id, curr_dt, curr_dt)
                if long_tour_map and processor.check_long_tour(curr_dt, long_tour_map, att_utility_pool):
                    continue

                # Exclude duty-not-started employees from absent.
                alter_map = att_utility_pool.buildAlterDutyTime(curr_date, curr_date, emp.id)
                duty_obj = alter_map.get(processor.getStrFromDate(curr_dt)) or duty_map.get(
                    processor.getStrFromDate(curr_dt)
                )
                # No duty on the exact date means off-day/weekend; do not mark absent.
                if not duty_obj:
                    continue
                if duty_obj and processor._is_duty_not_started(curr_date, duty_obj.startDutyTime):
                    continue

                absent_rows.append({
                    'employee_id': emp.id,
                    'id': emp.identification_id or '',
                    'name': emp.name or '',
                    'designation': emp.job_id.name if emp.job_id else '',
                    'department': emp.department_id.name if emp.department_id else '',
                    'date_of_joining': str(emp.initial_employment_date) if emp.initial_employment_date else '',
                    'work_location': emp.work_location_id.name if emp.work_location_id else '',
                    'company_name': emp.company_id.name if emp.company_id else '',
                    'status': 'Absent',
                    'remarks': 'A',
                })

            # If a day has no absent employees, skip this date section entirely.
            if absent_rows:
                report_sections.append({
                    'date': str(curr_date),
                    'absent_rows': absent_rows,
                })
            curr_date += timedelta(days=1)

        return report_sections

    @api.model
    def get_missing_punch_report_data(self, start_date, end_date, employee_ids):
        """Build flat rows for attendance entries with missing check-in/check-out."""
        if isinstance(start_date, str):
            start_date = fields.Date.from_string(start_date)
        if isinstance(end_date, str):
            end_date = fields.Date.from_string(end_date)
        if not start_date or not end_date or not employee_ids:
            return []

        query = """
            SELECT
                ha.id AS attendance_id,
                COALESCE(ha.check_in::date, ha.check_out::date) AS duty_date,
                he.id AS employee_id,
                he.identification_id,
                he.name AS employee_name,
                hj.name->>'en_US' AS designation,
                hd.name AS department_name,
                he.initial_employment_date,
                hwl.name AS work_location,
                rc.name AS company_name,
                ha.check_in,
                ha.check_out
            FROM hr_attendance ha
            JOIN hr_employee he ON he.id = ha.employee_id
            LEFT JOIN hr_job hj ON hj.id = he.job_id
            LEFT JOIN hr_department hd ON hd.id = he.department_id
            LEFT JOIN hr_work_location hwl ON hwl.id = he.work_location_id
            LEFT JOIN res_company rc ON rc.id = he.company_id
            WHERE
                ha.employee_id IN %s
                AND (ha.check_in IS NULL OR ha.check_out IS NULL)
                AND COALESCE(ha.check_in::date, ha.check_out::date) BETWEEN %s AND %s
            ORDER BY COALESCE(ha.check_in, ha.check_out), he.name
        """
        self.env.cr.execute(query, (tuple(employee_ids), start_date, end_date))
        query_rows = self.env.cr.dictfetchall()

        def _safe_text(value):
            if isinstance(value, dict):
                return (
                    value.get('en_US')
                    or value.get('en_GB')
                    or next((v for v in value.values() if v), '')
                )
            return value or ''

        report_rows = []
        for row in query_rows:
            if row.get('check_in') is None and row.get('check_out') is None:
                remarks = 'Check In/Out Missing'
            elif row.get('check_in') is None:
                remarks = 'Check In Missing'
            else:
                remarks = 'Check Out Missing'

            check_in_display = '0'
            if row.get('check_in'):
                check_in_local = fields.Datetime.context_timestamp(self, row.get('check_in'))
                check_in_display = check_in_local.strftime('%H:%M')

            check_out_display = '0'
            if row.get('check_out'):
                check_out_local = fields.Datetime.context_timestamp(self, row.get('check_out'))
                check_out_display = check_out_local.strftime('%H:%M')

            report_rows.append({
                'date': str(row.get('duty_date') or ''),
                'id': row.get('identification_id') or '',
                'name': _safe_text(row.get('employee_name')),
                'designation': _safe_text(row.get('designation')),
                'department': _safe_text(row.get('department_name')),
                'date_of_joining': str(row.get('initial_employment_date') or ''),
                'work_location': _safe_text(row.get('work_location')),
                'company_name': _safe_text(row.get('company_name')),
                'check_in': check_in_display,
                'check_out': check_out_display,
                'remarks': remarks,
            })

        return report_rows

    @api.model
    def get_employee_duty_not_start_for_day(self, start_date):
        # Report generation time
        report_generation_time = fields.Datetime.now()

        # Convert string date to date object
        date_from = datetime.strptime(start_date, '%Y-%m-%d').date()

        # Get accessible employees based on record rules
        accessible_employees = self.env['hr.employee'].search([])
        employee_ids = tuple(accessible_employees.ids)

        # Get current hour for comparison
        current_hour = fields.Datetime.now().time().hour

        # SQL query
        query = """
            SELECT 
                he.name AS employee_name,
                he.identification_id,
                hj.name->>'en_US' AS job_position,
                hd.name AS department_name
            FROM hr_shifting_history hsh
            JOIN hr_employee he ON he.id = hsh.employee_id
            JOIN resource_calendar rc ON rc.id = hsh.shift_id
            JOIN resource_calendar_attendance rca ON rca.calendar_id = rc.id
            LEFT JOIN hr_job hj ON hj.id = he.job_id
            LEFT JOIN hr_department hd ON hd.id = he.department_id
            WHERE rc.state = 'approved'
                AND %s::date BETWEEN hsh.effective_from::date AND hsh.effective_end::date
                AND (rca.dayofweek = EXTRACT(DOW FROM %s::date)::text OR rca.date_from::date = %s::date)
                AND rca.hour_from > %s
                AND hsh.employee_id IN %s
            ORDER BY rca.hour_from ASC
        """
        
        # Execute the query and fetch results
        self.env.cr.execute(query, (date_from, date_from, date_from, current_hour, employee_ids))
        duty_data = self.env.cr.dictfetchall()
        
        return {
            'report_generation_time': report_generation_time,
            'duty_not_started': duty_data,
        }

    # @api.one
    # def _compute_total_pf(self):
    #     for name in self:
    #         payslip_line = name.suspend_security().env['hr.payslip.line'].search([('employee_id','=',name.id)])
    #         for rec in payslip_line:
    #                 if rec.code == 'EPMF':
    #                     self.total_pf += abs(rec.total)