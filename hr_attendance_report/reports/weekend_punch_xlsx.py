from odoo import models


class WeekendPunchXlsx(models.AbstractModel):
    _name = 'report.hr_attendance_report.weekend_punch_xlsx'
    _inherit = 'report.report_xlsx.abstract'
    _description = 'Weekend Punch XLSX Report'

    def generate_xlsx_report(self, workbook, data, objs):
        def _xlsx_text(value):
            if isinstance(value, dict):
                return (
                    value.get('en_US')
                    or value.get('en_GB')
                    or next((v for v in value.values() if v), '')
                )
            return '' if value is None else str(value)

        subtitle_format = workbook.add_format({'bold': True, 'font_size': 14, 'align': 'center'})
        bold = workbook.add_format({'bold': True})
        header_format = workbook.add_format({
            'border': 1, 'bold': True, 'align': 'center', 'bg_color': '#D9E1F2', 'valign': 'vcenter'
        })
        cell_format = workbook.add_format({'border': 1, 'valign': 'vcenter'})
        center_cell_format = workbook.add_format({'border': 1, 'align': 'center', 'valign': 'vcenter'})

        last_col = 14
        sheet = workbook.add_worksheet('Weekend Punch Report')
        sheet.freeze_panes(5, 0)
        row = 0

        sheet.merge_range(row, 0, row, last_col, 'Weekend Punch Report', subtitle_format)
        row += 1
        sheet.write(row, 0, 'Date Download:', bold)
        sheet.write(row, 1, _xlsx_text(data.get('date_download')))
        sheet.write(row, 3, 'Start Date:', bold)
        sheet.write(row, 4, _xlsx_text(data.get('start_date')))
        row += 1
        sheet.write(row, 0, 'End Date:', bold)
        sheet.write(row, 1, _xlsx_text(data.get('end_date')))
        sheet.write(row, 3, 'Type:', bold)
        sheet.write(row, 4, _xlsx_text(data.get('report_type')))
        row += 2

        headers = [
            'SL', 'Date', 'Day', 'ID', 'Name', 'Department', 'Designation', 'Work Location',
            'W/PH In Time', 'W/PH Out Time', 'Schedule Start', 'Schedule End',
            'Status', 'Note', 'Company',
        ]
        for col, header in enumerate(headers):
            sheet.write(row, col, header, header_format)
        row += 1

        for serial, item in enumerate(data.get('result', []) or [], start=1):
            sheet.write(row, 0, serial, center_cell_format)
            sheet.write(row, 1, _xlsx_text(item.get('date', '')), cell_format)
            sheet.write(row, 2, _xlsx_text(item.get('day_of_week', '')), center_cell_format)
            sheet.write(row, 3, _xlsx_text(item.get('id', '')), cell_format)
            sheet.write(row, 4, _xlsx_text(item.get('name', '')), cell_format)
            sheet.write(row, 5, _xlsx_text(item.get('department', '')), cell_format)
            sheet.write(row, 6, _xlsx_text(item.get('designation', '')), cell_format)
            sheet.write(row, 7, _xlsx_text(item.get('work_location', '')), cell_format)
            sheet.write(row, 8, _xlsx_text(item.get('in_time', '')), center_cell_format)
            sheet.write(row, 9, _xlsx_text(item.get('out_time', '')), center_cell_format)
            sheet.write(row, 10, _xlsx_text(item.get('schedule_start', '')), center_cell_format)
            sheet.write(row, 11, _xlsx_text(item.get('schedule_end', '')), center_cell_format)
            sheet.write(row, 12, _xlsx_text(item.get('status', '')), cell_format)
            sheet.write(row, 13, _xlsx_text(item.get('note', '')), center_cell_format)
            sheet.write(row, 14, _xlsx_text(item.get('company', '')), cell_format)
            row += 1

        widths = [6, 12, 12, 10, 22, 18, 18, 16, 14, 14, 14, 14, 20, 8, 12]
        for col, width in enumerate(widths):
            sheet.set_column(col, col, width)
