from odoo import api, fields, models, _
from odoo.exceptions import UserError


class HrAttendanceBatchEntryLine(models.Model):
    _name = 'hr.attendance.batch.entry.line'
    _description = 'Attendance Batch Entry Line'

    batch_id = fields.Many2one('hr.attendance.batch.entry', required=True, ondelete='cascade')
    employee_id = fields.Many2one('hr.employee', required=True, index=True)

    company_id = fields.Many2one('res.company', store=True, required=False)
    department_id = fields.Many2one('hr.department', store=True, required=False)
    work_location_id = fields.Many2one('hr.work.location', string='Work Location', store=True, required=False)
    operating_unit_id = fields.Many2one('operating.unit', string='Operating Unit', store=True, required=False)

    date = fields.Date(required=True, index=True)
    check_in = fields.Datetime(required=True)
    check_out = fields.Datetime(required=True)

    attendance_id = fields.Many2one('hr.attendance', string='Attendance', readonly=True, copy=False)

    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirmed'),
        ('validate', 'Approved'),
        ('refuse', 'Refused'),
        ('cancel', 'Cancelled')
    ], default='draft', readonly=True)

    # def write(self, vals):
    #     # for line in self:
    #     #     if line.batch_id.state != 'draft':
    #     #         raise UserError(_('You can only edit lines while the batch is in Draft.'))
    #     return super().write(vals)

    # def unlink(self):
    #     # for line in self:
    #     #     if line.batch_id.state != 'draft':
    #     #         raise UserError(_('You can only delete lines while the batch is in Draft.'))
    #     return super().unlink()

    def write(self, vals):
        for line in self:
            if line.batch_id.state == 'validate':
                raise UserError(_('You cannot edit lines when the batch is approved. Please reset the batch to draft first.'))
        return super().write(vals)

    def unlink(self):
        for line in self:
            if line.batch_id.state == 'validate':
                raise UserError(_('You cannot delete lines when the batch is approved. Please reset the batch to draft first.'))
        return super().unlink()