# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, date
import logging

_logger = logging.getLogger(__name__)


class HrEmploymentStageChangeWizard(models.TransientModel):
    _name = 'hr.employment.stage.change.wizard'
    _description = 'Employment Stage Change Wizard'

    employee_id = fields.Many2one(
        'hr.employee',
        string='Employee',
        required=True,
        readonly=True
    )
    current_stage_id = fields.Many2one(
        'hr.employment.stage',
        string='Current Stage',
        readonly=True
    )
    new_stage_id = fields.Many2one(
        'hr.employment.stage',
        string='New Stage',
        required=True,
        domain="[('company_ids', 'in', company_id)]"
    )
    effective_date = fields.Date(
        string='Effective Date',
        required=True,
        default=fields.Date.today
    )
    change_reason = fields.Text(
        string='Change Reason',
        required=True,
        help='Reason for the stage change'
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        related='employee_id.company_id',
        readonly=True
    )
    
    # Available stages
    available_stage_ids = fields.Many2many(
        'hr.employment.stage',
        string='Available Stages',
        compute='_compute_available_stages'
    )

    @api.depends('company_id')
    def _compute_available_stages(self):
        """Compute available stages for the employee's company"""
        for record in self:
            if record.company_id:
                record.available_stage_ids = self.env['hr.employment.stage'].search([
                    ('company_ids', 'in', record.company_id.id),
                    ('active', '=', True)
                ])
            else:
                record.available_stage_ids = self.env['hr.employment.stage']

    @api.constrains('effective_date')
    def _check_effective_date(self):
        """Validate effective date (past dates are allowed based on local practice)"""
        # Past dates are allowed based on local practice
        pass

    @api.constrains('new_stage_id', 'current_stage_id')
    def _check_stage_change(self):
        """Ensure new stage is different from current stage"""
        for record in self:
            if record.new_stage_id == record.current_stage_id:
                raise ValidationError(
                    _('New stage must be different from current stage.')
                )

    def action_submit_stage_change(self):
        """Submit stage change for approval"""
        self.ensure_one()
        
        # Check if user has manager rights
        if not self.env.user.has_group('hr.group_hr_manager'):
            raise UserError(_('Only HR managers can change employment stages.'))
        
        # Set pending stage change
        self.employee_id.write({
            'stage_change_pending': True,
            'pending_stage_id': self.new_stage_id.id,
            'pending_effective_date': self.effective_date,
            'pending_change_reason': self.change_reason,
        })
        
        # Send notification to employee
        self._send_stage_change_notification()
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Stage Change Submitted'),
                'message': _('Employment stage change has been submitted for %s.') % self.employee_id.name,
                'type': 'success',
                'next': {'type': 'ir.actions.act_window_close'}
            }
        }

    def action_apply_stage_change(self):
        """Apply stage change immediately (for managers)"""
        self.ensure_one()
        
        # Check if user has manager rights
        if not self.env.user.has_group('hr.group_hr_manager'):
            raise UserError(_('Only HR managers can change employment stages.'))
        
        # Create stage change
        self.env['hr.employment.stage.history'].create_stage_change(
            self.employee_id,
            self.new_stage_id,
            self.effective_date,
            self.change_reason,
            'manual'
        )
        
        # Update employee record
        self.employee_id.write({
            'employment_stage_id': self.new_stage_id.id,
            'employment_stage_change_date': self.effective_date,
        })
        
        # Send notification
        self._send_stage_change_notification()
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Stage Change Applied'),
                'message': _('Employment stage has been changed for %s.') % self.employee_id.name,
                'type': 'success',
                'next': {'type': 'ir.actions.act_window_close'}
            }
        }

    def _send_stage_change_notification(self):
        """Send notification about stage change"""
        try:
            # Create message
            message = _("""
                Employment Stage Change Notification
            
                Employee: %s
                Current Stage: %s
                New Stage: %s
                Effective Date: %s
                Reason: %s
                Changed By: %s
            """) % (
                self.employee_id.name,
                self.current_stage_id.name,
                self.new_stage_id.name,
                self.effective_date,
                self.change_reason,
                self.env.user.name
            )
            
            # Post message to employee's chatter
            self.employee_id.message_post(
                body=message,
                subject=_('Employment Stage Change'),
                message_type='notification'
            )
            
        except Exception as e:
            _logger.error(f"Error sending stage change notification: {str(e)}")

    def action_cancel(self):
        """Cancel the wizard"""
        return {'type': 'ir.actions.act_window_close'} 