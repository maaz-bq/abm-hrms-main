# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, date
import logging
from ..constants import EFFECTIVE_DATE_TYPES, FIELD_LABELS

_logger = logging.getLogger(__name__)


class HrEmploymentStageBulkChangeWizard(models.TransientModel):
    _name = 'hr.employment.stage.bulk.change.wizard'
    _description = 'Bulk Employment Stage Change Wizard'
    _inherit = ['hr.employment.wizard.mixin']

    employee_ids = fields.Many2many(
        'hr.employee',
        string='Selected Employees',
        required=True,
        readonly=True
    )
    
    # Override fields from mixin to customize labels
    effective_date_type = fields.Selection(
        EFFECTIVE_DATE_TYPES,
        string='Effective Date Type', 
        default='initial_date', 
        required=True
    )
    
    # Computed fields for display
    employee_status_summary = fields.Text(
        string='Employee Status Summary',
        compute='_compute_employee_status_summary',
        store=False,
        help='Summary of employee status including employment history and initial dates'
    )

    @api.depends('employee_ids')
    def _compute_employee_status_summary(self):
        """Compute employee status summary"""
        for record in self:
            if not record.employee_ids:
                record.employee_status_summary = ''
                continue
            
            summary_lines = []
            for employee in record.employee_ids:
                status_info = f"• {employee.name} ({employee.company_id.name})"
                
                if employee.employment_stage_id:
                    status_info += f" - Current Stage: {employee.employment_stage_id.name}"
                else:
                    status_info += " - No Stage Assigned"
                
                if employee.initial_employment_date:
                    status_info += f" - Initial Date: {employee.initial_employment_date}"
                
                if employee.employment_history_count > 0:
                    status_info += f" - History Records: {employee.employment_history_count}"
                
                summary_lines.append(status_info)
            
            record.employee_status_summary = '\n'.join(summary_lines)

    def action_confirm(self):
        """Confirm and process bulk stage changes"""
        if not self.employee_ids:
            raise UserError(_('No employees selected for stage change.'))
        
        if not self.new_stage_id:
            raise UserError(_('Please select a new employment stage.'))
        
        if not self.change_reason:
            raise UserError(_('Please provide a reason for the stage change.'))
        
        # Validate stage company compatibility
        self._check_stage_company_compatibility()
        
        # Process stage changes
        success_count = 0
        error_count = 0
        error_messages = []
        
        for employee in self.employee_ids:
            try:
                # Check if employee already has employment history
                existing_history = self.env['hr.employment.stage.history'].search([
                    ('employee_id', '=', employee.id)
                ], limit=1)
                
                if existing_history:
                    error_messages.append(f"{employee.name}: Already has employment history - skipped")
                    error_count += 1
                    continue
                
                # Assign stage to employee
                self._assign_stage_to_employee(employee, self.new_stage_id)
                success_count += 1
                
            except Exception as e:
                error_messages.append(f"{employee.name}: {str(e)}")
                error_count += 1
                _logger.error(f"Error processing employee {employee.name}: {str(e)}")
        
        # Show results
        if error_count > 0:
            error_message = _('Bulk stage change completed with %s success(es) and %s error(s):\n\n') % (success_count, error_count)
            error_message += '\n'.join(error_messages)
            
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Bulk Stage Change Results'),
                    'message': error_message,
                    'type': 'warning' if error_count > 0 else 'success',
                    'sticky': True,
                }
            }
        else:
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Bulk Stage Change Successful'),
                    'message': _('Successfully changed employment stage for %s employee(s).') % success_count,
                    'type': 'success',
                    'sticky': False,
                }
            }

    def action_cancel(self):
        """Cancel the wizard"""
        return {'type': 'ir.actions.act_window_close'}
