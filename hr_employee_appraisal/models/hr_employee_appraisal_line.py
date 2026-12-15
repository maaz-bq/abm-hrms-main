# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class HrEmployeeAppraisalLine(models.Model):
    _name = 'hr.employee.appraisal.line'
    _description = 'HR Employee Appraisal Line'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id'

    appraisal_id = fields.Many2one(
        'hr.employee.appraisal',
        string='Appraisal',
        required=True,
        ondelete='cascade',
        index=True,
    )
    appraisal_state = fields.Selection(
        related='appraisal_id.state',
        string='Appraisal State',
        store=True,
        readonly=True,
    )
    employee_id = fields.Many2one(
        'hr.employee',
        string='Employee',
        required=True,
        tracking=True,
    )
    contract_id = fields.Many2one(
        'hr.contract',
        string='Contract',
        required=True,
        tracking=True,
    )
    new_contract_id = fields.Many2one(
        'hr.contract',
        string='New Contract',
        readonly=True,
        copy=False,
        tracking=True,
        help="The contract created by approving this amendment line.",
    )
    change_type = fields.Selection(
        [
            ('increment', 'Increment'),
            ('promotion', 'Promotion'),
            ('both', 'Increment & Promotion'),
            ('decrement', 'Decrement'),
            ('demotion', 'Demotion'),
            ('decrement_demotion', 'Decrement & Demotion'),
        ],
        string='Change Type',
        required=True,
        default='increment',
        tracking=True,
    )
    current_wage = fields.Float(
        string='Current Wage',
        readonly=True,
        digits='Payroll',
    )
    adjustment_type = fields.Selection(
        [('percentage', 'Percentage'), ('fixed', 'Fixed')],
        string='Adjustment Type',
        required=True,
        default='percentage',
        tracking=True,
    )
    value = fields.Float(
        string='Value',
        digits='Payroll',
        tracking=True,
        help="For percentage: enter percentage value (e.g., 15 for 15%). "
             "For fixed: enter absolute amount.",
    )
    new_job_id = fields.Many2one(
        'hr.job',
        string='New Job Position',
        tracking=True,
        help="Set only when Change Type is Promotion, Demotion, Increment & Promotion, or Decrement & Demotion.",
    )
    new_wage = fields.Float(
        string='New Wage',
        compute='_compute_new_wage',
        store=True,
        digits='Payroll',
    )
    employee_identification_id = fields.Char(
        string='Employee ID',
        related='employee_id.identification_id',
        readonly=True,
        store=True,
    )
    employee_department_id = fields.Many2one(
        'hr.department',
        string='Department',
        related='employee_id.department_id',
        readonly=True,
        store=True,
    )
    employee_job_id = fields.Many2one(
        'hr.job',
        string='Job Position',
        readonly=True,
        store=True,
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        related='employee_id.company_id',
        store=True,
        readonly=True,
    )
    name = fields.Char(
        string='Name',
        compute='_compute_name',
        store=True,
    )

    @api.depends('employee_id', 'appraisal_id', 'change_type')
    def _compute_name(self):
        """Compute name for display"""
        for line in self:
            if line.employee_id and line.appraisal_id:
                change_type_label = dict(line._fields['change_type'].selection).get(line.change_type, '')
                line.name = f"{line.employee_id.name} - {line.appraisal_id.name} ({change_type_label})"
            elif line.employee_id:
                line.name = line.employee_id.name
            else:
                line.name = _('New')

    @api.depends('change_type', 'current_wage', 'adjustment_type', 'value')
    def _compute_new_wage(self):
        """Compute new wage based on adjustment type and value"""
        for line in self:
            # Promotion-only or Demotion-only means wage remains unchanged
            if line.change_type in ('promotion', 'demotion'):
                line.new_wage = line.current_wage or 0.0
                continue

            # Increment, Both, Decrement, or Decrement & Demotion: wage changes based on value
            if not line.current_wage or not line.value:
                line.new_wage = line.current_wage or 0.0
                continue

            adjustment_method = line.adjustment_type
            is_decrement = line.change_type in ('decrement', 'decrement_demotion')

            if adjustment_method == 'percentage':
                if is_decrement:
                    # Decrement: new_wage = current_wage * (1 - value/100)
                    line.new_wage = line.current_wage * (1 - line.value / 100)
                else:
                    # Increment: new_wage = current_wage * (1 + value/100)
                    line.new_wage = line.current_wage * (1 + line.value / 100)
            else:  # fixed
                if is_decrement:
                    # Decrement: new_wage = current_wage - value
                    line.new_wage = line.current_wage - line.value
                else:
                    # Increment: new_wage = current_wage + value
                    line.new_wage = line.current_wage + line.value

    @api.onchange('employee_id')
    def _onchange_employee_id(self):
        """Auto-fill contract when employee is selected"""
        if self.employee_id:
            # Find the currently running contract
            running_contract = self.env['hr.contract'].search([
                ('employee_id', '=', self.employee_id.id),
                ('state', '=', 'open'),
                ('company_id', '=', self.employee_id.company_id.id),
            ], limit=1, order='date_start desc')

            if running_contract:
                self.contract_id = running_contract
                self.current_wage = running_contract.wage
                self.employee_job_id = self.employee_id.job_id
            else:
                self.contract_id = False
                self.current_wage = 0.0
                self.employee_job_id = False
                return {
                    'warning': {
                        'title': _('No Running Contract'),
                        'message': _('Employee %s has no running contract.') % self.employee_id.name,
                    }
                }
        else:
            self.contract_id = False
            self.current_wage = 0.0
            self.employee_job_id = False

    @api.onchange('contract_id')
    def _onchange_contract_id(self):
        """Update current wage when contract is selected"""
        if self.contract_id:
            self.current_wage = self.contract_id.wage
        else:
            self.current_wage = 0.0

    @api.constrains('employee_id', 'contract_id')
    def _check_contract_employee(self):
        """Validate that contract belongs to the employee"""
        for line in self:
            if line.contract_id and line.employee_id:
                if line.contract_id.employee_id != line.employee_id:
                    raise ValidationError(
                        _('Contract must belong to the selected employee.')
                    )

    def _validate_line(self):
        """Validate line before approval"""
        self.ensure_one()

        # Check if employee has running contract
        if not self.contract_id:
            raise UserError(
                _('Employee %s has no contract selected.') % self.employee_id.name
            )

        if self.contract_id.state != 'open':
            raise UserError(
                _('Contract for employee %s is not in running state.') % self.employee_id.name
            )

        # Ensure employee belongs to the same company as the appraisal
        if self.appraisal_id.company_id and self.employee_id.company_id and self.appraisal_id.company_id != self.employee_id.company_id:
            raise UserError(
                _('Employee %s belongs to a different company than this appraisal.') % self.employee_id.name
            )

        # Validate change_type requirements
        if self.change_type in ('promotion', 'both', 'demotion', 'decrement_demotion') and not self.new_job_id:
            raise UserError(_('New Job Position is required for Promotion / Demotion / Increment & Promotion / Decrement & Demotion.'))
        if self.change_type in ('increment', 'decrement') and self.new_job_id:
            raise UserError(_('New Job Position must be empty for Increment-only / Decrement-only lines.'))

        # Check if there's already a pending appraisal for this contract
        pending_appraisals = self.env['hr.employee.appraisal'].search([
            ('state', 'in', ['draft', 'contract_generated', 'confirmed']),
            ('contract_line_ids.contract_id', '=', self.contract_id.id),
            ('id', '!=', self.appraisal_id.id),
        ])

        if pending_appraisals:
            raise UserError(
                _('There is already a pending appraisal for contract %s.') % self.contract_id.name
            )

        # Validate value rules for increment/both/decrement/decrement_demotion
        if self.change_type in ('increment', 'both', 'decrement', 'decrement_demotion'):
            if self.value <= 0:
                raise UserError(_('Adjustment value must be greater than zero.'))

            if self.adjustment_type == 'percentage' and self.value > 100:
                raise UserError(_('Percentage value cannot exceed 100%.'))
            
            # For decrements, ensure the result doesn't go negative
            if self.change_type in ('decrement', 'decrement_demotion'):
                if self.adjustment_type == 'percentage' and self.value >= 100:
                    raise UserError(_('Percentage value for decrement must be less than 100%.'))
                elif self.adjustment_type == 'fixed' and self.value >= self.current_wage:
                    raise UserError(_('Fixed decrement value cannot exceed current wage.'))
        else:
            # Promotion-only or Demotion-only: ignore value input (treat as no wage change)
            if self.value:
                raise UserError(_('Value must be empty/zero for Promotion-only / Demotion-only lines.'))

        # Validate new wage is positive
        if self.change_type in ('increment', 'both', 'decrement', 'decrement_demotion') and self.new_wage <= 0:
            raise UserError(
                _('Calculated new wage for employee %s is not positive.') % self.employee_id.name
            )

    @api.model
    def default_get(self, fields_list):
        res = super(HrEmployeeAppraisalLine, self).default_get(fields_list)
        appraisal_id = res.get('appraisal_id') or self.env.context.get('default_appraisal_id')
        if appraisal_id and ('value' in fields_list if fields_list else True):
            appraisal = self.env['hr.employee.appraisal'].browse(appraisal_id)
            if appraisal.exists():
                res['value'] = appraisal.default_value_percentage
        return res

    @api.model
    def create(self, vals):
        """Override create to validate and auto-fill contract"""
        if vals.get('appraisal_id'):
            appraisal = self.env['hr.employee.appraisal'].browse(vals['appraisal_id'])
            if appraisal.exists() and appraisal.state in ('confirmed', 'approved'):
                raise UserError(
                    _('Cannot create an appraisal line when the appraisal is Confirmed or Approved.')
                )
        if 'value' not in vals and vals.get('appraisal_id'):
            appraisal = self.env['hr.employee.appraisal'].browse(vals['appraisal_id'])
            if appraisal.exists():
                vals['value'] = appraisal.default_value_percentage

        if 'employee_id' in vals and not vals.get('contract_id'):
            employee = self.env['hr.employee'].browse(vals['employee_id'])
            running_contract = self.env['hr.contract'].search([
                ('employee_id', '=', employee.id),
                ('state', '=', 'open'),
                ('company_id', '=', employee.company_id.id),
            ], limit=1, order='date_start desc')

            if not running_contract:
                raise UserError(
                    _('Employee %s has no running contract.') % employee.name
                )

            vals['contract_id'] = running_contract.id
            vals['current_wage'] = running_contract.wage
            if 'employee_job_id' not in vals:
                vals['employee_job_id'] = employee.job_id.id if employee.job_id else False
        
        # Always ensure current_wage is set from contract if contract_id is provided
        # Also ensure employee_job_id is set if employee_id is provided
        if 'employee_id' in vals and 'employee_job_id' not in vals:
            employee = self.env['hr.employee'].browse(vals['employee_id'])
            vals['employee_job_id'] = employee.job_id.id if employee.job_id else False
        if 'contract_id' in vals and vals.get('contract_id') and 'current_wage' not in vals:
            contract = self.env['hr.contract'].browse(vals['contract_id'])
            if contract:
                vals['current_wage'] = contract.wage

        # Promotion-only or Demotion-only should not carry wage values
        if vals.get('change_type') in ('promotion', 'demotion'):
            vals['value'] = 0.0

        return super(HrEmployeeAppraisalLine, self).create(vals)

    def write(self, vals):
        """Override write to update current_wage when contract changes"""
        for line in self:
            if line.appraisal_id.state in ('confirmed', 'approved'):
                raise UserError(
                    _('Cannot edit an appraisal line when the appraisal is Confirmed or Approved.')
                )
        if 'contract_id' in vals:
            if vals.get('contract_id'):
                contract = self.env['hr.contract'].browse(vals['contract_id'])
                vals['current_wage'] = contract.wage
            else:
                vals['current_wage'] = 0.0
        elif 'employee_id' in vals and not vals.get('contract_id'):
            # If employee changes but contract doesn't, find and set contract
            employee = self.env['hr.employee'].browse(vals['employee_id'])
            running_contract = self.env['hr.contract'].search([
                ('employee_id', '=', employee.id),
                ('state', '=', 'open'),
                ('company_id', '=', employee.company_id.id),
            ], limit=1, order='date_start desc')
            if running_contract:
                vals['contract_id'] = running_contract.id
                vals['current_wage'] = running_contract.wage
                if 'employee_job_id' not in vals:
                    vals['employee_job_id'] = employee.job_id.id if employee.job_id else False
            else:
                vals['contract_id'] = False
                vals['current_wage'] = 0.0
                if 'employee_job_id' not in vals:
                    vals['employee_job_id'] = False
        
        # Also handle general employee_id updates for employee_job_id
        if 'employee_id' in vals and 'employee_job_id' not in vals:
            employee = self.env['hr.employee'].browse(vals['employee_id'])
            vals['employee_job_id'] = employee.job_id.id if employee.job_id else False

        result = super(HrEmployeeAppraisalLine, self).write(vals)

        for record in self:
            if record.new_contract_id and record.appraisal_id.state in ('draft', 'contract_generated'):
                job_id = record.new_job_id or (record.contract_id.job_id if record.contract_id else False)
                record.new_contract_id.write({
                    'wage': record.new_wage,
                    'job_id': job_id.id if job_id else False,
                })

        # Ensure current_wage is set for all records after write
        for record in self:
            if record.contract_id and not record.current_wage:
                record.current_wage = record.contract_id.wage
            elif not record.contract_id:
                record.current_wage = 0.0

            # Keep promotion-only or demotion-only lines with no wage delta
            if record.change_type in ('promotion', 'demotion') and record.value:
                record.value = 0.0

        return result

    def unlink(self):
        for line in self:
            if line.appraisal_id.state in ('confirmed', 'approved'):
                raise UserError(
                    _('Cannot delete an appraisal line when the appraisal is Confirmed or Approved.')
                )
        return super(HrEmployeeAppraisalLine, self).unlink()
