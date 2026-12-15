# -*- coding: utf-8 -*-

"""
Utility functions for HR Employment Stages module
"""

from odoo import _
from odoo.exceptions import ValidationError
from datetime import date, datetime
import logging

_logger = logging.getLogger(__name__)


def validate_effective_date(effective_date, effective_date_type):
    """Validate effective date based on type (past dates are allowed based on local practice)"""
    # Past dates are allowed based on local practice
    return True


def get_effective_date_for_employee(employee, effective_date_type, custom_date=None):
    """Get effective date for employee based on type"""
    if effective_date_type == 'today':
        return date.today()
    elif effective_date_type == 'initial_date':
        return employee.initial_employment_date or date.today()
    elif effective_date_type == 'hire_date':
        return employee.create_date.date() if employee.create_date else date.today()
    elif effective_date_type == 'custom':
        return custom_date or date.today()
    return date.today()


def validate_stage_company_compatibility(stage, employee_companies):
    """Validate stage company compatibility"""
    if not stage.company_ids:
        return True  # Stage is available for all companies
    
    stage_companies = stage.company_ids
    incompatible_companies = set(employee_companies) - set(stage_companies)
    
    if incompatible_companies:
        raise ValidationError(
            _('Stage "%s" is not compatible with companies: %s') %
            (stage.name, ', '.join([c.name for c in incompatible_companies]))
        )
    return True


def format_employee_summary(employees):
    """Format employee summary for display"""
    if not employees:
        return ''
    
    summary_lines = []
    for employee in employees:
        status_info = f"• {employee.name} ({employee.company_id.name})"
        
        if employee.employment_stage_id:
            status_info += f" - Current Stage: {employee.employment_stage_id.name}"
        else:
            status_info += " - No Stage Assigned"
        
        if employee.initial_employment_date:
            status_info += f" - Initial Date: {employee.initial_employment_date}"
        
        if hasattr(employee, 'employment_history_count') and employee.employment_history_count > 0:
            status_info += f" - History Records: {employee.employment_history_count}"
        
        summary_lines.append(status_info)
    
    return '\n'.join(summary_lines)


def create_notification(title, message, notification_type='info', sticky=False):
    """Create a notification action"""
    return {
        'type': 'ir.actions.client',
        'tag': 'display_notification',
        'params': {
            'title': title,
            'message': message,
            'type': notification_type,
            'sticky': sticky,
        }
    }


def log_operation_result(operation_name, success_count, error_count, warning_count=0):
    """Log operation results"""
    _logger.info(
        f"{operation_name} completed: {success_count} success, "
        f"{error_count} errors, {warning_count} warnings"
    )


def safe_json_loads(json_string, default=None):
    """Safely load JSON string with default fallback"""
    try:
        import json
        return json.loads(json_string)
    except (json.JSONDecodeError, TypeError):
        _logger.warning(f"Invalid JSON string: {json_string}")
        return default or {}


def format_duration(start_date, end_date=None):
    """Format duration between two dates"""
    if not start_date:
        return "Not started"
    
    end_date = end_date or datetime.now()
    duration = end_date - start_date
    
    days = duration.days
    hours, remainder = divmod(duration.seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    
    if days > 0:
        return f"{days}d {hours}h {minutes}m"
    elif hours > 0:
        return f"{hours}h {minutes}m"
    else:
        return f"{minutes}m {seconds}s"


def get_company_statistics(company, env):
    """Get statistics for a company"""
    # Get employees for this company
    company_employees = env['hr.employee'].search([
        ('company_id', '=', company.id)
    ])
    
    # Get migrated employees for this company
    migrated_company_employees = company_employees.filtered(
        lambda emp: env['hr.employment.stage.history'].search_count([
            ('employee_id', '=', emp.id)
        ]) > 0
    )
    
    migration_percentage = 0
    if len(company_employees) > 0:
        migration_percentage = (len(migrated_company_employees) / len(company_employees)) * 100
    
    return {
        'total_employees': len(company_employees),
        'migrated_employees': len(migrated_company_employees),
        'pending_employees': len(company_employees) - len(migrated_company_employees),
        'migration_percentage': migration_percentage,
    }
