from odoo import models
from io import BytesIO
import xlsxwriter
import base64

class MonthlySalarySheetXlsx(models.AbstractModel):
    _name = 'report.bquick_hr_payroll.monthly_salary_sheet_xlsx'
    _inherit = 'report.report_xlsx.abstract'

    _description = 'Monthly Salary Sheet Excel Report'

    def _to_num(self, val):
        """Coerce value to number; report_data may supply attendance as str (e.g. integer-formatted)."""
        if val is None:
            return 0
        if isinstance(val, str):
            try:
                return float(str(val).replace(',', '').strip())
            except (ValueError, TypeError):
                return 0
        return float(val)

    def generate_xlsx_report(self, workbook, data, objs):
        # Formats
        bold = workbook.add_format({'bold': True, 'align': 'center'})
        border = workbook.add_format({'border': 1})
        border_bold = workbook.add_format({'bold': True, 'border': 1, 'align': 'center'})
        wrap = workbook.add_format({'text_wrap': True, 'valign': 'top'})
        header_format = workbook.add_format({'bold': True, 'border': 1, 'align': 'center', 'bg_color': '#D3D3D3'})
        
        # Get data from the enhanced monthly salary sheet report
        payslip_run_pool = self.env['hr.payslip.run']
        docs = payslip_run_pool.browse(data.get('active_id'))
        report_type = data.get('report_type', 'all')
        
        # Generate the same data as the enhanced monthly salary sheet
        report_data = self.env['report.bquick_hr_payroll.enhanced_monthly_salary_sheet']._get_report_values(data.get('active_id'), data)
        
        # Create three sheets with the same data
        self._create_overall_summary_sheet(workbook, report_data, header_format, border_bold, border)
        self._create_work_location_summary_sheet(workbook, report_data, header_format, border_bold, border)
        self._create_salary_sheet_details_sheet(workbook, report_data, header_format, border_bold, border)

    def _create_overall_summary_sheet(self, workbook, report_data, header_format, border_bold, border):
        """Create the Overall Summary sheet"""
        sheet = workbook.add_worksheet('Overall Summary')
        row = 0
        data = report_data.get('data', {})
        is_festival_bonus = data.get('type') == '1'

        bold = workbook.add_format({'bold': True, 'align': 'center'})
        left_bold = workbook.add_format({'bold': True})

        # Title
        if is_festival_bonus:
            sheet.merge_range(row, 0, row, 6, 'EMPLOYEE BONUS SHEET - OVERALL SUMMARY', header_format)
        else:
            sheet.merge_range(row, 0, row, 6, 'MONTHLY SALARY SHEET - OVERALL SUMMARY', header_format)
        row += 2

        # Header line: Description, Period, Days in Period, State, Type, (Festival Date, Festival Name if bonus)
        sheet.write(row, 0, 'Description:', left_bold)
        sheet.write(row, 1, data.get('name', ''), border)
        sheet.write(row, 2, 'Period:', left_bold)
        sheet.write(row, 3, report_data.get('payslip_period', ''), border)
        sheet.write(row, 4, 'Days in Period:', left_bold)
        sheet.write(row, 5, report_data.get('period_days', ''), border)
        row += 1
        sheet.write(row, 0, 'State:', left_bold)
        sheet.write(row, 1, data.get('state', ''), border)
        sheet.write(row, 2, 'Type:', left_bold)
        sheet.write(row, 3, data.get('type_label', ''), border)
        if is_festival_bonus and data.get('festival_date'):
            sheet.write(row, 4, 'Festival Date:', left_bold)
            sheet.write(row, 5, data.get('festival_date', ''), border)
        row += 1
        if is_festival_bonus and data.get('festival_type_name'):
            sheet.write(row, 0, 'Festival Name:', left_bold)
            sheet.write(row, 1, data.get('festival_type_name', ''), border)
            row += 1
        row += 1

        # Employee Count
        sheet.write(row, 0, 'Total Employees:', bold)
        sheet.write(row, 1, report_data.get('overall_summary', {}).get('total_employees', 0), border)
        row += 2

        # Attendance Summary (skip for Festival Bonus)
        if not is_festival_bonus:
            sheet.merge_range(row, 0, row, 6, 'ATTENDANCE SUMMARY', header_format)
            row += 1

            attendance_headers = ['P. Day', 'W. Day & P. Hol.', 'P. Leave', 'U. Leave', 'ABS', 'NIS', 'Total Days']
            for col, header in enumerate(attendance_headers):
                sheet.write(row, col, header, header_format)
            row += 1

            attendance_data = report_data.get('overall_summary', {}).get('attendance_summary', {})
            attendance_values = [
                self._to_num(attendance_data.get('total_present_days', 0)),
                self._to_num(attendance_data.get('total_weekend_days', 0)),
                self._to_num(attendance_data.get('total_paid_holiday_days', 0)),
                self._to_num(attendance_data.get('total_unpaid_holiday_days', 0)),
                self._to_num(attendance_data.get('total_absent_days', 0)),
                self._to_num(attendance_data.get('total_nis_days', 0)),
                self._to_num(attendance_data.get('total_days_in_month', 0))
            ]

            for col, value in enumerate(attendance_values):
                sheet.write(row, col, value, border)
            row += 2

        # Salary Summary
        sheet.merge_range(row, 0, row, 1, 'SALARY SUMMARY', header_format)
        row += 1
        
        salary_summary = report_data.get('overall_summary', {}).get('salary_summary', {})
        if salary_summary:
            # Headers
            sheet.write(row, 0, 'Salary Component', header_format)
            sheet.write(row, 1, 'Total Amount', header_format)
            row += 1
            
            # Data
            for component, amount in salary_summary.items():
                sheet.write(row, 0, component, border)
                sheet.write(row, 1, amount, border)
                row += 1
        
        # Total Amount
        row += 1
        sheet.write(row, 0, 'TOTAL AMOUNT:', bold)
        sheet.write(row, 1, report_data.get('total_sum', ''), border_bold)
        row += 1
        
        sheet.write(row, 0, 'Amount in Words:', bold)
        sheet.write(row, 1, report_data.get('amt_to_word', ''), border)
        
        # Auto-adjust column widths
        sheet.set_column(0, 0, 25)
        sheet.set_column(1, 5, 15)

    def _create_work_location_summary_sheet(self, workbook, report_data, header_format, border_bold, border):
        """Create the Work Location Summary sheet"""
        sheet = workbook.add_worksheet('Work Location Summary')
        row = 0
        data = report_data.get('data', {})
        is_festival_bonus = data.get('type') == '1'

        bold = workbook.add_format({'bold': True, 'align': 'center'})
        section_format = workbook.add_format({'bold': True, 'align': 'center', 'bg_color': '#E6E6E6'})
        total_format = workbook.add_format({'bold': True, 'border': 1, 'align': 'center'})

        work_location_summary = report_data.get('work_location_summary', {})
        rules = report_data.get('rules', [])

        if work_location_summary:
            if is_festival_bonus:
                # Festival Bonus: Work Location, Employees, Salary Details only
                sheet.merge_range(row, 0, row, 0, 'Work Location', section_format)
                sheet.merge_range(row, 1, row, 1, 'Employees', section_format)
                salary_start_col = 2
                salary_end_col = 1 + len(rules)
                if salary_end_col >= salary_start_col:
                    sheet.merge_range(row, salary_start_col, row, salary_end_col, 'Salary Details', section_format)
            else:
                # Section headers
                sheet.merge_range(row, 0, row, 0, 'Work Location', section_format)
                sheet.merge_range(row, 1, row, 1, 'Employees', section_format)
                sheet.merge_range(row, 2, row, 8, 'Attendance Details', section_format)
                salary_start_col = 9
                salary_end_col = 8 + len(rules)
                if salary_end_col >= salary_start_col:
                    sheet.merge_range(row, salary_start_col, row, salary_end_col, 'Salary Details', section_format)
            row += 1

            # Column headers
            if is_festival_bonus:
                headers = ['Work Location', 'Count']
            else:
                headers = ['Work Location', 'Count', 'P. Day', 'W. Day & P. Hol.', 'P. Leave', 'U. Leave', 'ABS', 'NIS', 'Total Days']
            for rule in rules:
                headers.append(rule.get('name', rule.get('code', '')))

            for col, header in enumerate(headers):
                sheet.write(row, col, header, header_format)
            row += 1

            totals = {'employee_count': 0}
            if not is_festival_bonus:
                totals.update({
                    'total_present_days': 0,
                    'total_weekend_days': 0,
                    'total_paid_holiday_days': 0,
                    'total_unpaid_holiday_days': 0,
                    'total_absent_days': 0,
                    'total_nis_days': 0,
                    'total_days_in_month': 0,
                })
            salary_totals = {}
            for rule in rules:
                salary_totals[rule.get('code', '')] = 0

            for location_name, location_data in work_location_summary.items():
                col = 0
                sheet.write(row, col, location_name, border)
                col += 1
                sheet.write(row, col, location_data.get('employee_count', 0), border)
                totals['employee_count'] += location_data.get('employee_count', 0)
                col += 1

                if not is_festival_bonus:
                    attendance = location_data.get('attendance_summary', {})
                    for key in ('total_present_days', 'total_weekend_days', 'total_paid_holiday_days',
                                'total_unpaid_holiday_days', 'total_absent_days', 'total_nis_days', 'total_days_in_month'):
                        val = self._to_num(attendance.get(key, 0))
                        sheet.write(row, col, val, border)
                        totals[key] += val
                        col += 1

                salary_summary = location_data.get('salary_summary', {})
                for rule in rules:
                    rule_code = rule.get('code', '')
                    amount = salary_summary.get(rule_code, 0)
                    if isinstance(amount, str):
                        amount = float(amount.replace(',', ''))
                    salary_totals[rule_code] += amount
                    sheet.write(row, col, amount, border)
                    col += 1
                row += 1

            # Totals row
            col = 0
            sheet.write(row, col, 'Total', total_format)
            col += 1
            sheet.write(row, col, totals['employee_count'], total_format)
            col += 1
            if not is_festival_bonus:
                for key in ('total_present_days', 'total_weekend_days', 'total_paid_holiday_days',
                            'total_unpaid_holiday_days', 'total_absent_days', 'total_nis_days', 'total_days_in_month'):
                    sheet.write(row, col, totals[key], total_format)
                    col += 1
            for rule in rules:
                sheet.write(row, col, salary_totals.get(rule.get('code', ''), 0), total_format)
                col += 1

        # Auto-adjust column widths
        sheet.set_column(0, 0, 20)
        sheet.set_column(1, 1, 15)
        if not is_festival_bonus:
            sheet.set_column(2, 8, 12)
        sheet.set_column(2 if is_festival_bonus else 9, 50, 15)

    def _create_salary_sheet_details_sheet(self, workbook, report_data, header_format, border_bold, border):
        """Create the Salary Sheet Details sheet (or Employee Bonus Details for Festival Bonus)."""
        data = report_data.get('data', {})
        is_festival_bonus = data.get('type') == '1'
        sheet_name = 'Employee Bonus Details' if is_festival_bonus else 'Salary Sheet Details'
        sheet = workbook.add_worksheet(sheet_name)
        row = 0

        bold = workbook.add_format({'bold': True, 'align': 'center'})
        dept_header_format = workbook.add_format({'bold': True, 'border': 1, 'align': 'left', 'bg_color': '#D3D3D3'})
        section_format = workbook.add_format({'bold': True, 'align': 'center', 'bg_color': '#E6E6E6'})
        dept_total_format = workbook.add_format({'bold': True, 'border': 1, 'align': 'center'})
        grand_total_header_format = workbook.add_format({'bold': True, 'border': 1, 'align': 'center', 'bg_color': '#B0B0B0'})
        grand_total_format = workbook.add_format({'bold': True, 'border': 1, 'align': 'center'})

        docs = report_data.get('docs', [])
        rules = report_data.get('rules', [])

        grand_attendance_totals = {
            'work100_days': 0,
            'weekend100_days': 0,
            'leave100_days': 0,
            'leave90_days': 0,
            'abs100_days': 0,
            'nis100_days': 0,
            'days_in_month': 0
        }
        grand_salary_totals = {}
        if is_festival_bonus:
            grand_salary_totals['gross'] = 0
        for rule in rules:
            grand_salary_totals[rule.get('code', '')] = 0
        grand_employee_count = 0

        if docs:
            # Section headers: Employee Details; Attendance only when not Festival Bonus; Salary Details
            emp_details_cols = 7  # 0-7
            if is_festival_bonus:
                sheet.merge_range(row, 0, row, emp_details_cols, 'Employee Details', section_format)
                salary_start_col = 8
            else:
                sheet.merge_range(row, 0, row, emp_details_cols, 'Employee Details', section_format)
                sheet.merge_range(row, 8, row, 14, 'Attendance Details', section_format)
                salary_start_col = 15
            # Salary Details: Gross + Bonus % + rules (festival), or rules only (regular); Signature is last column
            if is_festival_bonus:
                salary_end_col = salary_start_col + (2 + len(rules)) - 1  # Gross, Bonus %, rules
            else:
                salary_end_col = salary_start_col + len(rules) - 1  # rules only
            sheet.merge_range(row, salary_start_col, row, salary_end_col, 'Salary Details', section_format)
            row += 1

            headers = ['SN', 'ID', 'Employee', 'D.O.J', 'Department', 'Bank Account', 'Work Location', 'Designation']
            if not is_festival_bonus:
                headers.extend(['P. Day', 'W. & P.Hol.', 'P. Leave', 'U. Leave', 'ABS', 'NIS', 'Days in Month'])
            if is_festival_bonus:
                headers.extend(['Gross', 'Bonus %'])
            for rule in rules:
                headers.append(rule.get('name', rule.get('code', '')))
            headers.append('Signature')

            for col, header in enumerate(headers):
                sheet.write(row, col, header, header_format)
            row += 1

            for dept_data in docs:
                dept_name = dept_data.get('name', '')
                payslips = dept_data.get('val', [])

                if payslips:
                    sheet.merge_range(row, 0, row, len(headers) - 1, dept_name, dept_header_format)
                    row += 1

                    dept_attendance_totals = {
                        'work100_days': 0,
                        'weekend100_days': 0,
                        'leave100_days': 0,
                        'leave90_days': 0,
                        'abs100_days': 0,
                        'nis100_days': 0,
                        'days_in_month': 0
                    }
                    dept_salary_totals = {}
                    if is_festival_bonus:
                        dept_salary_totals['gross'] = 0
                    for rule in rules:
                        dept_salary_totals[rule.get('code', '')] = 0

                    for payslip in payslips:
                        col = 0
                        sheet.write(row, col, payslip.get('sn', ''), border); col += 1
                        sheet.write(row, col, payslip.get('identification_id', ''), border); col += 1
                        sheet.write(row, col, payslip.get('emp_name', ''), border); col += 1
                        sheet.write(row, col, payslip.get('initial_employment_date', ''), border); col += 1
                        sheet.write(row, col, payslip.get('department_id', ''), border); col += 1
                        sheet.write(row, col, payslip.get('s_bank_account_no', ''), border); col += 1
                        sheet.write(row, col, payslip.get('work_location_id', ''), border); col += 1
                        sheet.write(row, col, payslip.get('designation', ''), border); col += 1

                        if not is_festival_bonus:
                            for key in ('work100_days', 'weekend100_days', 'leave100_days', 'leave90_days', 'abs100_days', 'nis100_days', 'days_in_month'):
                                val = self._to_num(payslip.get(key, 0))
                                sheet.write(row, col, val, border)
                                dept_attendance_totals[key] += val
                                col += 1

                        if is_festival_bonus:
                            gross = payslip.get('gross', 0) or 0
                            if isinstance(gross, str):
                                try:
                                    gross = float(gross.replace(',', ''))
                                except (ValueError, TypeError):
                                    gross = 0
                            sheet.write(row, col, payslip.get('gross', ''), border); col += 1
                            dept_salary_totals['gross'] += gross
                            sheet.write(row, col, payslip.get('bonus_pct', ''), border); col += 1

                        for rule in rules:
                            rule_code = rule.get('code', '')
                            amount = payslip.get(rule_code, 0)
                            if isinstance(amount, str):
                                try:
                                    amount = float(amount.replace(',', ''))
                                except (ValueError, TypeError):
                                    amount = 0
                            sheet.write(row, col, amount, border)
                            dept_salary_totals[rule_code] += amount
                            col += 1
                        sheet.write(row, col, '', border)
                        row += 1

                    grand_employee_count += len(payslips)
                    if not is_festival_bonus:
                        for k in grand_attendance_totals:
                            grand_attendance_totals[k] += dept_attendance_totals[k]
                    if is_festival_bonus:
                        grand_salary_totals['gross'] += dept_salary_totals.get('gross', 0)
                    for rule in rules:
                        grand_salary_totals[rule.get('code', '')] += dept_salary_totals.get(rule.get('code', ''), 0)

                    # Department totals row
                    col = 0
                    for i in range(8):
                        sheet.write(row, col, '', dept_total_format)
                        col += 1
                    if not is_festival_bonus:
                        for key in ('work100_days', 'weekend100_days', 'leave100_days', 'leave90_days', 'abs100_days', 'nis100_days', 'days_in_month'):
                            sheet.write(row, col, dept_attendance_totals[key], dept_total_format)
                            col += 1
                    if is_festival_bonus:
                        sheet.write(row, col, dept_salary_totals.get('gross', 0), dept_total_format); col += 1
                        sheet.write(row, col, '-', dept_total_format); col += 1
                    for rule in rules:
                        sheet.write(row, col, dept_salary_totals.get(rule.get('code', ''), 0), dept_total_format)
                        col += 1
                    sheet.write(row, 0, 'Total', dept_total_format)
                    row += 2

        row += 1
        sheet.merge_range(row, 0, row, len(headers) - 1, 'GRAND TOTAL', grand_total_header_format)
        row += 1

        col = 0
        sheet.write(row, col, 'Total Employees', header_format)
        for i in range(1, 8):
            sheet.write(row, col + i, '', header_format)
        col = 8
        if not is_festival_bonus:
            for h in ['P. Day', 'W. & P.Hol.', 'P. Leave', 'U. Leave', 'ABS', 'NIS', 'Days in Month']:
                sheet.write(row, col, h, header_format)
                col += 1
        if is_festival_bonus:
            sheet.write(row, col, 'Gross', header_format); col += 1
            sheet.write(row, col, 'Bonus %', header_format); col += 1
        for rule in rules:
            sheet.write(row, col, rule.get('name', rule.get('code', '')), header_format)
            col += 1
        row += 1

        col = 0
        sheet.write(row, col, grand_employee_count, grand_total_format)
        for i in range(1, 8):
            sheet.write(row, col + i, '', grand_total_format)
        col = 8
        if not is_festival_bonus:
            for key in ('work100_days', 'weekend100_days', 'leave100_days', 'leave90_days', 'abs100_days', 'nis100_days', 'days_in_month'):
                sheet.write(row, col, grand_attendance_totals[key], grand_total_format)
                col += 1
        if is_festival_bonus:
            sheet.write(row, col, grand_salary_totals.get('gross', 0), grand_total_format); col += 1
            sheet.write(row, col, '-', grand_total_format); col += 1
        for rule in rules:
            sheet.write(row, col, grand_salary_totals.get(rule.get('code', ''), 0), grand_total_format)
            col += 1

        # Column widths
        sheet.set_column(0, 0, 6)
        sheet.set_column(1, 1, 12)
        sheet.set_column(2, 2, 25)
        sheet.set_column(3, 3, 12)
        sheet.set_column(4, 4, 20)
        sheet.set_column(5, 5, 20)
        sheet.set_column(6, 6, 20)
        sheet.set_column(7, 7, 20)
        if not is_festival_bonus:
            sheet.set_column(8, 14, 12)
            salary_start = 15
        else:
            sheet.set_column(8, 8, 15)
            sheet.set_column(9, 9, 12)
            salary_start = 10
        sheet.set_column(salary_start, 50, 15)
        sheet.set_column(51, 51, 20)