# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, date
import logging

_logger = logging.getLogger(__name__)


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    # Employment Stage fields
    employment_stage_id = fields.Many2one(
        'hr.employment.stage',
        string='Employment Stage',
        readonly=True,
        tracking=True,
        help='Current employment stage of the employee',
        groups="hr.group_hr_user"
    )
    initial_employment_date = fields.Date(
        string='Initial Employment Date',
        help='Date when the employee initially joined the company',
        groups="hr.group_hr_user"
    )
    # Removed joining_date field - it was redundant and not used
    last_employment_date = fields.Date(
        string='Last Employment Date',
        help='Date when the employee last joined or was rehired',
        groups="hr.group_hr_user"
    )
    employment_stage_change_date = fields.Date(
        string='Stage Change Date',
        readonly=True,
        tracking=True,
        help='Date when the employment stage was last changed',
        groups="hr.group_hr_user"
    )
    next_stage_effective_date = fields.Date(
        string='Next Stage Effective Date',
        readonly=True,
        tracking=True,
        help='Date when the employee will progress to the next stage',
        groups="hr.group_hr_user"
    )
    
    # Employment History
    employment_history_stage_ids = fields.One2many(
        'hr.employment.stage.history',
        'employee_id',
        string='Employment History',
        help='History of employment stage changes'
    )
    employment_history_count = fields.Integer(
        string='History Count',
        compute='_compute_employment_history_count',
        store=False,
        groups="hr.group_hr_user"
    )
    
    # Stage progression
    days_in_current_stage = fields.Integer(
        string='Days in Current Stage',
        compute='_compute_days_in_stage',
        store=False,
        groups="hr.group_hr_user"
    )
    
    # Manager approval
    stage_change_pending = fields.Boolean(
        string='Stage Change Pending',
        help='Indicates if a stage change is pending approval',
        groups="hr.group_hr_user"
    )
    pending_stage_id = fields.Many2one(
        'hr.employment.stage',
        string='Pending Stage',
        help='Stage that will be applied when approved',
        groups="hr.group_hr_user"
    )
    pending_effective_date = fields.Date(
        string='Pending Effective Date',
        help='Effective date for the pending stage change',
        groups="hr.group_hr_user"
    )
    pending_change_reason = fields.Text(
        string='Pending Change Reason',
        help='Reason for the pending stage change',
        groups="hr.group_hr_user"
    )
    
    # Remove the _compute_joining_date method - it was not needed

    @api.depends('employment_history_stage_ids')
    def _compute_employment_history_count(self):
        """Compute the number of employment history records"""
        for record in self:
            record.employment_history_count = len(record.employment_history_stage_ids)

    @api.depends('employment_stage_change_date')
    def _compute_days_in_stage(self):
        """Compute days in current stage"""
        for record in self:
            if record.employment_stage_change_date:
                today = fields.Date.today()
                days = (today - record.employment_stage_change_date).days
                record.days_in_current_stage = max(0, days)
            else:
                record.days_in_current_stage = 0

    @api.model_create_multi
    def create(self, vals_list):
        """Override create to assign starting stage automatically for batch creation"""
        employees = super(HrEmployee, self).create(vals_list)
        
        # Process each employee
        for employee in employees:
            # Set initial employment date if not provided
            if not employee.initial_employment_date:
                employee.write({
                    'initial_employment_date': fields.Date.today(),
                })
            
            # Check if employee already has employment history
            existing_history = self.env['hr.employment.stage.history'].search([
                ('employee_id', '=', employee.id),
                ('is_current', '=', True)
            ], limit=1)
            
            # Only create history if none exists
            if not existing_history:
                if not employee.employment_stage_id and employee.company_id:
                    # Assign starting stage if not provided
                    starting_stage = self.env['hr.employment.stage'].get_starting_stage_for_company(employee.company_id)
                    if starting_stage:
                        employee.write({
                            'employment_stage_id': starting_stage.id,
                            'employment_stage_change_date': fields.Date.today(),
                        })
                        
                        # Create initial history record
                        self.env['hr.employment.stage.history'].create({
                            'employee_id': employee.id,
                            'employment_stage_id': starting_stage.id,
                            'effective_date': fields.Date.today(),
                            'is_current': True,
                            'changed_by': self.env.user.id,
                            'change_type': 'initial',
                        })
                elif employee.employment_stage_id:
                    # If stage is manually assigned, set stage change date and create history
                    employee.write({
                        'employment_stage_change_date': fields.Date.today(),
                    })
                    
                    # Create initial history record for manually assigned stage
                    self.env['hr.employment.stage.history'].create({
                        'employee_id': employee.id,
                        'employment_stage_id': employee.employment_stage_id.id,
                        'effective_date': fields.Date.today(),
                        'is_current': True,
                        'changed_by': self.env.user.id,
                        'change_type': 'initial',
                    })
        
        return employees

    def action_change_employment_stage(self):
        """Action to change employment stage"""
        self.ensure_one()
        return {
            'name': _('Change Employment Stage'),
            'type': 'ir.actions.act_window',
            'res_model': 'hr.employment.stage.change.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_employee_id': self.id,
                'default_current_stage_id': self.employment_stage_id.id,
            }
        }

    def action_view_employment_history(self):
        """Action to view employment history"""
        self.ensure_one()
        return {
            'name': _('Employment History'),
            'type': 'ir.actions.act_window',
            'res_model': 'hr.employment.stage.history',
            'view_mode': 'list,form',
            'domain': [('employee_id', '=', self.id)],
            'context': {'default_employee_id': self.id},
        }

    def action_bulk_change_employment_stage(self):
        """Action to open bulk employment stage change wizard"""
        # Get selected employees from context
        active_ids = self.env.context.get('active_ids', [])
        if not active_ids:
            raise UserError(_('No employees selected for bulk stage change.'))
        
        # Get selected employees
        selected_employees = self.env['hr.employee'].browse(active_ids)
        
        # Check if user has manager rights
        if not self.env.user.has_group('hr.group_hr_manager'):
            raise UserError(_('Only HR managers can change employment stages.'))
        
        # Pre-validate employees before opening wizard
        validation_errors = []
        eligible_employees = []
        
        for employee in selected_employees:
            # Check if employee already has employment history
            existing_history = self.env['hr.employment.stage.history'].search([
                ('employee_id', '=', employee.id)
            ], limit=1)
            
            if existing_history:
                validation_errors.append(f"{employee.name}: Already has employment history - not eligible for bulk change")
            else:
                eligible_employees.append(employee)
        
        # If no eligible employees, show error and don't open wizard
        if not eligible_employees:
            error_message = _('No eligible employees found for bulk stage change:\n\n') + '\n'.join(validation_errors)
            raise UserError(error_message)
        
        # If some employees are not eligible, show warning but proceed with eligible ones
        if validation_errors:
            warning_message = _('Warning: Some selected employees are not eligible for bulk stage change:\n\n') + '\n'.join(validation_errors)
            warning_message += _('\n\nOnly %s employee(s) will be processed.') % len(eligible_employees)
            
            # Show warning notification
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Bulk Stage Change Warning'),
                    'message': warning_message,
                    'type': 'warning',
                    'sticky': True,
                    'next': {
                        'type': 'ir.actions.act_window',
                        'res_model': 'hr.employment.stage.bulk.change.wizard',
                        'view_mode': 'form',
                        'target': 'new',
                        'context': {
                            'default_employee_ids': [(6, 0, [emp.id for emp in eligible_employees])],
                        }
                    }
                }
            }
        
        # All employees are eligible, open wizard directly
        return {
            'name': _('Bulk Employment Stage Change'),
            'type': 'ir.actions.act_window',
            'res_model': 'hr.employment.stage.bulk.change.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_employee_ids': [(6, 0, [emp.id for emp in eligible_employees])],
            }
        }

    def action_approve_stage_change(self):
        """Approve pending stage change"""
        self.ensure_one()
        if not self.stage_change_pending:
            raise UserError(_('No pending stage change to approve.'))
        
        # Create stage change
        self.env['hr.employment.stage.history'].create_stage_change(
            self,
            self.pending_stage_id,
            self.pending_effective_date,
            self.pending_change_reason,
            'manual'
        )
        
        # Update employee record
        self.write({
            'employment_stage_id': self.pending_stage_id.id,
            'employment_stage_change_date': self.pending_effective_date,
            'stage_change_pending': False,
            'pending_stage_id': False,
            'pending_effective_date': False,
            'pending_change_reason': False,
        })
        
        return True

    def action_reject_stage_change(self):
        """Reject pending stage change"""
        self.ensure_one()
        if not self.stage_change_pending:
            raise UserError(_('No pending stage change to reject.'))
        
        # Clear pending fields
        self.write({
            'stage_change_pending': False,
            'pending_stage_id': False,
            'pending_effective_date': False,
            'pending_change_reason': False,
        })
        
        return True

    def get_available_stages(self):
        """Get available stages for the employee's company"""
        if not self.company_id:
            return self.env['hr.employment.stage']
        
        return self.env['hr.employment.stage'].search([
            ('company_ids', 'in', self.company_id.id),
            ('active', '=', True)
        ], order='sequence, id')

    def get_next_stage(self):
        """Get the next stage in sequence"""
        if not self.employment_stage_id or not self.company_id:
            return False
        
        return self.env['hr.employment.stage'].get_next_stage(
            self.employment_stage_id,
            self.company_id
        )

    @api.model
    def _cron_process_stage_progression(self):
        """Cron job to process automatic stage progression"""
        _logger.info("Starting employment stage progression cron job")
        
        # Find employees with pending stage changes
        employees = self.search([
            ('next_stage_effective_date', '<=', fields.Date.today()),
            ('employment_stage_id.auto_progression', '=', True),
            ('employment_stage_id.next_stage_id', '!=', False),
        ])
        
        for employee in employees:
            try:
                # Get next stage
                next_stage = employee.employment_stage_id.next_stage_id
                
                # Create stage change
                self.env['hr.employment.stage.history'].create_stage_change(
                    employee,
                    next_stage,
                    employee.next_stage_effective_date,
                    'Automatic progression based on stage configuration',
                    'automatic'
                )
                
                # Update employee record
                employee.write({
                    'employment_stage_id': next_stage.id,
                    'employment_stage_change_date': employee.next_stage_effective_date,
                    'next_stage_effective_date': False,
                })
                
                _logger.info(f"Processed stage progression for employee {employee.name}")
                
            except Exception as e:
                _logger.error(f"Error processing stage progression for employee {employee.name}: {str(e)}")
        
        _logger.info("Completed employment stage progression cron job")
        return True

    @api.model
    def _get_default_view(self, action_id=None):
        """Override to handle success message display after bulk stage change"""
        result = super(HrEmployee, self)._get_default_view(action_id)
        
        # Check if we're returning from a successful bulk stage change
        context = self.env.context
        if context.get('bulk_stage_change_success') and context.get('success_message'):
            # Show success message
            self.env.user.notify_success(
                message=context.get('success_message'),
                title=_('Stage Change Successful')
            )
        
        return result

 



