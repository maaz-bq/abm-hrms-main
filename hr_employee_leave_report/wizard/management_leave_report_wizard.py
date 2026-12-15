from odoo import models, fields
from odoo.exceptions import UserError

import io
import base64
import xlsxwriter

from collections import OrderedDict
from datetime import datetime

class ManagementLeaveReportWizard(models.TransientModel):
    _name = 'management.leave.report.wizard'
    _description = 'Management Leave Report Wizard'

    leave_year_id = fields.Many2one('date.range', string='Leave Year')

    def action_print_xlsx(self):
        leave_obj = self.env['hr.leave']
        domain = [('state', '=', 'validate'), ('leave_year_id', '=', self.leave_year_id.id)]

        # Grouping the results
        result = leave_obj.read_group(
            domain=domain,
            fields=['employee_id', 'holiday_status_id', 'number_of_days'],
            groupby=['employee_id', 'holiday_status_id'],
            lazy=False
        )

        # Enriching and structuring the data
        leave_records = {}
        for record in result:
            employee_id = record['employee_id'][0] if record.get('employee_id') else False
            employee = self.env['hr.employee'].browse(employee_id) if employee_id else None
            department = employee.department_id if employee and employee.department_id else None
            leave_type = self.env['hr.leave.type'].browse(record['holiday_status_id'][0]) if record.get('holiday_status_id') else None

            if employee_id not in leave_records:
                leave_records[employee_id] = {
                    'employee_name': employee.name if employee else '',
                    'job_title': employee.job_title if employee else '',
                    'department_name': department.display_name if department else '',
                    'department_id': department.id if department else 0,
                    'identification_number': employee.identification_id if employee else '',
                    'leaves': {}
                }

            # Add or update the number of days for the leave type
            leave_records[employee_id]['leaves'][leave_type.id if leave_type else False] = record['number_of_days']

        if not leave_records:
            raise UserError("No leave records found for the selected year!")

        # Sorting by department_id and then by employee_name
        sorted_leave_records = OrderedDict(
            sorted(
                leave_records.items(),
                key=lambda item: (item[1]['department_name'], item[1]['employee_name'])
            )
        )

        leave_types = self.env['hr.leave.type'].search([])

        return self._generate_xlsx_report(sorted_leave_records, leave_types)


    def _generate_xlsx_report(self, leave_data, leave_types):
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output)
        ws = workbook.add_worksheet("Employee Leave Report")

        bold = workbook.add_format({'bold': True, 'border': 1})
        department_row_format = workbook.add_format({'bold': True, 'bg_color': '#D9E1F2', 'border': 1})

        # Base row formats
        even_row_format = workbook.add_format({'bg_color': '#F2F2F2'})
        odd_row_format = workbook.add_format({'bg_color': '#FFFFFF'})

        # Special formats with left/right borders
        even_row_left = workbook.add_format({'bg_color': '#F2F2F2', 'left': 1})
        odd_row_left = workbook.add_format({'bg_color': '#FFFFFF', 'left': 1})
        even_row_right = workbook.add_format({'bg_color': '#F2F2F2', 'right': 1})
        odd_row_right = workbook.add_format({'bg_color': '#FFFFFF', 'right': 1})

        ws.freeze_panes(2, 3)

        # Header Setup (without the Department column)
        ws.merge_range('A1:A2', 'Employee', bold)
        ws.merge_range('B1:B2', 'Designation', bold)
        ws.merge_range('C1:C2', 'Employee ID', bold)

        start_col = 3
        leave_type_col_map = {}

        # Leave Types Header
        for i, leave_type in enumerate(leave_types):
            col = start_col + i * 3
            leave_type_col_map[leave_type.id] = col
            ws.merge_range(0, col, 0, col + 2, leave_type.name, bold)
            ws.write(1, col, 'Allocated Days', bold)
            ws.write(1, col + 1, 'Leaves Taken', bold)
            ws.write(1, col + 2, 'Remaining Days', bold)

        row = 2
        last_department_id = None

        for data in leave_data.values():
            current_department_id = data['department_id']
            department_name = data['department_name']

            # Insert Department Row if Department Changes
            if current_department_id != last_department_id:
                ws.merge_range(row, 0, row, len(leave_types) * 3 + 2, department_name, department_row_format)
                row += 1
                last_department_id = current_department_id

            # Pick alternating row style
            row_format = even_row_format if row % 2 == 0 else odd_row_format
            row_format_left = even_row_left if row % 2 == 0 else odd_row_left
            row_format_right = even_row_right if row % 2 == 0 else odd_row_right

            ws.write(row, 0, data['employee_name'], row_format)
            ws.write(row, 1, data['job_title'], row_format)
            ws.write(row, 2, data['identification_number'], row_format)

            for leave_type in leave_types:
                col = leave_type_col_map[leave_type.id]

                taken = data['leaves'].get(leave_type.id, 0)
                allocated = 0
                remaining = 0

                allocation = self.env['hr.leave.allocation'].search([
                    ('holiday_status_id', '=', leave_type.id),
                    ('employee_id', '=', data['employee_name']),
                    ('leave_year_id', '=', self.leave_year_id.id),
                    ('state', '=', 'validate')
                ])

                if allocation:
                    allocated = sum(allocation.mapped('number_of_days'))
                    remaining = allocated - taken

                # Left border on first column of leave type
                ws.write(row, col, allocated, row_format_left)
                ws.write(row, col + 1, taken, row_format)
                # Right border on last column of leave type
                ws.write(row, col + 2, remaining, row_format_right)

            row += 1

        workbook.close()

        leave_year_name = self.leave_year_id.name
        download_date = datetime.today().strftime('%Y-%m-%d')

        attachment = self.env['ir.attachment'].create({
            'name': f'Leave Report - {leave_year_name} - {download_date}.xlsx',
            'type': 'binary',
            'datas': base64.b64encode(output.getvalue()),
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            'store_fname': f'Leave Report - {leave_year_name} - {download_date}.xlsx',
            'res_model': 'leave.report.wizard',
            'res_id': self.id,
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{attachment.id}?download=true',
            'target': 'new',
        }
