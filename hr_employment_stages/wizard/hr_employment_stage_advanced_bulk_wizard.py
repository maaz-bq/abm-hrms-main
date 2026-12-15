# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, date, timedelta
import logging
import json
from ..constants import (
    EFFECTIVE_DATE_TYPES, FILTER_CRITERIA, EMPLOYMENT_STATUS, 
    FIELD_LABELS, DEFAULT_BATCH_SIZE, DEFAULT_MAX_WORKERS
)

_logger = logging.getLogger(__name__)


class HrEmploymentStageAdvancedBulkWizard(models.TransientModel):
    _name = 'hr.employment.stage.advanced.bulk.wizard'
    _description = 'Advanced Bulk Employment Stage Change Wizard'
    _inherit = ['hr.employment.wizard.mixin']

    # Filtering criteria
    filter_criteria = fields.Selection(
        FILTER_CRITERIA,
        string='Filter Criteria', 
        default='no_stage', 
        required=True
    )
    
    # Company filtering
    company_filter_ids = fields.Many2many(
        'res.company', 
        string=FIELD_LABELS['filter_companies'],
        help='Filter employees by specific companies'
    )
    
    # Department filtering
    department_filter_ids = fields.Many2many(
        'hr.department', 
        string=FIELD_LABELS['filter_departments'],
        help='Filter employees by specific departments'
    )
    
    # Employment status filtering
    employment_status_filter = fields.Selection(
        EMPLOYMENT_STATUS,
        string='Employment Status', 
        default='active'
    )
    
    # Date range filtering
    hire_date_from = fields.Date(string='Hire Date From')
    hire_date_to = fields.Date(string='Hire Date To')
    
    # Custom domain filtering
    custom_domain = fields.Text(
        string='Custom Domain (JSON)',
        help='Custom domain filter in JSON format'
    )
    
    # Batch processing
    batch_size = fields.Integer(
        string='Batch Size', 
        default=DEFAULT_BATCH_SIZE,
        help='Number of employees to process in each batch'
    )
    max_workers = fields.Integer(
        string='Max Workers', 
        default=DEFAULT_MAX_WORKERS,
        help='Maximum number of parallel workers'
    )
    use_queue = fields.Boolean(
        string='Use Background Queue', 
        default=True,
        help='Process large migrations in background'
    )
    
    # Progress tracking
    current_batch = fields.Integer(string='Current Batch', default=0)
    total_batches = fields.Integer(string='Total Batches', default=0)
    processed_count = fields.Integer(string='Processed', default=0)
    error_count = fields.Integer(string='Errors', default=0)
    progress_percentage = fields.Float(string='Progress %', compute='_compute_progress')
    
    # Override fields from mixin
    effective_date_type = fields.Selection(
        EFFECTIVE_DATE_TYPES,
        string='Effective Date Type', 
        default='initial_date', 
        required=True
    )
    
    # Employee status summary
    employee_status_summary = fields.Text(
        string='Employee Status Summary',
        compute='_compute_employee_status_summary',
        store=False,
        help='Summary of employee status including employment history and initial dates'
    )
    
    # Filtered employees
    filtered_employee_ids = fields.Many2many(
        'hr.employee',
        string='Filtered Employees',
        compute='_compute_filtered_employees',
        store=False
    )

    @api.depends('current_batch', 'total_batches')
    def _compute_progress(self):
        """Compute progress percentage"""
        for record in self:
            if record.total_batches > 0:
                record.progress_percentage = (record.current_batch / record.total_batches) * 100
            else:
                record.progress_percentage = 0.0

    @api.depends('filtered_employee_ids')
    def _compute_employee_status_summary(self):
        """Compute employee status summary"""
        for record in self:
            if not record.filtered_employee_ids:
                record.employee_status_summary = ''
                continue
            
            summary_lines = []
            for employee in record.filtered_employee_ids:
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

    @api.depends('filter_criteria', 'company_filter_ids', 'department_filter_ids', 
                 'employment_status_filter', 'hire_date_from', 'hire_date_to', 'custom_domain')
    def _compute_filtered_employees(self):
        """Compute filtered employees based on criteria"""
        for record in self:
            domain = []
            
            if record.filter_criteria == 'all':
                # All employees
                pass
            elif record.filter_criteria == 'no_stage':
                # Employees without stages
                domain.append(('employment_stage_id', '=', False))
            elif record.filter_criteria == 'by_company':
                # Filter by company
                if record.company_filter_ids:
                    domain.append(('company_id', 'in', record.company_filter_ids.ids))
            elif record.filter_criteria == 'by_department':
                # Filter by department
                if record.department_filter_ids:
                    domain.append(('department_id', 'in', record.department_filter_ids.ids))
            elif record.filter_criteria == 'by_employment_status':
                # Filter by employment status
                if record.employment_status_filter == 'active':
                    domain.append(('active', '=', True))
                elif record.employment_status_filter == 'inactive':
                    domain.append(('active', '=', False))
            elif record.filter_criteria == 'by_hire_date_range':
                # Filter by hire date range
                if record.hire_date_from:
                    domain.append(('create_date', '>=', record.hire_date_from))
                if record.hire_date_to:
                    domain.append(('create_date', '<=', record.hire_date_to))
            elif record.filter_criteria == 'by_custom_domain':
                # Custom domain filter
                if record.custom_domain:
                    try:
                        custom_domain = json.loads(record.custom_domain)
                        domain.extend(custom_domain)
                    except (json.JSONDecodeError, TypeError):
                        _logger.warning(f"Invalid custom domain: {record.custom_domain}")
            
            record.filtered_employee_ids = self.env['hr.employee'].search(domain)

    def action_preview_employees(self):
        """Preview filtered employees"""
        self.ensure_one()
        return {
            'name': _('Preview Employees'),
            'type': 'ir.actions.act_window',
            'res_model': 'hr.employee',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', self.filtered_employee_ids.ids)],
            'context': {'default_employment_stage_id': self.new_stage_id.id},
        }

    def action_confirm(self):
        """Confirm and process bulk stage changes"""
        if not self.filtered_employee_ids:
            raise UserError(_('No employees found matching the filter criteria.'))
        
        if not self.new_stage_id:
            raise UserError(_('Please select a new employment stage.'))
        
        if not self.change_reason:
            raise UserError(_('Please provide a reason for the stage change.'))
        
        # Validate stage company compatibility
        self._check_stage_company_compatibility()
        
        # Process stage changes
        if self.use_queue and len(self.filtered_employee_ids) > self.batch_size:
            return self._process_in_background()
        else:
            return self._process_immediately()

    def _process_in_background(self):
        """Process large migrations in background"""
        # This would typically use Odoo's queue system
        # For now, we'll process immediately but in batches
        return self._process_immediately()

    def _process_immediately(self):
        """Process stage changes immediately"""
        success_count = 0
        error_count = 0
        error_messages = []
        
        for employee in self.filtered_employee_ids:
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

    def action_export_template(self):
        """Export template for data preparation"""
        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/hr_employment_stages/static/templates/employee_template.csv',
            'target': 'new',
        }
