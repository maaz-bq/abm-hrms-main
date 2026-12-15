from odoo import models


class DailyAbsentXlsx(models.AbstractModel):
    _name = 'report.hr_attendance_report.daily_absent_xlsx'
    _inherit = 'report.report_xlsx.abstract'
    _description = 'Daily Absent XLSX Report'

    def generate_xlsx_report(self, workbook, data, objs):
        title_format = workbook.add_format({'bold': True, 'font_size': 14})
        bold = workbook.add_format({'bold': True})
        header_format = workbook.add_format({'border': 1, 'bold': True, 'align': 'center', 'bg_color': '#D9E1F2'})
        cell_format = workbook.add_format({'border': 1})
        center_cell_format = workbook.add_format({'border': 1, 'align': 'center'})

        start_date = data.get('start_date') or ''
        end_date = data.get('end_date') or ''
        sections = data.get('result', []) or []

        # Flatten all date sections into one list (single sheet as requested).
        rows = []
        for section in sections:
            duty_date = section.get('date', '')
            for item in section.get('absent_rows', []):
                rows.append({
                    'date': duty_date,
                    'id': item.get('id', ''),
                    'name': item.get('name', ''),
                    'designation': item.get('designation', ''),
                    'department': item.get('department', ''),
                    'date_of_joining': item.get('date_of_joining', ''),
                    'work_location': item.get('work_location', ''),
                    'company_name': item.get('company_name', ''),
                    'status': item.get('status', ''),
                    'remarks': item.get('remarks', ''),
                })

        sheet = workbook.add_worksheet('Daily Absent')
        row = 0

        sheet.merge_range(row, 0, row, 9, 'Daily Absent Report', title_format)
        row += 1
        sheet.write(row, 0, 'Date Range:', bold)
        sheet.write(row, 1, f'{start_date} to {end_date}')
        sheet.write(row, 4, 'Total Absent Employees:', bold)
        sheet.write(row, 6, len(rows), bold)
        row += 2

        headers = [
            'SL', 'ID', 'Name', 'Designation', 'Department',
            'Date of Joining', 'Work Location', 'Company Name', 'Status', 'Remarks'
        ]
        for col, header in enumerate(headers):
            sheet.write(row, col, header, header_format)
        row += 1

        serial = 1
        for item in rows:
            sheet.write(row, 0, serial, center_cell_format)
            sheet.write(row, 1, item.get('id', ''), cell_format)
            sheet.write(row, 2, item.get('name', ''), cell_format)
            sheet.write(row, 3, item.get('designation', ''), cell_format)
            sheet.write(row, 4, item.get('department', ''), cell_format)
            sheet.write(row, 5, item.get('date_of_joining', ''), cell_format)
            sheet.write(row, 6, item.get('work_location', ''), cell_format)
            sheet.write(row, 7, item.get('company_name', ''), cell_format)
            sheet.write(row, 8, item.get('status', ''), center_cell_format)
            sheet.write(row, 9, item.get('remarks', ''), center_cell_format)
            row += 1
            serial += 1

        sheet.set_column(0, 0, 8)
        sheet.set_column(1, 9, 22)
