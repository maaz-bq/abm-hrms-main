# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
import logging

_logger = logging.getLogger(__name__)


class HrEmploymentStage(models.Model):
    _name = 'hr.employment.stage'
    _description = 'Employment Stage'
    _order = 'sequence, id'
    _rec_name = 'name'

    name = fields.Char(string='Stage Name', required=True, translate=True)
    code = fields.Char(string='Stage Code', required=True, help='Unique code for the stage')
    sequence = fields.Integer(string='Sequence', default=10, help='Order of the stage')
    description = fields.Text(string='Description', translate=True)
    active = fields.Boolean(string='Active', default=True)
    
    # Company configuration
    company_ids = fields.Many2many(
        'res.company', 
        string='Applicable Companies',
        help='Companies where this stage is applicable'
    )
    
    # Stage configuration
    is_starting_stage = fields.Boolean(
        string='Starting Stage',
        help='Mark this as the starting stage for new employees'
    )
    is_termination_stage = fields.Boolean(
        string='Termination Stage',
        help='Mark this as a termination stage'
    )
    is_probation_stage = fields.Boolean(
        string='Probation Stage',
        help='Mark this as a probation stage'
    )
    is_permanent_stage = fields.Boolean(
        string='Permanent Stage',
        help='Mark this as a permanent employment stage'
    )
    
    # Automatic progression
    auto_progression = fields.Boolean(
        string='Auto Progression',
        help='Enable automatic progression to next stage'
    )
    progression_days = fields.Integer(
        string='Progression Days',
        help='Number of days before automatic progression',
        default=0
    )
    next_stage_id = fields.Many2one(
        'hr.employment.stage',
        string='Next Stage',
        help='Stage to progress to automatically'
    )
    
    # Color and display
    color = fields.Integer(string='Color Index')
    
    # Statistics
    employee_count = fields.Integer(
        string='Employee Count',
        compute='_compute_employee_count',
        store=False
    )

    _sql_constraints = [
        ('unique_code', 'UNIQUE(code)', 'Stage code must be unique!'),
    ]

    @api.constrains('is_starting_stage', 'company_ids')
    def _check_starting_stage_per_company(self):
        """Ensure only one starting stage per company"""
        for record in self:
            if record.is_starting_stage and record.company_ids:
                for company in record.company_ids:
                    starting_stages = self.search([
                        ('company_ids', 'in', company.id),
                        ('is_starting_stage', '=', True),
                        ('id', '!=', record.id)
                    ])
                    if starting_stages:
                        raise ValidationError(
                            _('Company %s already has a starting stage: %s') % 
                            (company.name, starting_stages[0].name)
                        )

    @api.constrains('auto_progression', 'next_stage_id')
    def _check_auto_progression(self):
        """Ensure next stage is set when auto progression is enabled"""
        for record in self:
            if record.auto_progression and not record.next_stage_id:
                raise ValidationError(
                    _('Next stage must be set when auto progression is enabled.')
                )

    def unlink(self):
        """Prevent deletion of stages that have associated employees or history"""
        for record in self:
            # Check if any employees are currently in this stage
            employee_count = self.env['hr.employee'].search_count([
                ('employment_stage_id', '=', record.id)
            ])
            
            if employee_count > 0:
                raise ValidationError(
                    _('Cannot delete stage "%s" because %s employee(s) are currently assigned to it. '
                      'Please reassign employees to another stage before deleting.') % 
                    (record.name, employee_count)
                )
            
            # Check if any employment history references this stage
            history_count = self.env['hr.employment.stage.history'].search_count([
                ('employment_stage_id', '=', record.id)
            ])
            
            if history_count > 0:
                raise ValidationError(
                    _('Cannot delete stage "%s" because it has %s employment history record(s). '
                      'Employment history records cannot be deleted for audit purposes.') % 
                    (record.name, history_count)
                )
        
        return super(HrEmploymentStage, self).unlink()

    @api.depends('company_ids')
    def _compute_employee_count(self):
        """Compute number of employees in this stage"""
        for record in self:
            if record.company_ids:
                record.employee_count = self.env['hr.employee'].search_count([
                    ('employment_stage_id', '=', record.id),
                    ('company_id', 'in', record.company_ids.ids)
                ])
            else:
                record.employee_count = 0

    def get_starting_stage_for_company(self, company):
        """Get the starting stage for a specific company"""
        return self.search([
            ('company_ids', 'in', company.id),
            ('is_starting_stage', '=', True),
            ('active', '=', True)
        ], limit=1)

    def get_next_stage(self, current_stage, company):
        """Get the next stage in sequence for a company"""
        stages = self.search([
            ('company_ids', 'in', company.id),
            ('active', '=', True)
        ], order='sequence, id')
        
        current_index = -1
        for i, stage in enumerate(stages):
            if stage.id == current_stage.id:
                current_index = i
                break
        
        if current_index >= 0 and current_index + 1 < len(stages):
            return stages[current_index + 1]
        return False

    def action_view_employees(self):
        """Action to view employees in this stage"""
        self.ensure_one()
        return {
            'name': _('Employees in %s') % self.name,
            'type': 'ir.actions.act_window',
            'res_model': 'hr.employee',
            'view_mode': 'list,form',
            'domain': [
                ('employment_stage_id', '=', self.id),
                ('company_id', 'in', self.company_ids.ids)
            ],
            'context': {'default_employment_stage_id': self.id},
        }
