# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, date
import logging
import csv
import io
import json
from ..constants import IMPORT_TYPES

_logger = logging.getLogger(__name__)


class HrEmploymentStageDataImport(models.TransientModel):
    _name = 'hr.employment.stage.data.import'
    _description = 'Employment Stage Data Import Wizard'

    import_type = fields.Selection(
        IMPORT_TYPES,
        string='Import Type', 
        required=True
    )
    
    csv_file = fields.Binary(string='CSV File', required=True)
    csv_filename = fields.Char(string='Filename')
    
    # Mapping fields for stages
    stage_name_column = fields.Char(string='Stage Name Column')
    stage_code_column = fields.Char(string='Stage Code Column')
    stage_sequence_column = fields.Char(string='Sequence Column')
    stage_company_column = fields.Char(string='Company Column')
    
    # Mapping fields for history
    employee_id_column = fields.Char(string='Employee ID Column')
    stage_code_column = fields.Char(string='Stage Code Column')
    effective_date_column = fields.Char(string='Effective Date Column')
    change_reason_column = fields.Char(string='Change Reason Column')
    
    # Import options
    create_missing_stages = fields.Boolean(
        string='Create Missing Stages', 
        default=True,
        help='Create employment stages if they do not exist'
    )
    create_missing_employees = fields.Boolean(
        string='Create Missing Employees', 
        default=False,
        help='Create employees if they do not exist (for assignments)'
    )
    update_existing = fields.Boolean(
        string='Update Existing Records', 
        default=False,
        help='Update existing records instead of skipping them'
    )
    
    # CSV parsing options
    delimiter = fields.Char(string='Delimiter', default=',')
    quotechar = fields.Char(string='Quote Character', default='"')
    skip_header = fields.Boolean(string='Skip Header Row', default=True)
    
    # Import results
    import_results = fields.Text(string='Import Results', readonly=True)
    success_count = fields.Integer(string='Success Count', readonly=True)
    error_count = fields.Integer(string='Error Count', readonly=True)
    warning_count = fields.Integer(string='Warning Count', readonly=True)
    import_log = fields.Text(string='Import Log', readonly=True)
    
    # Sample data for preview
    sample_data = fields.Text(string='Sample Data', readonly=True)
    
    # State management
    state = fields.Selection([
        ('draft', 'Draft'),
        ('ready', 'Ready to Import'),
        ('importing', 'Importing'),
        ('done', 'Done')
    ], string='State', default='draft')

    def action_load_file(self):
        """Load and parse CSV file"""
        self.ensure_one()
        
        if not self.csv_file:
            raise UserError(_('Please select a CSV file to import.'))
        
        try:
            # Decode CSV file
            csv_data = self.csv_file.decode('utf-8')
            csv_reader = csv.DictReader(
                io.StringIO(csv_data),
                delimiter=self.delimiter,
                quotechar=self.quotechar
            )
            
            # Get sample data (first 5 rows)
            sample_rows = []
            for i, row in enumerate(csv_reader):
                if i >= 5:
                    break
                sample_rows.append(row)
            
            self.write({
                'sample_data': json.dumps(sample_rows, indent=2),
                'state': 'ready'
            })
            
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('File Loaded'),
                    'message': _('CSV file loaded successfully. Please configure column mappings.'),
                    'type': 'success',
                }
            }
            
        except Exception as e:
            raise UserError(_('Error loading CSV file: %s') % str(e))

    def action_import_data(self):
        """Import data from CSV"""
        self.ensure_one()
        
        if not self.csv_file:
            raise UserError(_('Please select a CSV file to import.'))
        
        if self.state != 'ready':
            raise UserError(_('Please load the file first.'))
        
        self.write({'state': 'importing'})
        
        try:
            # Decode CSV file
            csv_data = self.csv_file.decode('utf-8')
            csv_reader = csv.DictReader(
                io.StringIO(csv_data),
                delimiter=self.delimiter,
                quotechar=self.quotechar
            )
            
            success_count = 0
            error_count = 0
            warning_count = 0
            import_log = []
            
            if self.import_type == 'stages':
                success, error, warning, log = self._import_stages(csv_reader)
                success_count += success
                error_count += error
                warning_count += warning
                import_log.extend(log)
            elif self.import_type == 'history':
                success, error, warning, log = self._import_history(csv_reader)
                success_count += success
                error_count += error
                warning_count += warning
                import_log.extend(log)
            elif self.import_type == 'assignments':
                success, error, warning, log = self._import_assignments(csv_reader)
                success_count += success
                error_count += error
                warning_count += warning
                import_log.extend(log)
            
            self.write({
                'success_count': success_count,
                'error_count': error_count,
                'warning_count': warning_count,
                'import_log': '\n'.join(import_log),
                'state': 'done'
            })
            
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Import Completed'),
                    'message': _('Import completed: %s success, %s errors, %s warnings') % 
                              (success_count, error_count, warning_count),
                    'type': 'success' if error_count == 0 else 'warning',
                    'sticky': True,
                }
            }
            
        except Exception as e:
            self.write({'state': 'draft'})
            raise UserError(_('Error importing data: %s') % str(e))

    def _import_stages(self, csv_reader):
        """Import employment stages"""
        success_count = 0
        error_count = 0
        warning_count = 0
        import_log = []
        
        for row_num, row in enumerate(csv_reader, start=2):  # Start from 2 to account for header
            try:
                # Extract data from row
                name = row.get(self.stage_name_column, '').strip()
                code = row.get(self.stage_code_column, '').strip()
                sequence = int(row.get(self.stage_sequence_column, 10))
                company_name = row.get(self.stage_company_column, '').strip()
                
                if not name or not code:
                    warning_count += 1
                    import_log.append(f"Row {row_num}: Missing name or code - skipped")
                    continue
                
                # Find or create company
                company = self.env['res.company'].search([('name', '=', company_name)], limit=1)
                if not company and company_name:
                    if self.create_missing_stages:
                        company = self.env['res.company'].create({'name': company_name})
                        import_log.append(f"Row {row_num}: Created company {company_name}")
                    else:
                        warning_count += 1
                        import_log.append(f"Row {row_num}: Company {company_name} not found - skipped")
                        continue
                
                # Check if stage exists
                existing_stage = self.env['hr.employment.stage'].search([('code', '=', code)], limit=1)
                
                if existing_stage:
                    if self.update_existing:
                        existing_stage.write({
                            'name': name,
                            'sequence': sequence,
                            'company_ids': [(6, 0, [company.id])] if company else []
                        })
                        import_log.append(f"Row {row_num}: Updated stage {code}")
                    else:
                        warning_count += 1
                        import_log.append(f"Row {row_num}: Stage {code} already exists - skipped")
                        continue
                else:
                    # Create new stage
                    stage_vals = {
                        'name': name,
                        'code': code,
                        'sequence': sequence,
                    }
                    if company:
                        stage_vals['company_ids'] = [(6, 0, [company.id])]
                    
                    self.env['hr.employment.stage'].create(stage_vals)
                    import_log.append(f"Row {row_num}: Created stage {code}")
                
                success_count += 1
                
            except Exception as e:
                error_count += 1
                import_log.append(f"Row {row_num}: Error - {str(e)}")
                _logger.error(f"Error importing stage at row {row_num}: {str(e)}")
        
        return success_count, error_count, warning_count, import_log

    def _import_history(self, csv_reader):
        """Import employment history"""
        success_count = 0
        error_count = 0
        warning_count = 0
        import_log = []
        
        for row_num, row in enumerate(csv_reader, start=2):
            try:
                # Extract data from row
                employee_id = int(row.get(self.employee_id_column, 0))
                stage_code = row.get(self.stage_code_column, '').strip()
                effective_date = row.get(self.effective_date_column, '').strip()
                change_reason = row.get(self.change_reason_column, '').strip()
                
                if not employee_id or not stage_code or not effective_date:
                    warning_count += 1
                    import_log.append(f"Row {row_num}: Missing required data - skipped")
                    continue
                
                # Find employee
                employee = self.env['hr.employee'].browse(employee_id)
                if not employee.exists():
                    if self.create_missing_employees:
                        employee = self.env['hr.employee'].create({'name': f'Imported Employee {employee_id}'})
                        import_log.append(f"Row {row_num}: Created employee {employee_id}")
                    else:
                        warning_count += 1
                        import_log.append(f"Row {row_num}: Employee {employee_id} not found - skipped")
                        continue
                
                # Find stage
                stage = self.env['hr.employment.stage'].search([('code', '=', stage_code)], limit=1)
                if not stage:
                    if self.create_missing_stages:
                        stage = self.env['hr.employment.stage'].create({
                            'name': stage_code,
                            'code': stage_code,
                            'company_ids': [(6, 0, [employee.company_id.id])]
                        })
                        import_log.append(f"Row {row_num}: Created stage {stage_code}")
                    else:
                        warning_count += 1
                        import_log.append(f"Row {row_num}: Stage {stage_code} not found - skipped")
                        continue
                
                # Parse effective date
                try:
                    effective_date = datetime.strptime(effective_date, '%Y-%m-%d').date()
                except ValueError:
                    warning_count += 1
                    import_log.append(f"Row {row_num}: Invalid date format - skipped")
                    continue
                
                # Create history record
                self.env['hr.employment.stage.history'].create({
                    'employee_id': employee.id,
                    'employment_stage_id': stage.id,
                    'effective_date': effective_date,
                    'change_reason': change_reason or 'Imported from CSV',
                    'change_type': 'import',
                    'is_current': True,
                })
                
                success_count += 1
                import_log.append(f"Row {row_num}: Created history record")
                
            except Exception as e:
                error_count += 1
                import_log.append(f"Row {row_num}: Error - {str(e)}")
                _logger.error(f"Error importing history at row {row_num}: {str(e)}")
        
        return success_count, error_count, warning_count, import_log

    def _import_assignments(self, csv_reader):
        """Import stage assignments"""
        success_count = 0
        error_count = 0
        warning_count = 0
        import_log = []
        
        for row_num, row in enumerate(csv_reader, start=2):
            try:
                # Extract data from row
                employee_id = int(row.get(self.employee_id_column, 0))
                stage_code = row.get(self.stage_code_column, '').strip()
                effective_date = row.get(self.effective_date_column, '').strip()
                change_reason = row.get(self.change_reason_column, '').strip()
                
                if not employee_id or not stage_code or not effective_date:
                    warning_count += 1
                    import_log.append(f"Row {row_num}: Missing required data - skipped")
                    continue
                
                # Find employee
                employee = self.env['hr.employee'].browse(employee_id)
                if not employee.exists():
                    if self.create_missing_employees:
                        employee = self.env['hr.employee'].create({'name': f'Imported Employee {employee_id}'})
                        import_log.append(f"Row {row_num}: Created employee {employee_id}")
                    else:
                        warning_count += 1
                        import_log.append(f"Row {row_num}: Employee {employee_id} not found - skipped")
                        continue
                
                # Find stage
                stage = self.env['hr.employment.stage'].search([('code', '=', stage_code)], limit=1)
                if not stage:
                    if self.create_missing_stages:
                        stage = self.env['hr.employment.stage'].create({
                            'name': stage_code,
                            'code': stage_code,
                            'company_ids': [(6, 0, [employee.company_id.id])]
                        })
                        import_log.append(f"Row {row_num}: Created stage {stage_code}")
                    else:
                        warning_count += 1
                        import_log.append(f"Row {row_num}: Stage {stage_code} not found - skipped")
                        continue
                
                # Parse effective date
                try:
                    effective_date = datetime.strptime(effective_date, '%Y-%m-%d').date()
                except ValueError:
                    warning_count += 1
                    import_log.append(f"Row {row_num}: Invalid date format - skipped")
                    continue
                
                # Update employee stage
                employee.write({
                    'employment_stage_id': stage.id,
                    'employment_stage_change_date': effective_date,
                })
                
                # Create history record
                self.env['hr.employment.stage.history'].create({
                    'employee_id': employee.id,
                    'employment_stage_id': stage.id,
                    'effective_date': effective_date,
                    'change_reason': change_reason or 'Imported from CSV',
                    'change_type': 'import',
                    'is_current': True,
                })
                
                success_count += 1
                import_log.append(f"Row {row_num}: Created assignment")
                
            except Exception as e:
                error_count += 1
                import_log.append(f"Row {row_num}: Error - {str(e)}")
                _logger.error(f"Error importing assignment at row {row_num}: {str(e)}")
        
        return success_count, error_count, warning_count, import_log

    def action_download_template(self):
        """Download import template"""
        self.ensure_one()
        
        if self.import_type == 'stages':
            template_url = '/web/content/hr_employment_stages/static/templates/stages_template.csv'
        elif self.import_type == 'history':
            template_url = '/web/content/hr_employment_stages/static/templates/history_template.csv'
        elif self.import_type == 'assignments':
            template_url = '/web/content/hr_employment_stages/static/templates/assignments_template.csv'
        else:
            raise UserError(_('Invalid import type.'))
        
        return {
            'type': 'ir.actions.act_url',
            'url': template_url,
            'target': 'new',
        }

    def action_cancel(self):
        """Cancel the wizard"""
        return {'type': 'ir.actions.act_window_close'}
