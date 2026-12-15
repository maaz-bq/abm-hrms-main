from datetime import datetime, timedelta, date
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError
from pytz import timezone


class HrAttendanceBatchEntry(models.Model):
    _name = 'hr.attendance.batch.entry'
    _description = 'Attendance Batch Entry'
    _inherit = ['mail.thread']

    def _default_name(self):
        return self.env['ir.sequence'].next_by_code('attendance.batch') or _('Attendance Batch')
    
    name = fields.Char(string='Batch Name', default=_default_name, tracking=True)
    from_date = fields.Date(string='From Date', required=True, tracking=True)
    to_date = fields.Date(string='To Date', required=True, tracking=True)

    check_in_time = fields.Float(string='Check-In', help='Time only (float hours)', tracking=True)
    check_out_time = fields.Float(string='Check-Out', help='Time only (float hours)', tracking=True)

    according_to_roster = fields.Boolean(string='According to roster', default=True, tracking=True)
    delete_overlap = fields.Boolean(string='Delete Overlap Data', default=True, tracking=True)

    employee_ids = fields.Many2many('hr.employee', string='Employees', tracking=True)

    line_ids = fields.One2many('hr.attendance.batch.entry.line', 'batch_id', string='Draft Lines', copy=False, tracking=True)

    # Add this field in hr_attendance_batch_entry.py after line 33

    line_count = fields.Integer(string='Lines Count', compute='_compute_line_count', store=False)

    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirmed'),
        ('refuse', 'Refused'),
        ('validate', 'Approved'),
        ('cancel', 'Cancelled')
    ], string='Status', tracking=True, readonly=True, copy=False, default='draft')

    company_id = fields.Many2one('res.company', default=lambda s: s.env.company, readonly=True)

    # Add this method in hr_attendance_batch_entry.py after the company_id field
    

    @api.depends('line_ids')
    def _compute_line_count(self):
        for rec in self:
            rec.line_count = len(rec.line_ids)

    @api.constrains('from_date', 'to_date')
    def _check_date_range(self):
        for rec in self:
            if rec.from_date and rec.to_date and rec.to_date < rec.from_date:
                raise ValidationError(_('To Date cannot be earlier than From Date'))
            
    def action_view_lines(self):
        self.ensure_one()
        return {
            'name': 'Batch Lines',
            'type': 'ir.actions.act_window',
            'res_model': 'hr.attendance.batch.entry.line',
            'view_mode': 'list,form',
            'domain': [('batch_id', '=', self.id)],
            'context': {'default_batch_id': self.id},
        }

    def _daterange(self, start: date, end: date):
        day = timedelta(days=1)
        curr = start
        while curr <= end:
            yield curr
            curr += day

    def _float_time_to_datetime(self, d: date, f: float):
        if f is None:
            return None
        hours = int(f)
        minutes = int(round((f - hours) * 60))
        return datetime(d.year, d.month, d.day, hours, minutes, 0)

    def _get_roster_times(self, emp, d: date):
        """Use attendance.utility to get start/end times for a specific date."""
        pre_d = d - timedelta(days=1)
        pre_d = datetime.combine(pre_d, datetime.min.time())
        post_d = d + timedelta(days=1)
        post_d = datetime.combine(post_d, datetime.max.time())
        util = self.env['attendance.utility']
        duty_map = util.getDutyTimeByEmployeeId(emp.id, pre_d, post_d)
        key = d.strftime('%Y.%m.%d')
        duty = duty_map.get(key)
        if not duty:
            return None, None
        return duty.startDutyTime, duty.endDutyTime

    def action_generate(self):
        for rec in self:
            if rec.state != 'draft':
                raise UserError(_('You can only generate in Draft state.'))
            if not rec.employee_ids:
                raise UserError(_('Please select at least one employee.'))
            if not rec.according_to_roster and (rec.check_in_time is None or rec.check_out_time is None):
                raise UserError(_('Please set Check-In and Check-Out time or enable "According to roster".'))
            if not rec.from_date or not rec.to_date:
                raise UserError(_('Please set From Date and To Date.'))

            if rec.line_ids:
                rec.line_ids.unlink()

            lines_vals = []
            for emp in rec.employee_ids:
                for d in rec._daterange(rec.from_date, rec.to_date):
                    if rec.according_to_roster:
                        start_dt, end_dt = rec._get_roster_times(emp, d)
                        if not start_dt or not end_dt:
                            continue
                    else:
                        start_dt = rec._float_time_to_datetime(d, rec.check_in_time)
                        end_dt = rec._float_time_to_datetime(d, rec.check_out_time)
                        if not start_dt or not end_dt:
                            continue
                        if end_dt <= start_dt:
                            end_dt = end_dt + timedelta(days=1)

                    lines_vals.append({
                        'batch_id': rec.id,
                        'employee_id': emp.id,
                        'date': d,
                        'check_in': start_dt - timedelta(hours=6),
                        'check_out': end_dt - timedelta(hours=6),
                        'company_id': emp.company_id.id or rec.company_id.id or self.env.company.id or False,
                        'department_id': emp.department_id.id if emp.department_id else False,
                        'work_location_id': emp.work_location_id.id if emp.work_location_id else False,
                        # 'operating_unit_id': emp.operating_unit_id.id if emp.operating_unit_id else False,
                        # 'attendance_id': 
                        'state': 'draft',
                    })

            if not lines_vals:
                raise UserError(_('No lines generated. Check roster or time settings.'))

            self.env['hr.attendance.batch.entry.line'].create(lines_vals)
        return True

    def action_confirm(self):
        self.write({'state': 'confirm'})
        return True

    def action_refuse(self):
        self.write({'state': 'refuse'})
        return True

    def action_cancel(self):
        self.write({'state': 'cancel'})
        return True

    def action_validate(self):
        """Create hr.attendance from draft/confirm lines; set lines and batch to validate."""
        for rec in self:
            create_vals = []
            error_message = ""
            for line in rec.line_ids:
                # if line.state not in ('draft', 'confirm'):
                #     continue
                overlap = self.env['hr.attendance'].search_read([
                    ('employee_id', '=', line.employee_id.id),
                    ('check_in', '<=', line.check_out),
                    ('check_out', '>=', line.check_in),
                ], limit=1)
                if overlap:
                    if rec.delete_overlap:
                        line.unlink()
                    else:
                        error_message += _("""Overlap attendance exists for Employee: %s, Check-In: %s, Check-Out: %s\n""") % (
                            line.employee_id.name,
                            overlap[0]['check_in'],
                            overlap[0]['check_out'],
                        )
                    continue
                create_vals.append({
                    'employee_id': line.employee_id.id,
                    'check_in': line.check_in,
                    'check_out': line.check_out,
                    'in_mode': 'batch',
                    'out_mode': 'batch',
                    # 'company_id': line.company_id.id or rec.company_id.id,
                })
            if error_message:
                raise UserError(error_message)
            if create_vals:
                atts = self.env['hr.attendance'].create(create_vals)
                map_key = {(a.employee_id.id, a.check_in, a.check_out): a.id for a in atts}
                for line in rec.line_ids:
                    att_id = map_key.get((line.employee_id.id, line.check_in, line.check_out))
                    if att_id:
                        line.write({'attendance_id': att_id})
                    # elif line.state in ('draft', 'confirm'):
                    #     line.write({'state': 'validate'})
            # else:
            #     rec.line_ids.filtered(lambda l: l.state in ('draft', 'confirm')).write({'state': 'validate'})
            rec.write({'state': 'validate'})
        return True

    def action_reset_to_draft(self):
        """Delete created attendances and reset lines and batch to draft."""
        for rec in self:
            to_delete = rec.line_ids.mapped('attendance_id')
            if to_delete:
                to_delete.unlink()
            # rec.line_ids.write({'attendance_id': False, 'state': 'draft'})
            rec.write({'state': 'draft'})
        return True

    def write(self, vals):
        for rec in self:
            if rec.state == 'validate' and vals.get('state') != 'draft':
                raise UserError(_('You cannot edit an approved batch entry. Please reset to draft first.'))
        return super().write(vals)

    def unlink(self):
        for rec in self:
            if rec.state == 'validate':
                raise UserError(_('You cannot delete an approved batch entry. Please reset to draft first.'))
        return super().unlink()