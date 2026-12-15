from odoo import models, fields, api
from ..models.attendance_processor import AttendanceProcessor


class HrAttendanceSummaryWizard(models.TransientModel):
    _name = 'attendance.summary.wizard.a'
    _description = "Hr Attendance Summary Wizard"

    employee_ids = fields.Many2many('hr.employee', 'hr_employee_group_rel_1_a', 'payslip_id', 'employee_id',
                                    'Employees', domain="[('is_monitor_attendance', '=', True)]")
    operating_unit_id = fields.Many2one('operating.unit', string='Operating Unit')

    @api.model
    def default_get(self, fields):
        res = super(HrAttendanceSummaryWizard, self).default_get(fields)
        # Do not rely on hr.attendance.summary.operating_unit_id anymore.
        # Use the current user's default operating unit purely for UI convenience.
        operating_unit_id = self.env['res.users'].operating_unit_default_get(self.env.uid)
        if operating_unit_id:
            res.setdefault('operating_unit_id', operating_unit_id)
        return res

    def process_employee_line(self):
        vals = {}
        context = []
        line_obj = self.env['hr.attendance.summary.line']

        summaryId = self.env.context['active_id']
        # Processing uses the employee's default operating unit internally; pass-through only.
        operating_unit_id = self.operating_unit_id.id or False

        selected_ids_for_line = line_obj.search([('att_summary_id', '=', summaryId)])
        inserted_employee_ids = {line.employee_id.id for line in selected_ids_for_line}
        to_add = self.employee_ids.filtered(lambda emp: emp.id not in inserted_employee_ids)
        duplicate_employee_ids_filter = self.env['hr.employee'].search(
            [('id', 'in', to_add.ids)],
            order='employee_sequence, name, id',
        ).ids

        attendanceProcess = self.env['hr.attendance.summary.temp']
        attendanceProcess.process(duplicate_employee_ids_filter, summaryId, operating_unit_id)

        return {
            'view_type': 'form',
            'view_mode': 'form',
            'src_model': 'hr.attendance.summary',
            'res_model': 'hr.attendance.summary',
            'view_id': False,
            'type': 'ir.actions.act_window',
            'res_id': self.env.context['active_id']
        }
