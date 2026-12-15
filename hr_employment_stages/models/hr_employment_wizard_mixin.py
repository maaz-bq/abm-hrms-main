# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import date, timedelta
import logging

_logger = logging.getLogger(__name__)


class HrEmploymentWizardMixin(models.AbstractModel):
    """Base mixin for employment stage wizards with common functionality"""
    _name = 'hr.employment.wizard.mixin'
    _description = 'Employment Stage Wizard Mixin'

    # Common effective date fields
    effective_date_type = fields.Selection([
        ('today', 'Today'),
        ('initial_date', 'Initial Employment Date'),
        ('hire_date', 'Hire Date'),
        ('custom', 'Custom Date')
    ], string='Effective Date Type', default='initial_date', required=True)
    
    custom_effective_date = fields.Date(
        string='Custom Effective Date',
        help='Custom effective date for the stage change'
    )
    
    change_reason = fields.Text(
        string='Change Reason',
        required=True,
        help='Reason for the employment stage change'
    )
    
    # Common stage field
    new_stage_id = fields.Many2one(
        'hr.employment.stage',
        string='New Employment Stage',
        required=True,
        help='Select the employment stage to assign to employees'
    )
    
    # Common computed fields
    employee_count = fields.Integer(
        string='Number of Employees',
        compute='_compute_employee_count',
        store=False
    )
    
    companies = fields.Text(
        string='Companies',
        compute='_compute_companies',
        store=False
    )
    
    # Common validation methods
    @api.constrains('custom_effective_date')
    def _check_custom_effective_date(self):
        """Validate custom effective date (past dates are allowed based on local practice)"""
        # Past dates are allowed based on local practice
        pass
    
    @api.constrains('new_stage_id')
    def _check_stage_company_compatibility(self):
        """Validate stage company compatibility"""
        for record in self:
            if hasattr(record, 'employee_ids') and record.employee_ids and record.new_stage_id:
                employee_companies = record.employee_ids.mapped('company_id')
                stage_companies = record.new_stage_id.company_ids
                
                if stage_companies:
                    incompatible_employees = record.employee_ids.filtered(
                        lambda emp: emp.company_id not in stage_companies
                    )
                    if incompatible_employees:
                        raise ValidationError(
                            _('Stage "%s" is not compatible with employees from companies: %s') %
                            (record.new_stage_id.name, ', '.join(incompatible_employees.mapped('company_id.name')))
                        )
    
    def _compute_employee_count(self):
        """Compute number of employees"""
        for record in self:
            if hasattr(record, 'employee_ids'):
                record.employee_count = len(record.employee_ids)
            elif hasattr(record, 'filtered_employee_ids'):
                record.employee_count = len(record.filtered_employee_ids)
            else:
                record.employee_count = 0
    
    def _compute_companies(self):
        """Compute companies from employees"""
        for record in self:
            companies = []
            if hasattr(record, 'employee_ids') and record.employee_ids:
                companies = record.employee_ids.mapped('company_id.name')
            elif hasattr(record, 'filtered_employee_ids') and record.filtered_employee_ids:
                companies = record.filtered_employee_ids.mapped('company_id.name')
            
            record.companies = ', '.join(set(companies)) if companies else ''
    
    def _get_effective_date(self, employee):
        """Get effective date based on type"""
        if self.effective_date_type == 'today':
            return date.today()
        elif self.effective_date_type == 'initial_date':
            return employee.initial_employment_date or date.today()
        elif self.effective_date_type == 'hire_date':
            return employee.create_date.date() if employee.create_date else date.today()
        elif self.effective_date_type == 'custom':
            return self.custom_effective_date or date.today()
        return date.today()
    
    def _assign_stage_to_employee(self, employee, stage, reason=None):
        """Common method to assign stage to employee"""
        effective_date = self._get_effective_date(employee)
        reason = reason or self.change_reason
        
        # Create stage change using employment history
        self.env['hr.employment.stage.history'].create_stage_change(
            employee,
            stage,
            effective_date,
            reason,
            'bulk'
        )
        
        # Update employee record
        employee.write({
            'employment_stage_id': stage.id,
            'employment_stage_change_date': effective_date,
        })
        
        return True
