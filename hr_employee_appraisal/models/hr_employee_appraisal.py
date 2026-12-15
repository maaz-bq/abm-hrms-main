# -*- coding: utf-8 -*-

from datetime import timedelta
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class HrEmployeeAppraisal(models.Model):
    _name = 'hr.employee.appraisal'
    _description = 'HR Employee Appraisal'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name desc'

    name = fields.Char(
        string='Name',
        required=True,
        readonly=True,
        copy=False,
        default=lambda self: _('New'),
        tracking=True,
    )
    title = fields.Char(
        string='Title',
        tracking=True,
    )
    description = fields.Text(
        string='Description',
        tracking=True,
    )
    effective_date = fields.Date(
        string='Effective Date',
        required=False,
        tracking=True,
        help="Required before Approve. When the new contracts will start.",
    )
    approval_date = fields.Date(
        string='Approval Date',
        readonly=True,
        tracking=True,
    )
    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('contract_generated', 'Contract Generated'),
            ('confirmed', 'Confirmed'),
            ('approved', 'Approved'),
        ],
        string='State',
        default='draft',
        required=True,
        tracking=True,
    )
    contract_line_ids = fields.One2many(
        'hr.employee.appraisal.line',
        'appraisal_id',
        string='Contract Lines',
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company,
        tracking=True,
    )
    default_value_percentage = fields.Float(
        string='Default Value (%)',
        digits='Payroll',
        default=lambda self: self.env.company.appraisal_default_value_percentage or 0.0,
        tracking=True,
        help="Default percentage value for new contract lines (e.g. 10 for 10%). Used when Adjustment Type is Percentage.",
    )
    line_count = fields.Integer(
        string='Lines',
        compute='_compute_line_stats',
        store=False,
    )
    job_change_count = fields.Integer(
        string='Job Changes',
        compute='_compute_line_stats',
        store=False,
    )
    total_wage_diff = fields.Float(
        string='Total Δ Wage',
        compute='_compute_line_stats',
        store=False,
        digits='Payroll',
    )
    all_lines_have_new_contract = fields.Boolean(
        string='All Lines Have New Contract',
        compute='_compute_all_lines_have_new_contract',
        store=False,
    )

    @api.depends('contract_line_ids', 'contract_line_ids.new_contract_id')
    def _compute_all_lines_have_new_contract(self):
        for rec in self:
            rec.all_lines_have_new_contract = all(
                line.new_contract_id for line in rec.contract_line_ids
            )

    @api.model
    def create(self, vals):
        if vals.get('name', _('New')) == _('New'):
            vals['name'] = self.env['ir.sequence'].next_by_code(
                'hr.employee.appraisal'
            ) or _('New')
        return super(HrEmployeeAppraisal, self).create(vals)

    @api.depends(
        'contract_line_ids.change_type',
        'contract_line_ids.current_wage',
        'contract_line_ids.new_wage',
    )
    def _compute_line_stats(self):
        for rec in self:
            lines = rec.contract_line_ids
            rec.line_count = len(lines)
            rec.job_change_count = len(lines.filtered(lambda l: l.change_type in ('promotion', 'both', 'demotion', 'decrement_demotion') and l.new_job_id))
            rec.total_wage_diff = sum(
                (l.new_wage - l.current_wage)
                for l in lines
                if l.change_type in ('increment', 'both', 'decrement', 'decrement_demotion')
            )

    def action_view_lines(self):
        self.ensure_one()
        action = self.env.ref('hr_employee_appraisal.action_hr_employee_appraisal_line').read()[0]
        action['domain'] = [('appraisal_id', '=', self.id)]
        action['context'] = {
            **(self.env.context or {}),
            'default_appraisal_id': self.id,
        }
        return action

    @api.constrains('company_id', 'contract_line_ids')
    def _check_company_consistency(self):
        for rec in self:
            line_companies = rec.contract_line_ids.mapped('company_id').filtered(lambda c: c)
            if not line_companies:
                continue
            if len(line_companies) > 1:
                raise ValidationError(_("You cannot mix employees from different companies in one appraisal."))
            if rec.company_id and line_companies[0] != rec.company_id:
                raise ValidationError(_("All lines must belong to the same company as the appraisal."))

    @api.constrains('contract_line_ids')
    def _check_duplicate_employees(self):
        """Ensure no duplicate employees in contract lines"""
        for record in self:
            employee_ids = record.contract_line_ids.mapped('employee_id.id')
            if len(employee_ids) != len(set(employee_ids)):
                # Find duplicate employee names
                seen = set()
                duplicates = []
                for line in record.contract_line_ids:
                    emp_id = line.employee_id.id
                    if emp_id in seen:
                        duplicates.append(line.employee_id.name)
                    else:
                        seen.add(emp_id)
                raise ValidationError(
                    _('Duplicate employees found in contract lines: %s') % ', '.join(set(duplicates))
                )

    def action_confirm(self):
        """Confirm the appraisal from Contract Generated. Auto-generates new contracts for any new lines if not yet done."""
        for record in self:
            if record.state != 'contract_generated':
                raise UserError(_('Only appraisals in Contract Generated state can be confirmed.'))

            if not record.contract_line_ids:
                raise UserError(_('Please add at least one contract line.'))

            # Auto-generate new contracts for lines that do not have one yet (e.g. newly added in contract_generated).
            # _generate_contracts validates all lines (including New Job Position for promotion/demotion) before generating.
            record._generate_contracts()

            record.state = 'confirmed'

    def action_reset_to_draft(self):
        """Reset to draft from Contract Generated state. Unlinks all new contracts."""
        for record in self:
            if record.state != 'contract_generated':
                raise UserError(_('Only Contract Generated records can be reset to draft.'))

            contracts_to_unlink = record.contract_line_ids.mapped('new_contract_id')
            record.contract_line_ids.write({'new_contract_id': False})
            contracts_to_unlink.unlink()

            record.state = 'draft'

    def action_reset_to_contract_generated(self):
        """Reset to Contract Generated from Confirmed state."""
        for record in self:
            if record.state != 'confirmed':
                raise UserError(_('Only Confirmed records can be reset to Contract Generated.'))
            record.state = 'contract_generated'

    def action_generate_contracts(self):
        """Create/update hr.contract from appraisal lines. In draft: set state to Contract Generated. In contract_generated: only generate, no state change."""
        self.ensure_one()
        if self.state not in ('draft', 'contract_generated'):
            raise UserError(_('Generate Contracts is only available in Draft or Contract Generated.'))
        if not self.contract_line_ids:
            raise UserError(_('Please add at least one contract line.'))

        self._generate_contracts()
        if self.state == 'draft':
            self.state = 'contract_generated'

    def _generate_contracts(self):
        """Create/update hr.contract in draft from appraisal lines. Skip lines without contract_id. No state change."""
        self.ensure_one()
        for line in self.contract_line_ids:
            line._validate_line()
        Contract = self.env['hr.contract']
        effective = self.effective_date or fields.Date.context_today(self)
        skipped_no_contract = []

        for line in self.contract_line_ids:
            if not line.contract_id:
                name = line.employee_id.name if line.employee_id else _('Unknown')
                skipped_no_contract.append(name)
                continue

            job_id = line.new_job_id or line.contract_id.job_id
            wage = line.new_wage
            vals = {
                'wage': wage,
                'job_id': job_id.id if job_id else False,
            }

            if line.new_contract_id:
                line.new_contract_id.write(vals)
            else:
                override_vals = {
                    'date_start': effective,
                    'date_end': False,
                    'state': 'draft',
                    'wage': wage,
                    'job_id': job_id.id if job_id else False,
                }
                new_contract_vals = line.contract_id.copy_data(override_vals)[0]
                new_contract_vals.pop('id', None)
                new_contract_vals.pop('message_follower_ids', None)
                new_contract_vals.pop('message_ids', None)
                new_contract_vals.pop('activity_ids', None)
                new_contract = Contract.create(new_contract_vals)
                new_contract.name = _('%s (Amended via %s)') % (line.employee_id.name, self.name)
                line.new_contract_id = new_contract

        if skipped_no_contract:
            self.message_post(body=_('Skipped (no contract): %s') % ', '.join(sorted(set(skipped_no_contract))))

    def action_approve(self):
        """Approve the appraisal and process contract updates"""
        for record in self:
            if record.state != 'confirmed':
                raise UserError(_('Only confirmed records can be approved.'))

            if not record.contract_line_ids:
                raise UserError(_('Please add at least one contract line.'))

            if not record.effective_date:
                raise UserError(_('Effective Date is required before Approve.'))

            missing = [l.employee_id.name for l in record.contract_line_ids if not l.new_contract_id]
            if missing:
                raise UserError(_('Generate contracts first for all lines. Missing: %s') % ', '.join(missing))

            record.approval_date = fields.Date.today()
            record.state = 'approved'
            record._process_contract_updates()

    def _process_contract_updates(self):
        """Expire old contracts and activate new_contract_id. Do not create contracts."""
        self.ensure_one()
        if not self.effective_date:
            raise UserError(_('Effective Date is required.'))

        amendment_date = self.effective_date
        end_date = amendment_date - timedelta(days=1)

        for line in self.contract_line_ids:
            if not line.contract_id:
                continue
            if not line.new_contract_id:
                continue

            line.contract_id.write({'date_end': end_date})
            line.new_contract_id.write({'date_start': amendment_date, 'state': 'open'})
            if getattr(line, 'change_type', 'increment') in ('promotion', 'both', 'demotion', 'decrement_demotion') and line.new_job_id:
                line.employee_id.write({'job_id': line.new_job_id.id})

    def write(self, vals):
        """Prevent editing when in confirmed or approved state; allow effective_date in confirmed."""
        for record in self:
            if record.state == 'confirmed':
                allowed_fields = {'state', 'approval_date', 'effective_date'}
                if not all(f in allowed_fields for f in vals.keys()):
                    raise UserError(_('Cannot edit %s in %s state.') % (record.name, record.state))
            elif record.state == 'approved':
                allowed_fields = {'state', 'approval_date'}
                if not all(f in allowed_fields for f in vals.keys()):
                    raise UserError(_('Cannot edit %s in %s state.') % (record.name, record.state))
        return super(HrEmployeeAppraisal, self).write(vals)
