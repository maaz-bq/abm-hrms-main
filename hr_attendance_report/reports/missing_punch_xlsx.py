from odoo import models


class MissingPunchXlsx(models.AbstractModel):
    _name = 'report.hr_attendance_report.missing_punch_xlsx'
    _inherit = 'report.report_xlsx.abstract'
    _description = 'Missing Check In/Out XLSX Report'

    def generate_xlsx_report(self, workbook, data, objs):
        def _xlsx_text(value):
            if isinstance(value, dict):
                return (
                    value.get('en_US')
                    or value.get('en_GB')
                    or next((v for v in value.values() if v), '')
                )
            return '' if value is None else str(value)

        title_format = workbook.add_format({'bold': True, 'font_size': 14})
        bold = workbook.add_format({'bold': True})
        header_format = workbook.add_format({'border': 1, 'bold': True, 'align': 'center', 'bg_color': '#D9E1F2'})
        cell_format = workbook.add_format({'border': 1})
        center_cell_format = workbook.add_format({'border': 1, 'align': 'center'})

        start_date = data.get('start_date') or ''
        end_date = data.get('end_date') or ''
        rows = data.get('result', []) or []

        sheet = workbook.add_worksheet('Missing Punch')
        row = 0

        sheet.merge_range(row, 0, row, 11, 'Missing Check In/Out Report', title_format)
        row += 1
        sheet.write(row, 0, 'Date Range:', bold)
        sheet.write(row, 1, f'{start_date} to {end_date}')
        sheet.write(row, 5, 'Total Records:', bold)
        sheet.write(row, 7, len(rows), bold)
        row += 2

        headers = [
            'SL No.', 'Date', 'ID', 'Name', 'Designation', 'Department',
            'Date of Joining', 'Work Location', 'Company Name', 'Check In', 'Check Out', 'Remarks'
        ]
        for col, header in enumerate(headers):
            sheet.write(row, col, header, header_format)
        row += 1

        serial = 1
        for item in rows:
            sheet.write(row, 0, serial, center_cell_format)
            sheet.write(row, 1, _xlsx_text(item.get('date', '')), cell_format)
            sheet.write(row, 2, _xlsx_text(item.get('id', '')), cell_format)
            sheet.write(row, 3, _xlsx_text(item.get('name', '')), cell_format)
            sheet.write(row, 4, _xlsx_text(item.get('designation', '')), cell_format)
            sheet.write(row, 5, _xlsx_text(item.get('department', '')), cell_format)
            sheet.write(row, 6, _xlsx_text(item.get('date_of_joining', '')), cell_format)
            sheet.write(row, 7, _xlsx_text(item.get('work_location', '')), cell_format)
            sheet.write(row, 8, _xlsx_text(item.get('company_name', '')), cell_format)
            sheet.write(row, 9, _xlsx_text(item.get('check_in', '')), center_cell_format)
            sheet.write(row, 10, _xlsx_text(item.get('check_out', '')), center_cell_format)
            sheet.write(row, 11, _xlsx_text(item.get('remarks', '')), cell_format)
            row += 1
            serial += 1

        sheet.set_column(0, 0, 8)
        sheet.set_column(1, 11, 20)
