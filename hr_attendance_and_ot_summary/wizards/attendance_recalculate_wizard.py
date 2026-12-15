from odoo import models, fields, api


class HrAttendanceRecalculateWizard(models.TransientModel):
    _name = 'attendance.recalculate.wizard'
    _description = 'Attendance Recalculate Wizard'

    operating_unit_id = fields.Many2one('operating.unit', string='Operating Unit', readonly=True)
    allowed_line_ids = fields.Many2many(
        'hr.attendance.summary.line',
        'attendance_recalc_allowed_line_rel',
        'wizard_id',
        'line_id',
        string='Allowed Lines',
        readonly=True,
    )
    line_ids = fields.Many2many(
        'hr.attendance.summary.line',
        'attendance_recalc_selected_line_rel',
        'wizard_id',
        'line_id',
        string='Attendance Summary Lines',
        domain="[('id', 'in', allowed_line_ids)]",
    )

    @api.model
    def default_get(self, fields_list):
        res = super(HrAttendanceRecalculateWizard, self).default_get(fields_list)
        summary_id = self.env.context.get('active_id')
        if summary_id:
            summary = self.env['hr.attendance.summary'].browse(summary_id)
            # Do not use hr.attendance.summary.operating_unit_id anymore.
            # Try to derive operating unit from the employees on the summary lines,
            # otherwise fall back to the current user's default operating unit.
            operating_unit_id = False
            if summary.att_summary_lines:
                first_employee = summary.att_summary_lines[0].employee_id
                if first_employee and first_employee.default_operating_unit_id:
                    operating_unit_id = first_employee.default_operating_unit_id.id
            if not operating_unit_id:
                operating_unit_id = self.env['res.users'].operating_unit_default_get(self.env.uid)

            if operating_unit_id:
                res['operating_unit_id'] = operating_unit_id
            res['allowed_line_ids'] = [(6, 0, summary.att_summary_lines.ids)]
        return res

    def process_recalculate(self):
        self.ensure_one()
        summary_id = self.env.context.get('active_id')
        if not summary_id:
            return
        operating_unit_id = self.operating_unit_id.id
        employee_ids = self.line_ids.sorted('employee_sequence, employee_id').mapped('employee_id').ids
        if not employee_ids:
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'hr.attendance.summary',
                'res_id': summary_id,
                'view_mode': 'form',
                'target': 'current',
            }

        attendance_process = self.env['hr.attendance.summary.temp']
        attendance_process.process(employee_ids, summary_id, operating_unit_id)

        return {
            'type': 'ir.actions.act_window',
            'res_model': 'hr.attendance.summary',
            'res_id': summary_id,
            'view_mode': 'form',
            'target': 'current',
        }
