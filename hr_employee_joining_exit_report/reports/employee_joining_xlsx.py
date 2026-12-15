# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import models


class EmployeeJoiningXlsx(models.AbstractModel):
    _name = 'report.hr_employee_joining_exit_report.employee_joining_xlsx'
    _inherit = 'report.report_xlsx.abstract'
    _description = 'Employee Joining XLSX Report'

    def generate_xlsx_report(self, workbook, data, objs):
        # Styles
        title_format = workbook.add_format({'bold': True, 'font_size': 16, 'align': 'center'})
        header_format = workbook.add_format({'bold': True, 'font_size': 12, 'align': 'center', 'bg_color': '#D3D3D3', 'border': 1})
        border_format = workbook.add_format({'border': 1})
        center_format = workbook.add_format({'align': 'center', 'border': 1})
        bold_format = workbook.add_format({'bold': True, 'border': 1})
        total_format = workbook.add_format({'bold': True, 'bg_color': '#D3D3D3', 'border': 1, 'align': 'right'})
        total_value_format = workbook.add_format({'bold': True, 'bg_color': '#D3D3D3', 'border': 1, 'num_format': '#,##0.00'})
        
        company_name = data.get('company_name', '')
        report_title = data.get('report_title', 'Employee Joining Report')
        work_locations = data.get('work_locations', '')
        departments = data.get('departments', '')
        employees = data.get('employees', [])
        
        # Create worksheet
        sheet = workbook.add_worksheet('Employee Joining Report')
        row = 0
        
        # Row 1: Company name
        sheet.merge_range(row, 0, row, 10, company_name, title_format)
        row += 1
        
        # Row 2: Report title
        sheet.merge_range(row, 0, row, 10, report_title, title_format)
        row += 1
        
        # Row 3: Work Locations (separate columns for label and value)
        sheet.write(row, 0, 'Work Locations:', bold_format)
        sheet.merge_range(row, 1, row, 10, work_locations, border_format)
        row += 1
        
        # Row 4: Departments (separate columns for label and value)
        sheet.write(row, 0, 'Departments:', bold_format)
        sheet.merge_range(row, 1, row, 10, departments, border_format)
        row += 1
        
        # Calculate totals
        total_employees = len(employees)
        total_gross_salary = sum(emp.get('gross_salary', 0.0) for emp in employees)
        # Count unique companies, work locations, and departments
        unique_companies = len(set(emp.get('company', '') for emp in employees if emp.get('company')))
        unique_work_locations = len(set(emp.get('work_location', '') for emp in employees if emp.get('work_location')))
        unique_departments = len(set(emp.get('department', '') for emp in employees if emp.get('department')))
        
        # Row 5: Totals row
        # Column 1: Total Company label, Column 2: value
        sheet.write(row, 0, 'Total Company', total_format)
        sheet.write(row, 1, unique_companies, total_format)
        # Column 3: Total Work Locations label, Column 4: value
        sheet.write(row, 2, 'Total Work Locations', total_format)
        sheet.write(row, 3, unique_work_locations, total_format)
        # Column 5: Total Department label, Column 6: value
        sheet.write(row, 4, 'Total Department', total_format)
        sheet.write(row, 5, unique_departments, total_format)
        # Column 7: Total Employee label, Column 8: value
        sheet.write(row, 6, 'Total Employee', total_format)
        sheet.write(row, 7, total_employees, total_format)
        # Column 9: Total Gross Salary label, Column 10: value
        sheet.write(row, 8, 'Total Gross Salary', total_format)
        sheet.write(row, 9, total_gross_salary, total_value_format)
        # Column 11: empty
        sheet.write(row, 10, '', total_format)
        row += 1
        
        # Row 6: Header row
        headers = [
            'SL NO',
            'Employee ID',
            'Employee Name',
            'Designation',
            'Department',
            'Join Date',
            'Work Location',
            'Gross Salary',
            'Company',
            'Confirmation Date',
            'Remarks'
        ]
        for col, header in enumerate(headers):
            sheet.write(row, col, header, header_format)
        row += 1
        
        # Data rows
        date_format = workbook.add_format({'num_format': 'yyyy-mm-dd', 'align': 'center', 'border': 1})
        for idx, emp in enumerate(employees, start=1):
            join_date = emp.get('join_date', '')
            if join_date:
                # Format date if it's a date object or string
                if hasattr(join_date, 'strftime'):
                    join_date = join_date.strftime('%Y-%m-%d')
                elif isinstance(join_date, str) and len(join_date) > 10:
                    join_date = join_date[:10]  # Take only date part if datetime string
            
            sheet.write(row, 0, idx, center_format)
            sheet.write(row, 1, emp.get('employee_id', ''), border_format)
            sheet.write(row, 2, emp.get('employee_name', ''), border_format)
            sheet.write(row, 3, emp.get('designation', ''), border_format)
            sheet.write(row, 4, emp.get('department', ''), border_format)
            sheet.write(row, 5, join_date, date_format if join_date else center_format)
            sheet.write(row, 6, emp.get('work_location', ''), border_format)
            sheet.write(row, 7, emp.get('gross_salary', 0.0), border_format)
            sheet.write(row, 8, emp.get('company', ''), border_format)
            sheet.write(row, 9, emp.get('confirmation_date', ''), center_format)
            sheet.write(row, 10, emp.get('remarks', ''), border_format)
            row += 1
        
        # Set column widths
        sheet.set_column(0, 0, 10)  # SL NO
        sheet.set_column(1, 1, 15)  # Employee ID
        sheet.set_column(2, 2, 25)  # Employee Name
        sheet.set_column(3, 3, 20)  # Designation
        sheet.set_column(4, 4, 20)  # Department
        sheet.set_column(5, 5, 12)  # Join Date
        sheet.set_column(6, 6, 20)  # Work Location
        sheet.set_column(7, 7, 15)  # Gross Salary
        sheet.set_column(8, 8, 20)  # Company
        sheet.set_column(9, 9, 18)  # Confirmation Date
        sheet.set_column(10, 10, 20)  # Remarks
