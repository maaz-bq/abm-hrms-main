# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, date, timedelta
import logging

_logger = logging.getLogger(__name__)


class HrEmploymentStageHistory(models.Model):
    _name = 'hr.employment.stage.history'
    _description = 'Employment Stage History'
    _order = 'effective_date desc, id desc'
    _rec_name = 'display_name'

    # Basic fields
    employee_id = fields.Many2one(
        'hr.employee',
        string='Employee',
        required=True,
        ondelete='cascade',
        index=True
    )
    employment_stage_id = fields.Many2one(
        'hr.employment.stage',
        string='Employment Stage',
        required=True,
        ondelete='cascade'
    )
    effective_date = fields.Date(
        string='Effective Date',
        required=True,
        default=fields.Date.today,
        index=True
    )
    end_date = fields.Date(
        string='End Date',
        help='Date when this stage ended (if applicable)'
    )
    is_current = fields.Boolean(
        string='Is Current',
        default=False,
        help='Indicates if this is the current employment stage'
    )
    
    # Change details
    change_type = fields.Selection([
        ('initial', 'Initial Assignment'),
        ('manual', 'Manual Change'),
        ('automatic', 'Automatic Progression'),
        ('bulk', 'Bulk Assignment'),
        ('import', 'Data Import'),
        ('migration', 'Migration')
    ], string='Change Type', default='manual', required=True)
    
    change_reason = fields.Text(
        string='Change Reason',
        help='Reason for the employment stage change'
    )
    
    changed_by = fields.Many2one(
        'res.users',
        string='Changed By',
        default=lambda self: self.env.user,
        help='User who made the change'
    )
    
    # Computed fields
    display_name = fields.Char(
        string='Display Name',
        compute='_compute_display_name',
        store=True
    )
    
    duration_days = fields.Integer(
        string='Duration (Days)',
        compute='_compute_duration_days',
        store=True,
        help='Number of days in this stage'
    )
    
    # Constraints

    @api.depends('employee_id', 'employment_stage_id', 'effective_date')
    def _compute_display_name(self):
        """Compute display name"""
        for record in self:
            if record.employee_id and record.employment_stage_id:
                record.display_name = f"{record.employee_id.name} - {record.employment_stage_id.name} ({record.effective_date})"
            else:
                record.display_name = f"Employment Stage History #{record.id}"

    @api.depends('effective_date', 'end_date')
    def _compute_duration_days(self):
        """Compute duration in days"""
        for record in self:
            if record.effective_date:
                end_date = record.end_date or date.today()
                record.duration_days = (end_date - record.effective_date).days
            else:
                record.duration_days = 0

    @api.constrains('effective_date', 'end_date')
    def _check_dates(self):
        """Validate date constraints"""
        for record in self:
            if record.effective_date and record.end_date:
                if record.end_date < record.effective_date:
                    raise ValidationError(_('End date cannot be before effective date.'))

    @api.constrains('is_current', 'employee_id')
    def _check_current_stage(self):
        """Ensure only one current stage per employee"""
        for record in self:
            if record.is_current and record.employee_id:
                other_current = self.search([
                    ('employee_id', '=', record.employee_id.id),
                    ('is_current', '=', True),
                    ('id', '!=', record.id)
                ])
                if other_current:
                    raise ValidationError(
                        _('Employee %s already has a current stage: %s') %
                        (record.employee_id.name, other_current[0].employment_stage_id.name)
                    )

    @api.model
    def create_stage_change(self, employee, stage, effective_date, reason=None, change_type='manual'):
        """Create a new stage change for an employee"""
        if not employee or not stage:
            raise UserError(_('Employee and stage are required for stage change.'))
        
        # End any existing current stage for this employee
        existing_current = self.search([
            ('employee_id', '=', employee.id),
            ('is_current', '=', True)
        ])
        
        if existing_current:
            # End the existing current stage
            existing_current.write({
                'is_current': False,
                'end_date': effective_date
            })
        
        # Create new stage change record
        vals = {
            'employee_id': employee.id,
            'employment_stage_id': stage.id,
            'effective_date': effective_date,
            'is_current': True,
            'change_type': change_type,
            'changed_by': self.env.user.id,
            'change_reason': reason or f'Stage changed to {stage.name}',
        }
        
        return self.create(vals)

    @api.model
    def get_employee_stage_history(self, employee, limit=None):
        """Get employment stage history for an employee"""
        domain = [('employee_id', '=', employee.id)]
        return self.search(domain, limit=limit)

    @api.model
    def get_current_stage(self, employee):
        """Get current employment stage for an employee"""
        return self.search([
            ('employee_id', '=', employee.id),
            ('is_current', '=', True)
        ], limit=1)

    @api.model
    def get_stage_duration(self, employee, stage):
        """Get duration of a specific stage for an employee"""
        stage_records = self.search([
            ('employee_id', '=', employee.id),
            ('employment_stage_id', '=', stage.id)
        ])
        
        total_days = 0
        for record in stage_records:
            end_date = record.end_date or date.today()
            total_days += (end_date - record.effective_date).days
        
        return total_days

    @api.model
    def get_employees_in_stage(self, stage, date_from=None, date_to=None):
        """Get employees who were in a specific stage during a date range"""
        domain = [('employment_stage_id', '=', stage.id)]
        
        if date_from:
            domain.append(('effective_date', '<=', date_to or date.today()))
        if date_to:
            domain.append(('effective_date', '>=', date_from or date.today()))
        
        return self.search(domain).mapped('employee_id')

    @api.model
    def get_stage_progression_stats(self, date_from=None, date_to=None):
        """Get statistics about stage progressions"""
        domain = []
        if date_from:
            domain.append(('effective_date', '>=', date_from))
        if date_to:
            domain.append(('effective_date', '<=', date_to))
        
        records = self.search(domain)
        
        stats = {
            'total_changes': len(records),
            'by_type': {},
            'by_stage': {},
            'by_month': {}
        }
        
        for record in records:
            # Count by change type
            change_type = record.change_type
            stats['by_type'][change_type] = stats['by_type'].get(change_type, 0) + 1
            
            # Count by stage
            stage_name = record.employment_stage_id.name
            stats['by_stage'][stage_name] = stats['by_stage'].get(stage_name, 0) + 1
            
            # Count by month
            month_key = record.effective_date.strftime('%Y-%m')
            stats['by_month'][month_key] = stats['by_month'].get(month_key, 0) + 1
        
        return stats

    @api.model
    def cleanup_old_records(self, days_old=365):
        """Clean up old employment history records"""
        cutoff_date = date.today() - timedelta(days=days_old)
        old_records = self.search([
            ('effective_date', '<', cutoff_date),
            ('is_current', '=', False)
        ])
        
        if old_records:
            _logger.info(f'Cleaning up {len(old_records)} old employment history records')
            old_records.unlink()
        
        return len(old_records)

    @api.model
    def export_to_csv(self, domain=None, fields=None):
        """Export employment history to CSV format"""
        if not domain:
            domain = []
        if not fields:
            fields = ['employee_id', 'employment_stage_id', 'effective_date', 'change_type', 'change_reason']
        
        records = self.search(domain)
        
        csv_data = []
        for record in records:
            row = {}
            for field in fields:
                if hasattr(record, field):
                    value = getattr(record, field)
                    if hasattr(value, 'name'):
                        row[field] = value.name
                    else:
                        row[field] = str(value) if value else ''
            csv_data.append(row)
        
        return csv_data

    @api.model
    def import_from_csv(self, csv_data, mapping=None):
        """Import employment history from CSV data"""
        if not mapping:
            mapping = {
                'employee_id': 'employee_id',
                'employment_stage_id': 'employment_stage_id',
                'effective_date': 'effective_date',
                'change_type': 'change_type',
                'change_reason': 'change_reason'
            }
        
        created_records = []
        errors = []
        
        for row_data in csv_data:
            try:
                vals = {}
                for csv_field, model_field in mapping.items():
                    if csv_field in row_data:
                        vals[model_field] = row_data[csv_field]
                
                # Validate required fields
                if not vals.get('employee_id') or not vals.get('employment_stage_id'):
                    errors.append(f'Missing required fields in row: {row_data}')
                    continue
                
                # Create record
                record = self.create(vals)
                created_records.append(record)
                
            except Exception as e:
                errors.append(f'Error creating record from row {row_data}: {str(e)}')
        
        return {
            'created': created_records,
            'errors': errors,
            'total_processed': len(csv_data)
        }

    @api.model_create_multi
    def create(self, vals_list):
        """Override create to handle automatic stage assignment"""
        # Handle single value case
        if not isinstance(vals_list, list):
            vals_list = [vals_list]
        
        # Process each record
        for vals in vals_list:
            # If this is a new current stage, end any existing current stage
            if vals.get('is_current') and vals.get('employee_id'):
                existing_current = self.search([
                    ('employee_id', '=', vals['employee_id']),
                    ('is_current', '=', True)
                ])
                
                if existing_current:
                    existing_current.write({
                        'is_current': False,
                        'end_date': vals.get('effective_date', fields.Date.today())
                    })
        
        return super(HrEmploymentStageHistory, self).create(vals_list)

    def write(self, vals):
        """Override write to handle stage changes"""
        # If making a stage current, end any other current stage for the same employee
        if vals.get('is_current') and 'employee_id' not in vals:
            for record in self:
                if record.employee_id:
                    other_current = self.search([
                        ('employee_id', '=', record.employee_id.id),
                        ('is_current', '=', True),
                        ('id', '!=', record.id)
                    ])
                    
                    if other_current:
                        other_current.write({
                            'is_current': False,
                            'end_date': vals.get('effective_date', record.effective_date)
                        })
        
        return super(HrEmploymentStageHistory, self).write(vals)
