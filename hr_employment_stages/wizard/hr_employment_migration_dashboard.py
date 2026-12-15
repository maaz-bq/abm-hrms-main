# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, date, timedelta
import logging
import json
from ..constants import MIGRATION_STATUS

_logger = logging.getLogger(__name__)


class HrEmploymentMigrationDashboard(models.TransientModel):
    _name = 'hr.employment.migration.dashboard'
    _description = 'Employment Migration Dashboard'

    # Migration status
    migration_status = fields.Selection(
        MIGRATION_STATUS,
        string='Migration Status', 
        default='not_started'
    )
    
    # Statistics
    total_employees = fields.Integer(string='Total Employees', compute='_compute_migration_statistics')
    migrated_employees = fields.Integer(string='Migrated Employees', compute='_compute_migration_statistics')
    pending_employees = fields.Integer(string='Pending Employees', compute='_compute_migration_statistics')
    error_count = fields.Integer(string='Error Count', compute='_compute_migration_statistics')
    
    # Progress tracking
    progress_percentage = fields.Float(string='Progress %', compute='_compute_progress')
    estimated_completion = fields.Datetime(string='Estimated Completion', compute='_compute_estimated_completion')
    
    # Migration details
    migration_start_date = fields.Datetime(string='Migration Start Date')
    migration_end_date = fields.Datetime(string='Migration End Date')
    migration_duration = fields.Char(string='Migration Duration', compute='_compute_migration_duration')
    
    # Company statistics
    company_stats_ids = fields.One2many(
        'hr.employment.migration.company.stat',
        'dashboard_id',
        string='Company Statistics',
        compute='_compute_company_statistics'
    )
    
    # Recent activities
    recent_activities = fields.Text(string='Recent Activities', compute='_compute_recent_activities')
    
    # Migration configuration
    migration_config = fields.Text(string='Migration Configuration', help='JSON configuration for migration')
    
    # Error summary
    error_summary = fields.Text(string='Error Summary', compute='_compute_error_summary')

    @api.depends('migrated_employees', 'total_employees')
    def _compute_progress(self):
        """Compute progress percentage"""
        for record in self:
            if record.total_employees > 0:
                record.progress_percentage = (record.migrated_employees / record.total_employees) * 100
            else:
                record.progress_percentage = 0.0

    @api.depends('migration_start_date', 'progress_percentage')
    def _compute_estimated_completion(self):
        """Compute estimated completion time"""
        for record in self:
            if record.migration_start_date and record.progress_percentage > 0:
                # Calculate estimated completion based on current progress
                elapsed_time = fields.Datetime.now() - record.migration_start_date
                if record.progress_percentage < 100:
                    estimated_total_time = elapsed_time / (record.progress_percentage / 100)
                    remaining_time = estimated_total_time - elapsed_time
                    record.estimated_completion = fields.Datetime.now() + remaining_time
                else:
                    record.estimated_completion = record.migration_end_date or fields.Datetime.now()
            else:
                record.estimated_completion = False

    @api.depends('migration_start_date', 'migration_end_date')
    def _compute_migration_duration(self):
        """Compute migration duration"""
        for record in self:
            if record.migration_start_date:
                end_date = record.migration_end_date or fields.Datetime.now()
                duration = end_date - record.migration_start_date
                
                days = duration.days
                hours, remainder = divmod(duration.seconds, 3600)
                minutes, seconds = divmod(remainder, 60)
                
                if days > 0:
                    record.migration_duration = f"{days}d {hours}h {minutes}m"
                elif hours > 0:
                    record.migration_duration = f"{hours}h {minutes}m"
                else:
                    record.migration_duration = f"{minutes}m {seconds}s"
            else:
                record.migration_duration = "Not started"

    @api.depends()
    def _compute_migration_statistics(self):
        """Compute migration statistics"""
        for record in self:
            # Get all employees
            all_employees = self.env['hr.employee'].search([])
            record.total_employees = len(all_employees)
            
            # Get migrated employees (those with employment history)
            migrated_employees = all_employees.filtered(
                lambda emp: self.env['hr.employment.stage.history'].search_count([
                    ('employee_id', '=', emp.id)
                ]) > 0
            )
            record.migrated_employees = len(migrated_employees)
            record.pending_employees = record.total_employees - record.migrated_employees
            
            # Get error count from error manager
            error_count = self.env['hr.employment.error.log'].search_count([
                ('status', '=', 'unresolved')
            ])
            record.error_count = error_count

    @api.depends()
    def _compute_company_statistics(self):
        """Compute company statistics"""
        for record in self:
            company_stats = []
            companies = self.env['res.company'].search([])
            
            for company in companies:
                # Get employees for this company
                company_employees = self.env['hr.employee'].search([
                    ('company_id', '=', company.id)
                ])
                
                # Get migrated employees for this company
                migrated_company_employees = company_employees.filtered(
                    lambda emp: self.env['hr.employment.stage.history'].search_count([
                        ('employee_id', '=', emp.id)
                    ]) > 0
                )
                
                migration_percentage = 0
                if len(company_employees) > 0:
                    migration_percentage = (len(migrated_company_employees) / len(company_employees)) * 100
                
                company_stats.append((0, 0, {
                    'company_id': company.id,
                    'total_employees': len(company_employees),
                    'migrated_employees': len(migrated_company_employees),
                    'pending_employees': len(company_employees) - len(migrated_company_employees),
                    'migration_percentage': migration_percentage,
                }))
            
            record.company_stats_ids = company_stats

    @api.depends()
    def _compute_recent_activities(self):
        """Compute recent activities"""
        for record in self:
            activities = []
            
            # Get recent employment history changes
            recent_history = self.env['hr.employment.stage.history'].search([
                ('create_date', '>=', fields.Datetime.now() - timedelta(days=7))
            ], order='create_date desc', limit=10)
            
            for history in recent_history:
                activities.append(
                    f"• {history.create_date.strftime('%Y-%m-%d %H:%M')} - "
                    f"{history.employee_id.name} assigned to {history.employment_stage_id.name}"
                )
            
            record.recent_activities = '\n'.join(activities) if activities else 'No recent activities'

    @api.depends()
    def _compute_error_summary(self):
        """Compute error summary"""
        for record in self:
            errors = self.env['hr.employment.error.log'].search([
                ('status', '=', 'unresolved')
            ])
            
            if not errors:
                record.error_summary = 'No errors'
                return
            
            error_summary = []
            for error_type in ['validation', 'constraint', 'permission', 'data', 'system']:
                count = len(errors.filtered(lambda e: e.error_type == error_type))
                if count > 0:
                    error_summary.append(f"{error_type.title()}: {count}")
            
            record.error_summary = ', '.join(error_summary) if error_summary else 'No errors'

    def action_start_migration(self):
        """Start migration process"""
        self.ensure_one()
        
        if self.migration_status != 'not_started':
            raise UserError(_('Migration can only be started from "Not Started" status.'))
        
        self.write({
            'migration_status': 'in_progress',
            'migration_start_date': fields.Datetime.now(),
        })
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Migration Started'),
                'message': _('Migration process has been started.'),
                'type': 'success',
            }
        }

    def action_pause_migration(self):
        """Pause migration process"""
        self.ensure_one()
        
        if self.migration_status != 'in_progress':
            raise UserError(_('Migration can only be paused when in progress.'))
        
        self.write({
            'migration_status': 'paused',
        })
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Migration Paused'),
                'message': _('Migration process has been paused.'),
                'type': 'info',
            }
        }

    def action_resume_migration(self):
        """Resume migration process"""
        self.ensure_one()
        
        if self.migration_status != 'paused':
            raise UserError(_('Migration can only be resumed when paused.'))
        
        self.write({
            'migration_status': 'in_progress',
        })
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Migration Resumed'),
                'message': _('Migration process has been resumed.'),
                'type': 'success',
            }
        }

    def action_complete_migration(self):
        """Complete migration process"""
        self.ensure_one()
        
        if self.migration_status not in ['in_progress', 'paused']:
            raise UserError(_('Migration can only be completed when in progress or paused.'))
        
        self.write({
            'migration_status': 'completed',
            'migration_end_date': fields.Datetime.now(),
        })
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Migration Completed'),
                'message': _('Migration process has been completed.'),
                'type': 'success',
            }
        }

    def action_view_pending_employees(self):
        """View pending employees"""
        self.ensure_one()
        
        # Get employees without employment history
        pending_employees = self.env['hr.employee'].search([
            ('id', 'not in', self.env['hr.employment.stage.history'].search([]).mapped('employee_id.id'))
        ])
        
        return {
            'name': _('Pending Employees'),
            'type': 'ir.actions.act_window',
            'res_model': 'hr.employee',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', pending_employees.ids)],
        }

    def action_view_migrated_employees(self):
        """View migrated employees"""
        self.ensure_one()
        
        # Get employees with employment history
        migrated_employees = self.env['hr.employee'].search([
            ('id', 'in', self.env['hr.employment.stage.history'].search([]).mapped('employee_id.id'))
        ])
        
        return {
            'name': _('Migrated Employees'),
            'type': 'ir.actions.act_window',
            'res_model': 'hr.employee',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', migrated_employees.ids)],
        }

    def action_export_migration_report(self):
        """Export migration report"""
        self.ensure_one()
        
        # Create migration report data
        report_data = {
            'migration_status': self.migration_status,
            'total_employees': self.total_employees,
            'migrated_employees': self.migrated_employees,
            'pending_employees': self.pending_employees,
            'error_count': self.error_count,
            'progress_percentage': self.progress_percentage,
            'migration_start_date': self.migration_start_date.isoformat() if self.migration_start_date else None,
            'migration_end_date': self.migration_end_date.isoformat() if self.migration_end_date else None,
            'migration_duration': self.migration_duration,
        }
        
        # Add company statistics
        company_stats = []
        for stat in self.company_stats_ids:
            company_stats.append({
                'company_name': stat.company_id.name,
                'total_employees': stat.total_employees,
                'migrated_employees': stat.migrated_employees,
                'pending_employees': stat.pending_employees,
                'migration_percentage': stat.migration_percentage,
            })
        report_data['company_statistics'] = company_stats
        
        # Return file download action
        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content?model=hr.employment.migration.dashboard&id={self.id}&field=migration_config&filename_field=migration_config&download=true',
            'target': 'new',
        }

    def action_refresh_dashboard(self):
        """Refresh dashboard data"""
        self.ensure_one()
        
        # Trigger recomputation of all computed fields
        self._compute_migration_statistics()
        self._compute_company_statistics()
        self._compute_recent_activities()
        self._compute_error_summary()
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Dashboard Refreshed'),
                'message': _('Dashboard data has been refreshed.'),
                'type': 'success',
            }
        }


class HrEmploymentMigrationCompanyStat(models.TransientModel):
    _name = 'hr.employment.migration.company.stat'
    _description = 'Migration Company Statistics'

    dashboard_id = fields.Many2one(
        'hr.employment.migration.dashboard',
        string='Dashboard',
        required=True,
        ondelete='cascade'
    )
    
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True
    )
    
    total_employees = fields.Integer(string='Total Employees')
    migrated_employees = fields.Integer(string='Migrated Employees')
    pending_employees = fields.Integer(string='Pending Employees')
    migration_percentage = fields.Float(string='Migration %')

    def action_view_company_employees(self):
        """View employees for this company"""
        self.ensure_one()
        
        return {
            'name': _('Employees - %s') % self.company_id.name,
            'type': 'ir.actions.act_window',
            'res_model': 'hr.employee',
            'view_mode': 'tree,form',
            'domain': [('company_id', '=', self.company_id.id)],
        }
