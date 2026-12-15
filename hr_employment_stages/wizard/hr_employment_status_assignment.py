# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, date
import logging
from ..constants import (
    EFFECTIVE_DATE_TYPES, STATUS_CRITERIA, EMPLOYMENT_TYPES, 
    DEFAULT_NOTICE_PERIOD_DAYS
)

_logger = logging.getLogger(__name__)


class HrEmploymentStatusAssignment(models.TransientModel):
    _name = 'hr.employment.status.assignment'
    _description = 'Status-Based Stage Assignment Wizard'
    _inherit = ['hr.employment.wizard.mixin']

    status_criteria = fields.Selection(
        STATUS_CRITERIA,
        string='Status Criteria', 
        required=True
    )
    
    # Active/Inactive mapping
    active_stage_id = fields.Many2one(
        'hr.employment.stage', 
        string='Active Employee Stage',
        help='Stage for active employees'
    )
    inactive_stage_id = fields.Many2one(
        'hr.employment.stage', 
        string='Inactive Employee Stage',
        help='Stage for inactive employees'
    )
    
    # Employment type mapping
    employment_type_mapping_ids = fields.One2many(
        'hr.employment.type.mapping',
        'wizard_id',
        string='Employment Type Mappings',
        help='Define stage assignments for different employment types'
    )
    
    # Notice period mapping
    notice_period_stage_id = fields.Many2one(
        'hr.employment.stage',
        string='Notice Period Stage',
        help='Stage for employees in notice period'
    )
    notice_period_days = fields.Integer(
        string='Notice Period Days',
        default=DEFAULT_NOTICE_PERIOD_DAYS,
        help='Number of days to consider as notice period'
    )
    
    # Custom criteria
    custom_domain = fields.Text(
        string='Custom Domain (JSON)',
        help='Custom domain filter in JSON format for custom criteria'
    )
    custom_stage_id = fields.Many2one(
        'hr.employment.stage',
        string='Custom Stage',
        help='Stage for employees matching custom criteria'
    )
    
    # Override effective date type from mixin
    effective_date_type = fields.Selection(
        EFFECTIVE_DATE_TYPES,
        string='Effective Date Type', 
        default='initial_date', 
        required=True
    )
    
    # Processing options
    update_existing = fields.Boolean(
        string='Update Existing Assignments',
        default=False,
        help='Update employees who already have stage assignments'
    )
    
    # Results
    assignment_results = fields.Text(string='Assignment Results', readonly=True)
    success_count = fields.Integer(string='Success Count', readonly=True)
    error_count = fields.Integer(string='Error Count', readonly=True)
    warning_count = fields.Integer(string='Warning Count', readonly=True)

    @api.onchange('status_criteria')
    def _onchange_status_criteria(self):
        """Update fields based on status criteria"""
        if self.status_criteria == 'employment_type':
            # Create default employment type mappings
            if not self.employment_type_mapping_ids:
                default_types = [
                    ('full_time', 'Full Time'),
                    ('part_time', 'Part Time'),
                    ('contract', 'Contract'),
                    ('temporary', 'Temporary'),
                    ('intern', 'Intern'),
                    ('consultant', 'Consultant'),
                ]
                
                for emp_type, emp_name in default_types:
                    self.env['hr.employment.type.mapping'].create({
                        'wizard_id': self.id,
                        'employment_type': emp_type,
                        'reason': f'Default assignment for {emp_name} employees',
                    })

    def action_preview_assignments(self):
        """Preview assignments before processing"""
        self.ensure_one()
        employees = self._get_employees_for_criteria()
        
        return {
            'name': _('Preview Assignments'),
            'type': 'ir.actions.act_window',
            'res_model': 'hr.employee',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', employees.ids)],
        }

    def action_confirm_assignments(self):
        """Confirm and process status-based assignments"""
        self.ensure_one()
        
        if not self.change_reason:
            raise UserError(_('Please provide a reason for the assignments.'))
        
        employees = self._get_employees_for_criteria()
        
        if not employees:
            raise UserError(_('No employees found matching the criteria.'))
        
        success_count = 0
        error_count = 0
        warning_count = 0
        results = []
        
        if self.status_criteria == 'active_inactive':
            success, error, warning = self._process_active_inactive_assignments(employees)
            success_count += success
            error_count += error
            warning_count += warning
        elif self.status_criteria == 'employment_type':
            success, error, warning = self._process_employment_type_assignments(employees)
            success_count += success
            error_count += error
            warning_count += warning
        elif self.status_criteria == 'notice_period':
            success, error, warning = self._process_notice_period_assignments(employees)
            success_count += success
            error_count += error
            warning_count += warning
        elif self.status_criteria == 'custom':
            success, error, warning = self._process_custom_assignments(employees)
            success_count += success
            error_count += error
            warning_count += warning
        
        # Update results
        self.write({
            'success_count': success_count,
            'error_count': error_count,
            'warning_count': warning_count,
            'assignment_results': f'Success: {success_count}, Errors: {error_count}, Warnings: {warning_count}'
        })
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Assignment Results'),
                'message': _('Processed %s employees: %s success, %s errors, %s warnings') % 
                          (len(employees), success_count, error_count, warning_count),
                'type': 'success' if error_count == 0 else 'warning',
                'sticky': True,
            }
        }

    def _get_employees_for_criteria(self):
        """Get employees based on status criteria"""
        domain = []
        
        if self.status_criteria == 'active_inactive':
            # Get all employees
            pass
        elif self.status_criteria == 'employment_type':
            # Get employees with specific employment types
            emp_types = self.employment_type_mapping_ids.mapped('employment_type')
            if emp_types:
                # Note: This assumes employment_type is a field on hr.employee
                # You may need to adjust based on your actual field structure
                domain.append(('employment_type', 'in', emp_types))
        elif self.status_criteria == 'notice_period':
            # Get employees in notice period
            notice_date = date.today() - timedelta(days=self.notice_period_days)
            domain.append(('create_date', '<=', notice_date))
        elif self.status_criteria == 'custom':
            # Use custom domain
            if self.custom_domain:
                try:
                    import json
                    custom_domain = json.loads(self.custom_domain)
                    domain.extend(custom_domain)
                except (json.JSONDecodeError, TypeError):
                    _logger.warning(f"Invalid custom domain: {self.custom_domain}")
        
        return self.env['hr.employee'].search(domain)

    def _process_active_inactive_assignments(self, employees):
        """Process active/inactive assignments"""
        success_count = 0
        error_count = 0
        warning_count = 0
        
        for employee in employees:
            try:
                if employee.active and self.active_stage_id:
                    self._assign_stage_to_employee(employee, self.active_stage_id, 'Active employee assignment')
                    success_count += 1
                elif not employee.active and self.inactive_stage_id:
                    self._assign_stage_to_employee(employee, self.inactive_stage_id, 'Inactive employee assignment')
                    success_count += 1
                else:
                    warning_count += 1
            except Exception as e:
                error_count += 1
                _logger.error(f"Error processing employee {employee.name}: {str(e)}")
        
        return success_count, error_count, warning_count

    def _process_employment_type_assignments(self, employees):
        """Process employment type assignments"""
        success_count = 0
        error_count = 0
        warning_count = 0
        
        for employee in employees:
            try:
                # Find matching employment type mapping
                mapping = self.employment_type_mapping_ids.filtered(
                    lambda m: m.employment_type == getattr(employee, 'employment_type', 'full_time')
                )
                
                if mapping and mapping.stage_id:
                    self._assign_stage_to_employee(employee, mapping.stage_id, mapping.reason)
                    success_count += 1
                else:
                    warning_count += 1
            except Exception as e:
                error_count += 1
                _logger.error(f"Error processing employee {employee.name}: {str(e)}")
        
        return success_count, error_count, warning_count

    def _process_notice_period_assignments(self, employees):
        """Process notice period assignments"""
        success_count = 0
        error_count = 0
        warning_count = 0
        
        for employee in employees:
            try:
                if self._is_employee_in_notice_period(employee) and self.notice_period_stage_id:
                    self._assign_stage_to_employee(employee, self.notice_period_stage_id, 'Notice period assignment')
                    success_count += 1
                else:
                    warning_count += 1
            except Exception as e:
                error_count += 1
                _logger.error(f"Error processing employee {employee.name}: {str(e)}")
        
        return success_count, error_count, warning_count

    def _process_custom_assignments(self, employees):
        """Process custom criteria assignments"""
        success_count = 0
        error_count = 0
        warning_count = 0
        
        for employee in employees:
            try:
                if self.custom_stage_id:
                    self._assign_stage_to_employee(employee, self.custom_stage_id, 'Custom criteria assignment')
                    success_count += 1
                else:
                    warning_count += 1
            except Exception as e:
                error_count += 1
                _logger.error(f"Error processing employee {employee.name}: {str(e)}")
        
        return success_count, error_count, warning_count

    def _is_employee_in_notice_period(self, employee):
        """Check if employee is in notice period"""
        if not employee.create_date:
            return False
        
        notice_date = date.today() - timedelta(days=self.notice_period_days)
        return employee.create_date.date() <= notice_date

    def action_cancel(self):
        """Cancel the wizard"""
        return {'type': 'ir.actions.act_window_close'}


class HrEmploymentTypeMapping(models.TransientModel):
    _name = 'hr.employment.type.mapping'
    _description = 'Employment Type Stage Mapping'

    wizard_id = fields.Many2one(
        'hr.employment.status.assignment',
        string='Wizard',
        required=True,
        ondelete='cascade'
    )
    
    employment_type = fields.Selection(
        EMPLOYMENT_TYPES,
        string='Employment Type', 
        required=True
    )
    
    stage_id = fields.Many2one(
        'hr.employment.stage',
        string='Stage',
        required=True,
        help='Stage to assign to employees with this employment type'
    )
    
    reason = fields.Text(
        string='Reason',
        required=True,
        help='Reason for this stage assignment'
    )
    
    employee_count = fields.Integer(
        string='Employee Count',
        compute='_compute_employee_count',
        store=False
    )

    @api.depends('employment_type')
    def _compute_employee_count(self):
        """Compute number of employees with this employment type"""
        for record in self:
            if record.employment_type:
                # Note: This assumes employment_type is a field on hr.employee
                # You may need to adjust based on your actual field structure
                count = self.env['hr.employee'].search_count([
                    ('employment_type', '=', record.employment_type)
                ])
                record.employee_count = count
            else:
                record.employee_count = 0
