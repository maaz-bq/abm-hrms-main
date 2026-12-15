# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, date
import logging
from ..constants import AUDIT_TYPES

_logger = logging.getLogger(__name__)


class HrEmploymentDataAudit(models.TransientModel):
    _name = 'hr.employment.data.audit'
    _description = 'Employment Data Audit Wizard'

    audit_type = fields.Selection(
        AUDIT_TYPES,
        string='Audit Type', 
        required=True
    )
    
    company_ids = fields.Many2many(
        'res.company', 
        string='Companies',
        help='Select companies to audit (leave empty for all)'
    )
    
    # Audit results
    audit_results = fields.Text(string='Audit Results', readonly=True)
    issues_found = fields.Integer(string='Issues Found', readonly=True)
    recommendations = fields.Text(string='Recommendations', readonly=True)
    
    # Detailed findings
    missing_stage_employees = fields.Text(string='Employees Missing Stages', readonly=True)
    invalid_dates = fields.Text(string='Invalid Dates', readonly=True)
    constraint_violations = fields.Text(string='Constraint Violations', readonly=True)
    data_inconsistencies = fields.Text(string='Data Inconsistencies', readonly=True)

    def action_run_audit(self):
        """Run the selected audit"""
        self.ensure_one()
        
        if self.audit_type == 'comprehensive':
            self._run_comprehensive_audit()
        elif self.audit_type == 'missing_stages':
            self._run_missing_stages_audit()
        elif self.audit_type == 'data_integrity':
            self._run_data_integrity_audit()
        elif self.audit_type == 'compliance':
            self._run_compliance_audit()
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Audit Completed'),
                'message': _('Audit completed. Found %s issues.') % self.issues_found,
                'type': 'success' if self.issues_found == 0 else 'warning',
                'sticky': True,
            }
        }

    def _run_comprehensive_audit(self):
        """Run comprehensive audit"""
        results = []
        issues = 0
        
        # Get all employees
        domain = []
        if self.company_ids:
            domain.append(('company_id', 'in', self.company_ids.ids))
        
        employees = self.env['hr.employee'].search(domain)
        
        # Check for missing stages
        missing_stage_employees = employees.filtered(lambda emp: not emp.employment_stage_id)
        if missing_stage_employees:
            issues += len(missing_stage_employees)
            results.append(f"Missing Stages: {len(missing_stage_employees)} employees")
            self.missing_stage_employees = '\n'.join([
                f"• {emp.name} ({emp.company_id.name})" 
                for emp in missing_stage_employees
            ])
        
        # Check data integrity
        integrity_issues = self._check_data_integrity(employees)
        if integrity_issues:
            issues += len(integrity_issues)
            results.append(f"Data Integrity Issues: {len(integrity_issues)} found")
            self.data_inconsistencies = '\n'.join(integrity_issues)
        
        # Check stage configuration
        stage_issues = self._check_stage_configuration()
        if stage_issues:
            issues += len(stage_issues)
            results.append(f"Stage Configuration Issues: {len(stage_issues)} found")
        
        # Generate recommendations
        recommendations = []
        if missing_stage_employees:
            recommendations.append("• Assign employment stages to employees without stages")
        if integrity_issues:
            recommendations.append("• Fix data integrity issues identified in the audit")
        if stage_issues:
            recommendations.append("• Review and fix stage configuration issues")
        
        self.write({
            'audit_results': '\n'.join(results),
            'issues_found': issues,
            'recommendations': '\n'.join(recommendations) if recommendations else 'No issues found.'
        })

    def _run_missing_stages_audit(self):
        """Run missing stages audit"""
        domain = [('employment_stage_id', '=', False)]
        if self.company_ids:
            domain.append(('company_id', 'in', self.company_ids.ids))
        
        employees = self.env['hr.employee'].search(domain)
        
        self.write({
            'audit_results': f"Found {len(employees)} employees without employment stages",
            'issues_found': len(employees),
            'missing_stage_employees': '\n'.join([
                f"• {emp.name} ({emp.company_id.name})" 
                for emp in employees
            ]),
            'recommendations': "• Use bulk assignment tools to assign stages to these employees"
        })

    def _run_data_integrity_audit(self):
        """Run data integrity audit"""
        domain = []
        if self.company_ids:
            domain.append(('company_id', 'in', self.company_ids.ids))
        
        employees = self.env['hr.employee'].search(domain)
        integrity_issues = self._check_data_integrity(employees)
        
        self.write({
            'audit_results': f"Found {len(integrity_issues)} data integrity issues",
            'issues_found': len(integrity_issues),
            'data_inconsistencies': '\n'.join(integrity_issues),
            'recommendations': "• Review and fix the data integrity issues identified"
        })

    def _run_compliance_audit(self):
        """Run compliance audit"""
        results = []
        issues = 0
        
        # Check for employees without initial employment dates
        domain = [('initial_employment_date', '=', False)]
        if self.company_ids:
            domain.append(('company_id', 'in', self.company_ids.ids))
        
        employees_no_initial_date = self.env['hr.employee'].search(domain)
        if employees_no_initial_date:
            issues += len(employees_no_initial_date)
            results.append(f"Missing Initial Employment Dates: {len(employees_no_initial_date)} employees")
        
        # Check for employees without employment history
        domain = []
        if self.company_ids:
            domain.append(('company_id', 'in', self.company_ids.ids))
        
        all_employees = self.env['hr.employee'].search(domain)
        employees_no_history = []
        
        for emp in all_employees:
            history_count = self.env['hr.employment.stage.history'].search_count([
                ('employee_id', '=', emp.id)
            ])
            if history_count == 0:
                employees_no_history.append(emp)
        
        if employees_no_history:
            issues += len(employees_no_history)
            results.append(f"Missing Employment History: {len(employees_no_history)} employees")
        
        # Generate recommendations
        recommendations = []
        if employees_no_initial_date:
            recommendations.append("• Set initial employment dates for employees")
        if employees_no_history:
            recommendations.append("• Create employment history records for employees")
        
        self.write({
            'audit_results': '\n'.join(results),
            'issues_found': issues,
            'recommendations': '\n'.join(recommendations) if recommendations else 'No compliance issues found.'
        })

    def _check_data_integrity(self, employees):
        """Check data integrity for employees"""
        issues = []
        
        for employee in employees:
            # Check for invalid dates
            if employee.initial_employment_date and employee.initial_employment_date > date.today():
                issues.append(f"{employee.name}: Initial employment date is in the future")
            
            if employee.employment_stage_change_date and employee.employment_stage_change_date > date.today():
                issues.append(f"{employee.name}: Stage change date is in the future")
            
            # Check for missing required data
            if employee.employment_stage_id and not employee.employment_stage_change_date:
                issues.append(f"{employee.name}: Has employment stage but no stage change date")
            
            # Check stage company compatibility
            if employee.employment_stage_id and employee.company_id:
                stage_companies = employee.employment_stage_id.company_ids
                if stage_companies and employee.company_id not in stage_companies:
                    issues.append(f"{employee.name}: Stage not compatible with company")
        
        return issues

    def _check_stage_configuration(self):
        """Check stage configuration issues"""
        issues = []
        
        # Check for stages without companies
        stages_no_company = self.env['hr.employment.stage'].search([
            ('company_ids', '=', False),
            ('active', '=', True)
        ])
        if stages_no_company:
            issues.append(f"Found {len(stages_no_company)} active stages without company assignment")
        
        # Check for multiple starting stages per company
        companies = self.env['res.company'].search([])
        for company in companies:
            starting_stages = self.env['hr.employment.stage'].search([
                ('company_ids', 'in', company.id),
                ('is_starting_stage', '=', True),
                ('active', '=', True)
            ])
            if len(starting_stages) > 1:
                issues.append(f"Company {company.name} has multiple starting stages")
        
        return issues

    def action_export_audit_report(self):
        """Export audit report to CSV"""
        self.ensure_one()
        
        if not self.audit_results:
            raise UserError(_('Please run an audit first.'))
        
        # Create CSV content
        csv_content = f"Audit Type,{self.audit_type}\n"
        csv_content += f"Companies,{', '.join(self.company_ids.mapped('name')) if self.company_ids else 'All'}\n"
        csv_content += f"Issues Found,{self.issues_found}\n\n"
        csv_content += f"Audit Results:\n{self.audit_results}\n\n"
        csv_content += f"Recommendations:\n{self.recommendations}\n"
        
        if self.missing_stage_employees:
            csv_content += f"\nMissing Stage Employees:\n{self.missing_stage_employees}\n"
        
        if self.data_inconsistencies:
            csv_content += f"\nData Inconsistencies:\n{self.data_inconsistencies}\n"
        
        # Return file download action
        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content?model=hr.employment.data.audit&id={self.id}&field=audit_results&filename_field=audit_results&download=true',
            'target': 'new',
        }

    def action_cancel(self):
        """Cancel the wizard"""
        return {'type': 'ir.actions.act_window_close'}
