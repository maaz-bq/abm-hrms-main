# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, date
import logging
from ..constants import EFFECTIVE_DATE_TYPES

_logger = logging.getLogger(__name__)


class HrEmploymentDepartmentAssignment(models.TransientModel):
    _name = 'hr.employment.department.assignment'
    _description = 'Department-Based Stage Assignment Wizard'
    _inherit = ['hr.employment.wizard.mixin']

    department_ids = fields.Many2many(
        'hr.department', 
        string='Departments', 
        required=True,
        help='Select departments for stage assignment'
    )
    
    stage_mapping_ids = fields.One2many(
        'hr.employment.department.stage.mapping',
        'wizard_id',
        string='Stage Mappings',
        help='Define stage assignments for each department'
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

    @api.onchange('department_ids')
    def _onchange_department_ids(self):
        """Create stage mappings for selected departments"""
        if self.department_ids:
            # Clear existing mappings
            self.stage_mapping_ids = [(5, 0, 0)]
            
            # Create new mappings for each department
            for department in self.department_ids:
                self.env['hr.employment.department.stage.mapping'].create({
                    'wizard_id': self.id,
                    'department_id': department.id,
                    'effective_date': self._get_effective_date_for_department(department),
                    'reason': f'Department-based assignment for {department.name}',
                })

    def _get_effective_date_for_department(self, department):
        """Get effective date for department assignment"""
        if self.effective_date_type == 'today':
            return date.today()
        elif self.effective_date_type == 'initial_date':
            # Use the earliest initial employment date in the department
            employees = self.env['hr.employee'].search([
                ('department_id', '=', department.id)
            ])
            if employees:
                initial_dates = employees.mapped('initial_employment_date')
                valid_dates = [d for d in initial_dates if d]
                return min(valid_dates) if valid_dates else date.today()
            return date.today()
        elif self.effective_date_type == 'hire_date':
            # Use the earliest hire date in the department
            employees = self.env['hr.employee'].search([
                ('department_id', '=', department.id)
            ])
            if employees:
                hire_dates = [emp.create_date.date() for emp in employees if emp.create_date]
                return min(hire_dates) if hire_dates else date.today()
            return date.today()
        elif self.effective_date_type == 'custom':
            return self.custom_effective_date or date.today()
        return date.today()

    def action_preview_assignments(self):
        """Preview assignments before processing"""
        self.ensure_one()
        
        if not self.stage_mapping_ids:
            raise UserError(_('Please configure stage mappings for departments.'))
        
        # Get all employees in selected departments
        employees = self.env['hr.employee'].search([
            ('department_id', 'in', self.department_ids.ids)
        ])
        
        return {
            'name': _('Preview Assignments'),
            'type': 'ir.actions.act_window',
            'res_model': 'hr.employee',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', employees.ids)],
        }

    def action_confirm_assignments(self):
        """Confirm and process department-based assignments"""
        self.ensure_one()
        
        if not self.stage_mapping_ids:
            raise UserError(_('Please configure stage mappings for departments.'))
        
        if not self.change_reason:
            raise UserError(_('Please provide a reason for the assignments.'))
        
        success_count = 0
        error_count = 0
        warning_count = 0
        results = []
        
        for mapping in self.stage_mapping_ids:
            if not mapping.stage_id:
                warning_count += 1
                results.append(f"Department {mapping.department_id.name}: No stage assigned")
                continue
            
            # Get employees in this department
            employees = self.env['hr.employee'].search([
                ('department_id', '=', mapping.department_id.id)
            ])
            
            for employee in employees:
                try:
                    # Check if employee already has employment history
                    existing_history = self.env['hr.employment.stage.history'].search([
                        ('employee_id', '=', employee.id)
                    ], limit=1)
                    
                    if existing_history and not self.update_existing:
                        warning_count += 1
                        results.append(f"{employee.name}: Already has employment history - skipped")
                        continue
                    
                    # Assign stage to employee
                    self._assign_stage_to_employee(employee, mapping.stage_id, mapping.reason)
                    success_count += 1
                    
                except Exception as e:
                    error_count += 1
                    results.append(f"{employee.name}: {str(e)}")
                    _logger.error(f"Error processing employee {employee.name}: {str(e)}")
        
        # Update results
        self.write({
            'success_count': success_count,
            'error_count': error_count,
            'warning_count': warning_count,
            'assignment_results': '\n'.join(results) if results else f'Success: {success_count}, Errors: {error_count}, Warnings: {warning_count}'
        })
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Assignment Results'),
                'message': _('Processed %s employees: %s success, %s errors, %s warnings') % 
                          (success_count + error_count + warning_count, success_count, error_count, warning_count),
                'type': 'success' if error_count == 0 else 'warning',
                'sticky': True,
            }
        }

    def action_cancel(self):
        """Cancel the wizard"""
        return {'type': 'ir.actions.act_window_close'}


class HrEmploymentDepartmentStageMapping(models.TransientModel):
    _name = 'hr.employment.department.stage.mapping'
    _description = 'Department Stage Mapping'

    wizard_id = fields.Many2one(
        'hr.employment.department.assignment',
        string='Wizard',
        required=True,
        ondelete='cascade'
    )
    
    department_id = fields.Many2one(
        'hr.department', 
        string='Department', 
        required=True,
        help='Department for this mapping'
    )
    
    stage_id = fields.Many2one(
        'hr.employment.stage', 
        string='Stage', 
        required=True,
        help='Stage to assign to employees in this department'
    )
    
    effective_date = fields.Date(
        string='Effective Date',
        default=fields.Date.today,
        help='Effective date for this department assignment'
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

    @api.depends('department_id')
    def _compute_employee_count(self):
        """Compute number of employees in this department"""
        for record in self:
            if record.department_id:
                count = self.env['hr.employee'].search_count([
                    ('department_id', '=', record.department_id.id)
                ])
                record.employee_count = count
            else:
                record.employee_count = 0

    @api.constrains('stage_id', 'department_id')
    def _check_stage_company_compatibility(self):
        """Ensure stage is compatible with department's company"""
        for record in self:
            if record.stage_id and record.department_id:
                stage_companies = record.stage_id.company_ids
                department_company = record.department_id.company_id
                
                if stage_companies and department_company not in stage_companies:
                    raise ValidationError(
                        _('Stage "%s" is not compatible with department "%s" from company "%s"') %
                        (record.stage_id.name, record.department_id.name, department_company.name)
                    )
