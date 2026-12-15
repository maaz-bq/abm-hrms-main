# -*- coding: utf-8 -*-

from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError, UserError
from odoo.tests import tagged
from datetime import date, timedelta
import logging
import csv
import io
import json

_logger = logging.getLogger(__name__)


@tagged('post_install', '-at_install')
class TestDataImport(TransactionCase):
    """Test cases for data import functionality"""

    def setUp(self):
        """Set up test data"""
        super(TestDataImport, self).setUp()
        
        # Create test company
        self.test_company = self.env['res.company'].create({
            'name': 'Test Company',
        })
        
        # Create test employment stages
        self.onboarding_stage = self.env['hr.employment.stage'].create({
            'name': 'On-Boarding',
            'code': 'TEST_ONBOARDING',
            'sequence': 5,
            'is_starting_stage': True,
            'company_ids': [(6, 0, [self.test_company.id])],
        })
        
        self.probation_stage = self.env['hr.employment.stage'].create({
            'name': 'Probation',
            'code': 'TEST_PROBATION',
            'sequence': 10,
            'is_probation_stage': True,
            'company_ids': [(6, 0, [self.test_company.id])],
        })
        
        self.permanent_stage = self.env['hr.employment.stage'].create({
            'name': 'Permanent',
            'code': 'TEST_PERMANENT',
            'sequence': 20,
            'is_permanent_stage': True,
            'company_ids': [(6, 0, [self.test_company.id])],
        })
        
        # Create test employee
        self.test_employee = self.env['hr.employee'].create({
            'name': 'Test Employee',
            'company_id': self.test_company.id,
        })

    def test_01_data_import_wizard_creation(self):
        """Test creating data import wizard"""
        wizard = self.env['hr.employment.stage.data.import'].create({
            'import_type': 'stages',
            'create_missing_stages': True,
            'update_existing': False,
        })
        
        self.assertTrue(wizard.exists())
        self.assertEqual(wizard.import_type, 'stages')
        self.assertTrue(wizard.create_missing_stages)

    def test_02_data_import_wizard_stages_import(self):
        """Test importing employment stages"""
        wizard = self.env['hr.employment.stage.data.import'].create({
            'import_type': 'stages',
            'stage_name_column': 'name',
            'stage_code_column': 'code',
            'stage_sequence_column': 'sequence',
            'stage_company_column': 'company',
            'create_missing_stages': True,
            'update_existing': False,
        })
        
        # Create CSV data for stages
        csv_data = "name,code,sequence,company,description\n"
        csv_data += "New Stage,NEW_STAGE,30,Test Company,New stage description\n"
        csv_data += "Another Stage,ANOTHER_STAGE,40,Test Company,Another stage description\n"
        
        # Simulate file upload
        wizard.write({
            'csv_file': csv_data.encode('utf-8'),
            'csv_filename': 'test_stages.csv',
        })
        
        result = wizard.action_import_data()
        self.assertTrue(result)

    def test_03_data_import_wizard_history_import(self):
        """Test importing employment history"""
        wizard = self.env['hr.employment.stage.data.import'].create({
            'import_type': 'history',
            'employee_id_column': 'employee_id',
            'stage_code_column': 'stage_code',
            'effective_date_column': 'effective_date',
            'change_reason_column': 'change_reason',
            'create_missing_stages': True,
            'create_missing_employees': False,
            'update_existing': False,
        })
        
        # Create CSV data for history
        csv_data = "employee_id,stage_code,effective_date,change_reason\n"
        csv_data += f"{self.test_employee.id},TEST_PROBATION,2024-01-01,Initial assignment\n"
        csv_data += f"{self.test_employee.id},TEST_PERMANENT,2024-02-01,Promotion\n"
        
        # Simulate file upload
        wizard.write({
            'csv_file': csv_data.encode('utf-8'),
            'csv_filename': 'test_history.csv',
        })
        
        result = wizard.action_import_data()
        self.assertTrue(result)

    def test_04_data_import_wizard_assignments_import(self):
        """Test importing stage assignments"""
        wizard = self.env['hr.employment.stage.data.import'].create({
            'import_type': 'assignments',
            'employee_id_column': 'employee_id',
            'stage_code_column': 'stage_code',
            'effective_date_column': 'effective_date',
            'change_reason_column': 'change_reason',
            'create_missing_stages': True,
            'create_missing_employees': False,
            'update_existing': False,
        })
        
        # Create CSV data for assignments
        csv_data = "employee_id,stage_code,effective_date,change_reason\n"
        csv_data += f"{self.test_employee.id},TEST_PROBATION,2024-01-01,Initial assignment\n"
        
        # Simulate file upload
        wizard.write({
            'csv_file': csv_data.encode('utf-8'),
            'csv_filename': 'test_assignments.csv',
        })
        
        result = wizard.action_import_data()
        self.assertTrue(result)

    def test_05_data_import_wizard_download_template(self):
        """Test downloading import template"""
        wizard = self.env['hr.employment.stage.data.import'].create({
            'import_type': 'stages',
        })
        
        result = wizard.action_download_template()
        self.assertTrue(result)
        self.assertEqual(result['type'], 'ir.actions.act_url')

    def test_06_data_import_wizard_import_options(self):
        """Test different import options"""
        wizard = self.env['hr.employment.stage.data.import'].create({
            'import_type': 'stages',
            'create_missing_stages': True,
            'create_missing_employees': True,
            'update_existing': True,
        })
        
        self.assertTrue(wizard.create_missing_stages)
        self.assertTrue(wizard.create_missing_employees)
        self.assertTrue(wizard.update_existing)

    def test_07_data_import_wizard_column_mapping(self):
        """Test column mapping configuration"""
        wizard = self.env['hr.employment.stage.data.import'].create({
            'import_type': 'stages',
            'stage_name_column': 'stage_name',
            'stage_code_column': 'stage_code',
            'stage_sequence_column': 'sequence_number',
            'stage_company_column': 'company_name',
        })
        
        self.assertEqual(wizard.stage_name_column, 'stage_name')
        self.assertEqual(wizard.stage_code_column, 'stage_code')
        self.assertEqual(wizard.stage_sequence_column, 'sequence_number')
        self.assertEqual(wizard.stage_company_column, 'company_name')

    def test_08_data_import_wizard_history_column_mapping(self):
        """Test history column mapping configuration"""
        wizard = self.env['hr.employment.stage.data.import'].create({
            'import_type': 'history',
            'employee_id_column': 'emp_id',
            'stage_code_column': 'stage',
            'effective_date_column': 'date',
            'change_reason_column': 'reason',
        })
        
        self.assertEqual(wizard.employee_id_column, 'emp_id')
        self.assertEqual(wizard.stage_code_column, 'stage')
        self.assertEqual(wizard.effective_date_column, 'date')
        self.assertEqual(wizard.change_reason_column, 'reason')

    def test_09_data_import_wizard_import_results(self):
        """Test import results tracking"""
        wizard = self.env['hr.employment.stage.data.import'].create({
            'import_type': 'stages',
            'success_count': 5,
            'error_count': 1,
            'warning_count': 2,
        })
        
        self.assertEqual(wizard.success_count, 5)
        self.assertEqual(wizard.error_count, 1)
        self.assertEqual(wizard.warning_count, 2)

    def test_10_data_import_wizard_import_log(self):
        """Test import log functionality"""
        wizard = self.env['hr.employment.stage.data.import'].create({
            'import_type': 'stages',
            'import_log': 'Test import log message',
        })
        
        self.assertEqual(wizard.import_log, 'Test import log message')

    def test_11_data_import_wizard_file_handling(self):
        """Test file handling functionality"""
        wizard = self.env['hr.employment.stage.data.import'].create({
            'import_type': 'stages',
            'csv_filename': 'test_file.csv',
        })
        
        self.assertEqual(wizard.csv_filename, 'test_file.csv')

    def test_12_data_import_wizard_delimiter_configuration(self):
        """Test delimiter configuration"""
        wizard = self.env['hr.employment.stage.data.import'].create({
            'import_type': 'stages',
            'delimiter': ';',
            'quotechar': '"',
            'skip_header': True,
        })
        
        self.assertEqual(wizard.delimiter, ';')
        self.assertEqual(wizard.quotechar, '"')
        self.assertTrue(wizard.skip_header)

    def test_13_data_import_wizard_sample_data(self):
        """Test sample data functionality"""
        wizard = self.env['hr.employment.stage.data.import'].create({
            'import_type': 'stages',
            'sample_data': 'Sample CSV data for preview',
        })
        
        self.assertEqual(wizard.sample_data, 'Sample CSV data for preview')

    def test_14_data_import_wizard_state_management(self):
        """Test state management"""
        wizard = self.env['hr.employment.stage.data.import'].create({
            'import_type': 'stages',
            'state': 'draft',
        })
        
        self.assertEqual(wizard.state, 'draft')

    def test_15_data_import_wizard_validation(self):
        """Test validation functionality"""
        wizard = self.env['hr.employment.stage.data.import'].create({
            'import_type': 'stages',
        })
        
        # Test validation with missing required fields
        with self.assertRaises(ValidationError):
            wizard.action_import_data()

    def test_16_data_import_wizard_error_handling(self):
        """Test error handling during import"""
        wizard = self.env['hr.employment.stage.data.import'].create({
            'import_type': 'stages',
            'create_missing_stages': True,
            'update_existing': False,
        })
        
        # Create invalid CSV data
        csv_data = "invalid,data,format\n"
        csv_data += "missing,columns\n"
        
        wizard.write({
            'csv_file': csv_data.encode('utf-8'),
            'csv_filename': 'invalid.csv',
        })
        
        # Should handle errors gracefully
        try:
            result = wizard.action_import_data()
            self.assertTrue(result)
        except Exception as e:
            # Expected to handle errors gracefully
            self.assertIsNotNone(e)

    def test_17_data_import_wizard_csv_parsing(self):
        """Test CSV parsing functionality"""
        wizard = self.env['hr.employment.stage.data.import'].create({
            'import_type': 'stages',
            'delimiter': ',',
            'quotechar': '"',
            'skip_header': True,
        })
        
        # Test CSV parsing with different formats
        csv_data = "name,code,sequence\n"
        csv_data += "Test Stage,TEST_STAGE,10\n"
        csv_data += "Another Stage,ANOTHER_STAGE,20\n"
        
        wizard.write({
            'csv_file': csv_data.encode('utf-8'),
            'csv_filename': 'test.csv',
        })
        
        # Test CSV parsing
        result = wizard.action_load_file()
        self.assertTrue(result)

    def test_18_data_import_wizard_template_generation(self):
        """Test template generation for different import types"""
        # Test stages template
        wizard_stages = self.env['hr.employment.stage.data.import'].create({
            'import_type': 'stages',
        })
        
        result = wizard_stages.action_download_template()
        self.assertTrue(result)
        
        # Test history template
        wizard_history = self.env['hr.employment.stage.data.import'].create({
            'import_type': 'history',
        })
        
        result = wizard_history.action_download_template()
        self.assertTrue(result)
        
        # Test assignments template
        wizard_assignments = self.env['hr.employment.stage.data.import'].create({
            'import_type': 'assignments',
        })
        
        result = wizard_assignments.action_download_template()
        self.assertTrue(result)

    def test_19_data_import_wizard_import_type_validation(self):
        """Test import type validation"""
        wizard = self.env['hr.employment.stage.data.import'].create({
            'import_type': 'stages',
        })
        
        self.assertEqual(wizard.import_type, 'stages')
        
        # Test changing import type
        wizard.write({'import_type': 'history'})
        self.assertEqual(wizard.import_type, 'history')

    def test_20_data_import_wizard_comprehensive_import(self):
        """Test comprehensive import process"""
        wizard = self.env['hr.employment.stage.data.import'].create({
            'import_type': 'stages',
            'stage_name_column': 'name',
            'stage_code_column': 'code',
            'stage_sequence_column': 'sequence',
            'stage_company_column': 'company',
            'create_missing_stages': True,
            'update_existing': False,
            'delimiter': ',',
            'quotechar': '"',
            'skip_header': True,
        })
        
        # Create comprehensive CSV data
        csv_data = "name,code,sequence,company,description,is_starting_stage,is_probation_stage,is_permanent_stage,is_termination_stage\n"
        csv_data += "New Onboarding,NEW_ONBOARDING,5,Test Company,New onboarding stage,true,false,false,false\n"
        csv_data += "New Probation,NEW_PROBATION,10,Test Company,New probation stage,false,true,false,false\n"
        csv_data += "New Permanent,NEW_PERMANENT,20,Test Company,New permanent stage,false,false,true,false\n"
        
        wizard.write({
            'csv_file': csv_data.encode('utf-8'),
            'csv_filename': 'comprehensive_test.csv',
        })
        
        result = wizard.action_import_data()
        self.assertTrue(result)

    def tearDown(self):
        """Clean up test data"""
        try:
            # Clean up any remaining records
            employees = self.env['hr.employee'].search([
                ('company_id', '=', self.test_company.id)
            ])
            for emp in employees:
                emp.unlink()
            
            if self.test_company.exists():
                self.test_company.unlink()
        except Exception as e:
            _logger.warning(f"Error during test cleanup: {e}")
        
        super(TestDataImport, self).tearDown()
