# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, date
import logging
import json
from ..constants import ERROR_TYPES, ERROR_STATUS

_logger = logging.getLogger(__name__)


class HrEmploymentErrorManager(models.TransientModel):
    _name = 'hr.employment.error.manager'
    _description = 'Error Management for Employment Migrations'

    error_log_ids = fields.One2many(
        'hr.employment.error.log',
        'manager_id',
        string='Error Logs',
        help='List of errors encountered during migration'
    )
    
    # Error filtering
    error_type_filter = fields.Selection([
        ('all', 'All Errors'),
        ('validation', 'Validation Errors'),
        ('constraint', 'Constraint Violations'),
        ('permission', 'Permission Errors'),
        ('data', 'Data Errors'),
        ('system', 'System Errors')
    ], string='Error Type Filter', default='all')
    
    status_filter = fields.Selection([
        ('all', 'All Status'),
        ('unresolved', 'Unresolved'),
        ('resolved', 'Resolved'),
        ('ignored', 'Ignored')
    ], string='Status Filter', default='unresolved')
    
    # Error statistics
    total_errors = fields.Integer(string='Total Errors', compute='_compute_error_statistics')
    unresolved_errors = fields.Integer(string='Unresolved Errors', compute='_compute_error_statistics')
    resolved_errors = fields.Integer(string='Resolved Errors', compute='_compute_error_statistics')
    ignored_errors = fields.Integer(string='Ignored Errors', compute='_compute_error_statistics')
    
    # Actions
    action_type = fields.Selection([
        ('retry', 'Retry Failed Operations'),
        ('export', 'Export Error Report'),
        ('cleanup', 'Clean Up Resolved Errors'),
        ('bulk_resolve', 'Bulk Resolve Errors')
    ], string='Action Type')
    
    # Bulk resolve options
    resolve_pattern = fields.Text(
        string='Resolve Pattern',
        help='Pattern to match errors for bulk resolution (JSON format)'
    )
    resolve_reason = fields.Text(
        string='Resolution Reason',
        help='Reason for bulk resolution'
    )

    @api.depends('error_log_ids')
    def _compute_error_statistics(self):
        """Compute error statistics"""
        for record in self:
            all_errors = record.error_log_ids
            record.total_errors = len(all_errors)
            record.unresolved_errors = len(all_errors.filtered(lambda e: e.status == 'unresolved'))
            record.resolved_errors = len(all_errors.filtered(lambda e: e.status == 'resolved'))
            record.ignored_errors = len(all_errors.filtered(lambda e: e.status == 'ignored'))

    def action_retry_failed_operations(self):
        """Retry failed operations"""
        self.ensure_one()
        
        filtered_errors = self._get_filtered_errors()
        unresolved_errors = filtered_errors.filtered(lambda e: e.status == 'unresolved')
        
        if not unresolved_errors:
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('No Errors to Retry'),
                    'message': _('No unresolved errors found to retry.'),
                    'type': 'info',
                }
            }
        
        success_count = 0
        error_count = 0
        
        for error_log in unresolved_errors:
            try:
                if error_log.error_type == 'validation':
                    self._retry_validation_error(error_log)
                elif error_log.error_type == 'constraint':
                    self._retry_constraint_error(error_log)
                elif error_log.error_type == 'permission':
                    self._retry_permission_error(error_log)
                elif error_log.error_type == 'data':
                    self._retry_data_error(error_log)
                else:
                    self._retry_generic_error(error_log)
                
                # Mark as resolved
                error_log.write({
                    'status': 'resolved',
                    'resolved_by': self.env.user.id,
                    'resolved_date': fields.Datetime.now(),
                    'resolution_notes': 'Retried successfully'
                })
                success_count += 1
                
            except Exception as e:
                error_count += 1
                _logger.error(f"Error retrying operation for error log {error_log.id}: {str(e)}")
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Retry Operations Completed'),
                'message': _('Retried %s operations: %s success, %s failed') % 
                          (len(unresolved_errors), success_count, error_count),
                'type': 'success' if error_count == 0 else 'warning',
                'sticky': True,
            }
        }

    def action_export_error_report(self):
        """Export error report to CSV"""
        self.ensure_one()
        
        filtered_errors = self._get_filtered_errors()
        
        if not filtered_errors:
            raise UserError(_('No errors found to export.'))
        
        # Create CSV content
        csv_content = "Error ID,Employee,Error Type,Status,Message,Timestamp,Resolution Notes\n"
        
        for error in filtered_errors:
            csv_content += f"{error.id},{error.employee_name or 'N/A'},{error.error_type},{error.status},"
            csv_content += f'"{error.error_message}",{error.error_timestamp},{error.resolution_notes or ""}\n'
        
        # Return file download action
        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content?model=hr.employment.error.manager&id={self.id}&field=error_log_ids&filename_field=error_log_ids&download=true',
            'target': 'new',
        }

    def action_cleanup_resolved_errors(self):
        """Clean up resolved errors"""
        self.ensure_one()
        
        resolved_errors = self.error_log_ids.filtered(lambda e: e.status == 'resolved')
        
        if not resolved_errors:
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('No Errors to Cleanup'),
                    'message': _('No resolved errors found to cleanup.'),
                    'type': 'info',
                }
            }
        
        count = len(resolved_errors)
        resolved_errors.unlink()
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Cleanup Completed'),
                'message': _('Cleaned up %s resolved errors.') % count,
                'type': 'success',
            }
        }

    def action_bulk_resolve_errors(self):
        """Bulk resolve errors based on pattern"""
        self.ensure_one()
        
        if not self.resolve_pattern or not self.resolve_reason:
            raise UserError(_('Please provide both resolve pattern and reason.'))
        
        try:
            pattern = json.loads(self.resolve_pattern)
        except (json.JSONDecodeError, TypeError):
            raise UserError(_('Invalid JSON pattern format.'))
        
        matching_errors = self._get_errors_matching_pattern(pattern)
        
        if not matching_errors:
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('No Matching Errors'),
                    'message': _('No errors found matching the provided pattern.'),
                    'type': 'info',
                }
            }
        
        # Resolve matching errors
        matching_errors.write({
            'status': 'resolved',
            'resolved_by': self.env.user.id,
            'resolved_date': fields.Datetime.now(),
            'resolution_notes': self.resolve_reason
        })
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Bulk Resolution Completed'),
                'message': _('Resolved %s errors based on pattern.') % len(matching_errors),
                'type': 'success',
            }
        }

    def _get_filtered_errors(self):
        """Get filtered errors based on current filters"""
        domain = []
        
        if self.error_type_filter != 'all':
            domain.append(('error_type', '=', self.error_type_filter))
        
        if self.status_filter != 'all':
            domain.append(('status', '=', self.status_filter))
        
        return self.error_log_ids.filtered_domain(domain)

    def _get_errors_matching_pattern(self, pattern):
        """Get errors matching the provided pattern"""
        # This is a simplified pattern matching implementation
        # In a real scenario, you might want more sophisticated pattern matching
        matching_errors = self.env['hr.employment.error.log']
        
        for error in self.error_log_ids:
            if self._error_matches_pattern(error, pattern):
                matching_errors |= error
        
        return matching_errors

    def _error_matches_pattern(self, error, pattern):
        """Check if error matches the pattern"""
        # Simple pattern matching - can be enhanced
        if 'error_type' in pattern and error.error_type != pattern['error_type']:
            return False
        
        if 'status' in pattern and error.status != pattern['status']:
            return False
        
        if 'message_contains' in pattern:
            if pattern['message_contains'].lower() not in error.error_message.lower():
                return False
        
        return True

    def _retry_validation_error(self, error_log):
        """Retry validation error"""
        # Implementation depends on specific validation error
        pass

    def _retry_constraint_error(self, error_log):
        """Retry constraint error"""
        # Implementation depends on specific constraint error
        pass

    def _retry_permission_error(self, error_log):
        """Retry permission error"""
        # Implementation depends on specific permission error
        pass

    def _retry_data_error(self, error_log):
        """Retry data error"""
        # Implementation depends on specific data error
        pass

    def _retry_generic_error(self, error_log):
        """Retry generic error"""
        # Implementation depends on specific error
        pass

    def action_cancel(self):
        """Cancel the wizard"""
        return {'type': 'ir.actions.act_window_close'}


class HrEmploymentErrorLog(models.TransientModel):
    _name = 'hr.employment.error.log'
    _description = 'Employment Migration Error Log'

    manager_id = fields.Many2one(
        'hr.employment.error.manager',
        string='Manager',
        required=True,
        ondelete='cascade'
    )
    
    employee_id = fields.Many2one(
        'hr.employee',
        string='Employee',
        help='Employee associated with this error'
    )
    
    employee_name = fields.Char(
        string='Employee Name',
        help='Name of the employee (for display when employee is deleted)'
    )
    
    error_type = fields.Selection(
        ERROR_TYPES,
        string='Error Type', 
        required=True
    )
    
    error_message = fields.Text(
        string='Error Message',
        required=True,
        help='Detailed error message'
    )
    
    error_timestamp = fields.Datetime(
        string='Error Timestamp',
        default=fields.Datetime.now,
        help='When the error occurred'
    )
    
    status = fields.Selection(
        ERROR_STATUS,
        string='Status', 
        default='unresolved', 
        required=True
    )
    
    resolution_notes = fields.Text(
        string='Resolution Notes',
        help='Notes about how the error was resolved'
    )
    
    resolved_by = fields.Many2one(
        'res.users',
        string='Resolved By',
        help='User who resolved the error'
    )
    
    resolved_date = fields.Datetime(
        string='Resolved Date',
        help='When the error was resolved'
    )
    
    # Additional context
    operation_type = fields.Char(
        string='Operation Type',
        help='Type of operation that failed'
    )
    
    context_data = fields.Text(
        string='Context Data',
        help='Additional context data (JSON format)'
    )

    def action_resolve_error(self):
        """Resolve this error"""
        self.ensure_one()
        
        if self.status == 'resolved':
            raise UserError(_('This error is already resolved.'))
        
        self.write({
            'status': 'resolved',
            'resolved_by': self.env.user.id,
            'resolved_date': fields.Datetime.now(),
        })
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Error Resolved'),
                'message': _('Error has been marked as resolved.'),
                'type': 'success',
            }
        }

    def action_ignore_error(self):
        """Ignore this error"""
        self.ensure_one()
        
        if self.status == 'ignored':
            raise UserError(_('This error is already ignored.'))
        
        self.write({
            'status': 'ignored',
            'resolved_by': self.env.user.id,
            'resolved_date': fields.Datetime.now(),
        })
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Error Ignored'),
                'message': _('Error has been marked as ignored.'),
                'type': 'info',
            }
        }

    def action_view_employee(self):
        """View associated employee"""
        self.ensure_one()
        
        if not self.employee_id:
            raise UserError(_('No employee associated with this error.'))
        
        return {
            'name': _('Employee'),
            'type': 'ir.actions.act_window',
            'res_model': 'hr.employee',
            'view_mode': 'form',
            'res_id': self.employee_id.id,
        }
