from odoo import models


class JobCardXlsx(models.AbstractModel):
    _name = 'report.hr_attendance_report.job_card_xlsx'
    _inherit = 'report.report_xlsx.abstract'

    _description = 'Employee Job Card XLSX Report'

    def generate_xlsx_report(self, workbook, data, objs):
        # Styles
        title_format = workbook.add_format({'bold': True, 'font_size': 14})
        bold = workbook.add_format({'bold': True})
        border = workbook.add_format({'border': 1})
        border_bold = workbook.add_format({'border': 1, 'bold': True, 'align': 'center'})
        center = workbook.add_format({'align': 'center'})
        employee_header_format = workbook.add_format({'bold': True, 'bg_color': '#D3D3D3', 'font_size': 12})

        start_date = data.get('start_date') or ''
        end_date = data.get('end_date') or ''
        employee_data = data.get('result', []) or []

        # Create a single worksheet for all employees
        sheet = workbook.add_worksheet('Job Card Report')
        row = 0

        # Header: Date range at the top
        sheet.merge_range(row, 0, row, 3, 'Employee Job Card Report', title_format)
        sheet.write(row, 5, 'Date :', bold)
        sheet.write(row, 6, start_date)
        sheet.write(row, 7, 'To', bold)
        sheet.write(row, 8, end_date)
        row += 2

        # Process each employee in the same sheet
        for emp_index, employee in enumerate(employee_data):
            personal_info = employee.get('personal_info', {})
            
            # Employee separator header
            employee_header_text = f"{personal_info.get('name', 'N/A')}"
            sheet.merge_range(row, 0, row, 8, employee_header_text, employee_header_format)
            row += 1

            # Employee personal info block similar to PDF layout
            sheet.write(row, 0, 'Employee ID')
            sheet.write(row, 2, f": {personal_info.get('employee_identification', '')}")

            sheet.write(row, 5, 'Date of Joining')
            sheet.write(row, 7, f": {personal_info.get('joining_date', '')}")

            row += 1

            sheet.write(row, 0, 'Name')
            sheet.write(row, 2, f": {personal_info.get('name', '')}")

            sheet.write(row, 5, 'Department')
            sheet.write(row, 7, f": {personal_info.get('department', '')}")

            row += 1

            sheet.write(row, 0, 'Job Position')
            sheet.write(row, 2, f": {personal_info.get('job_position', '')}")

            sheet.write(row, 5, 'Work Location')
            sheet.write(row, 7, f": {personal_info.get('work_location', '')}")

            row += 2

            # Attendance Summary
            sheet.write(row, 0, 'Attendance Summary', bold)
            row += 1

            summary = employee.get('attendance_summary', {})
            # Present / Holiday / Early In
            sheet.write(row, 0, 'Present')
            sheet.write(row, 1, f": {summary.get('present', 0)} Days")
            sheet.write(row, 2, 'Total Holiday')
            sheet.write(row, 3, f": {summary.get('holiday', 0)} Days")
            sheet.write(row, 4, 'Total Early In')
            sheet.write(row, 5, f": {summary.get('total_early_in', 0)} Mins")
            row += 1

            # Absent / Day Off / Late In
            sheet.write(row, 0, 'Absent')
            sheet.write(row, 1, f": {summary.get('absent', 0)} Days")
            sheet.write(row, 2, 'Total Day Off')
            sheet.write(row, 3, f": {summary.get('day_off', 0)} Days")
            sheet.write(row, 4, 'Total In Late')
            sheet.write(row, 5, f": {summary.get('total_late_in', 0)} Mins")
            row += 1

            # Leave / Payable Day / Early Out
            sheet.write(row, 0, 'Leave')
            sheet.write(row, 1, f": {summary.get('leave', 0)} Days")
            sheet.write(row, 2, 'Total Payable Day')
            sheet.write(row, 3, f": {summary.get('payable_day', 0)} Days")
            sheet.write(row, 4, 'Total Early Out')
            sheet.write(row, 5, f": {summary.get('total_early_out', 0)} Mins")
            row += 1

            # Late Attend / Present % / Over Time
            sheet.write(row, 0, 'Late Attend')
            sheet.write(row, 1, f": {summary.get('late', 0)} Days")
            sheet.write(row, 2, 'Present Percentage')
            sheet.write(row, 3, f": {summary.get('present_percentage', 0)} %")
            sheet.write(row, 4, 'Total Over Time')
            sheet.write(row, 5, f": {summary.get('total_overtime', 0)} Mins")
            row += 2

            # Attendance Details table
            sheet.write(row, 0, 'Attendance Details', bold)
            row += 1

            headers = ['Date', 'ID', 'In Time', 'Out Time', 'Late-In', 'Early-Out', 'Status', 'Note']
            for col, header in enumerate(headers):
                sheet.write(row, col, header, border_bold)
            row += 1

            details = employee.get('attendance_details', [])
            for detail in details:
                late_in = detail.get('late_in', 0)
                early_out = detail.get('early_out', 0)

                sheet.write(row, 0, detail.get('date', ''), border)
                sheet.write(row, 1, personal_info.get('employee_identification', ''), border)
                sheet.write(row, 2, detail.get('in_time', ''), border)
                sheet.write(row, 3, detail.get('out_time', ''), border)
                sheet.write(row, 4, f"{late_in}M" if late_in > 0 else '-', border)
                sheet.write(row, 5, f"{early_out}M" if early_out > 0 else '-', border)
                sheet.write(row, 6, detail.get('state', ''), border)
                sheet.write(row, 7, detail.get('note', ''), border)

                row += 1

            # Add spacing between employees (2 blank rows)
            row += 2

        # Adjust column widths for the entire sheet
        sheet.set_column(0, 0, 15)  # Date
        sheet.set_column(1, 2, 20)  # In/Out Time
        sheet.set_column(3, 4, 15)  # Late-In/Early-Out
        sheet.set_column(5, 5, 12)  # Status
        sheet.set_column(6, 6, 20)  # Note

