from odoo import models, api
from odoo.exceptions import ValidationError

class HrAttendanceXlsxReport(models.AbstractModel):
    _name = 'report.hr_attendance_and_ot_summary_reports.attendance_xlsx'
    _inherit = 'report.report_xlsx.abstract'
    _description = 'Attendance Details XLSX Report'

    def generate_xlsx_report(self, workbook, data, objs):
        """Generate Excel report for Attendance Details Report"""
        # Get the attendance summary record
        attendance_summary = objs[0] if objs else None
        if not attendance_summary:
            raise ValidationError("No attendance summary record found.")
            
        # Get report values from the main report
        main_report = self.env['report.hr_attendance_and_ot_summary_reports.hr_attendance_daily']
        report_values = main_report._get_report_values([attendance_summary.id], data)
        
        # Create worksheet
        worksheet = workbook.add_worksheet('Attendance Details Report')
        
        # Define formats
        title_format = workbook.add_format({
            'bold': True, 
            'font_size': 14, 
            'align': 'center',
            'valign': 'vcenter'
        })
        
        header_format = workbook.add_format({
            'bold': True, 
            'font_size': 12, 
            'align': 'center',
            'valign': 'vcenter',
            'bg_color': '#CCCCCC',
            'border': 1
        })
        
        dept_header_format = workbook.add_format({
            'bold': True, 
            'font_size': 11, 
            'align': 'left',
            'valign': 'vcenter',
            'bg_color': '#E6E6E6',
            'border': 1
        })
        
        cell_format = workbook.add_format({
            'font_size': 10,
            'align': 'center',
            'valign': 'vcenter',
            'border': 1
        })
        
        left_cell_format = workbook.add_format({
            'font_size': 10,
            'align': 'left',
            'valign': 'vcenter',
            'border': 1
        })
        
        legend_format = workbook.add_format({
            'bold': True, 
            'font_size': 10, 
            'align': 'center',
            'valign': 'vcenter'
        })
        
        info_format = workbook.add_format({
            'font_size': 10,
            'align': 'left',
            'valign': 'vcenter'
        })
        
        # Set column widths using column indices (0-based)
        worksheet.set_column(0, 0, 8)   # Sl. No.
        worksheet.set_column(1, 1, 15)  # Employee ID
        worksheet.set_column(2, 2, 25)  # Employee Name
        worksheet.set_column(3, 3, 20)  # Work Location
        worksheet.set_column(4, 4, 20)  # Designation
        
        # Set date column widths
        date_cols_count = len(report_values['day_list'])
        if date_cols_count > 0:
            worksheet.set_column(5, 5 + date_cols_count - 1, 6)
        
        # Set summary column widths
        summary_start_col = 5 + date_cols_count
        summary_cols_count = 6  # Working Days, Present Days, Paid Leave, Unpaid Leave, Absent Days, Late Days
        if summary_cols_count > 0:
            worksheet.set_column(summary_start_col, summary_start_col + summary_cols_count - 1, 12)
        
        current_row = 0
        
        # Title
        worksheet.merge_range(current_row, 0, current_row, summary_start_col + summary_cols_count - 1, 
                            "Attendance Details Report", title_format)
        current_row += 1
        
        # Legend
        worksheet.merge_range(current_row, 0, current_row, summary_start_col + summary_cols_count - 1, 
                            "Present='P', Absent='A', Overtime='OT', Weekend='W', Long Tour='LT', Late='L'", 
                            legend_format)
        current_row += 1
        
        # Report Info
        worksheet.merge_range(current_row, 0, current_row, 2, 
                            f"Title: {report_values['doc_name']}", info_format)
        worksheet.merge_range(current_row, 3, current_row, 5, 
                            f"State: {report_values['state'].title()}", info_format)
        worksheet.merge_range(current_row, 6, current_row, 8, 
                            f"Period From: {report_values['period_from'].strftime('%Y-%m-%d')}", info_format)
        worksheet.merge_range(current_row, 9, current_row, 11, 
                            f"Period To: {report_values['period_to'].strftime('%Y-%m-%d')}", info_format)
        current_row += 1
        
        # Table Headers
        # First header row - merge main columns to span 2 rows
        main_headers = ['Sl. No.', 'Employee ID', 'Employee Name', 'Work Location', 'Designation']
        for col, header in enumerate(main_headers):
            worksheet.merge_range(current_row, col, current_row + 1, col, header, header_format)
        
        # Date columns - dates on row 1, weekdays on row 2 (no merging)
        for col, day in enumerate(report_values['day_list'], 5):
            worksheet.write(current_row, col, str(day), header_format)
        
        # Summary columns - each spans 2 rows
        summary_headers = ['Working Days', 'Present Days', 'Paid Leave', 'Unpaid Leave', 'Absent Days', 'Late Days']
        for col, header in enumerate(summary_headers, summary_start_col):
            worksheet.merge_range(current_row, col, current_row + 1, col, header, header_format)
        
        # Second header row - weekdays for date columns only
        current_row += 1
        weekday_headers = ['', '', '', '', '']  # Empty cells for first 5 columns (already merged above)
        weekday_headers.extend(report_values['week_days'])
        weekday_headers.extend(['', '', '', '', '', ''])  # Empty cells for summary columns (already merged above)
        
        # Write weekdays in the date columns
        for col, header in enumerate(weekday_headers):
            if 5 <= col < 5 + date_cols_count:  # Only write weekdays in date columns
                worksheet.write(current_row, col, header, header_format)
        
        current_row += 1
        
        # Data rows
        for dept in report_values['docs']:
            if dept['val']:
                # Department header row
                worksheet.merge_range(current_row, 0, current_row, summary_start_col + summary_cols_count - 1, 
                                    dept['name'], dept_header_format)
                current_row += 1
                
                # Employee rows
                for emp in dept['val']:
                    # Employee data
                    worksheet.write(current_row, 0, emp['sn'], cell_format)
                    worksheet.write(current_row, 1, emp['emp_identification_id'], cell_format)
                    worksheet.write(current_row, 2, emp['emp_name'], left_cell_format)
                    worksheet.write(current_row, 3, emp['work_location'], cell_format)
                    worksheet.write(current_row, 4, emp['designation'], cell_format)
                    
                    # Date status columns
                    for col, date_key in enumerate(emp['full_date_keys'], 5):
                        worksheet.write(current_row, col, emp['day_status_map_full'].get(date_key, '-'), cell_format)
                    
                    # Summary columns
                    summary_col = 5 + len(emp['full_date_keys'])
                    worksheet.write(current_row, summary_col, emp['working_days'], cell_format)
                    worksheet.write(current_row, summary_col + 1, emp['present_days'], cell_format)
                    worksheet.write(current_row, summary_col + 2, emp['leave_days'], cell_format)
                    worksheet.write(current_row, summary_col + 3, emp['unpaid_holidays'], cell_format)
                    worksheet.write(current_row, summary_col + 4, emp['absent_days_count'], cell_format)
                    worksheet.write(current_row, summary_col + 5, emp['late_days_count'], cell_format)
                    
                    current_row += 1
                    