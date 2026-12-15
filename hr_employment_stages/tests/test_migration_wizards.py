# -*- coding: utf-8 -*-

from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError, UserError
from odoo.tests import tagged
from datetime import date, timedelta
import logging
import json

_logger = logging.getLogger(__name__)


@tagged('post_install', '-at_install')
class TestMigrationWizards(TransactionCase):
    """Test cases for migration wizard functionality"""

    def setUp(self):
        """Set up test data"""
        super(TestMigrationWizards, self).setUp()
        
        # Create test companies
        self.company1 = self.env['res.company'].create({
            'name': 'Test Company 1',
        })
        
        self.company2 = self.env['res.company'].create({
            'name': 'Test Company 2',
        })
        
        # Create test departments
        self.dept1 = self.env['hr.department'].create({
            'name': 'IT Department',
            'company_id': self.company1.id,
        })
        
        self.dept2 = self.env['hr.department'].create({
            'name': 'HR Department',
            'company_id': self.company1.id,
        })
        
        # Create test employment stages
        self.onboarding_stage = self.env['hr.employment.stage'].create({
            'name': 'On-Boarding',
            'code': 'TEST_ONBOARDING',
            'sequence': 5,
            'is_starting_stage': True,
            'company_ids': [(6, 0, [self.company1.id])],
        })
        
        self.probation_stage = self.env['hr.employment.stage'].create({
            'name': 'Probation',
            'code': 'TEST_PROBATION',
            'sequence': 10,
            'is_probation_stage': True,
            'auto_progression': True,
            'progression_days': 90,
            'next_stage_id': self.onboarding_stage.id,
            'company_ids': [(6, 0, [self.company1.id])],
        })
        
        self.permanent_stage = self.env['hr.employment.stage'].create({
            'name': 'Permanent',
            'code': 'TEST_PERMANENT',
            'sequence': 20,
            'is_permanent_stage': True,
            'company_ids': [(6, 0, [self.company1.id])],
        })
        
        # Create test employees
        self.employee1 = self.env['hr.employee'].create({
            'name': 'Test Employee 1',
            'company_id': self.company1.id,
            'department_id': self.dept1.id,
        })
        
        self.employee2 = self.env['hr.employee'].create({
            'name': 'Test Employee 2',
            'company_id': self.company1.id,
            'department_id': self.dept2.id,
        })
        
        self.employee3 = self.env['hr.employee'].create({
            'name': 'Test Employee 3',
            'company_id': self.company2.id,
        })

    def test_01_advanced_bulk_wizard_creation(self):
        """Test creating advanced bulk wizard"""
        wizard = self.env['hr.employment.stage.advanced.bulk.wizard'].create({
            'filter_criteria': 'no_stage',
            'new_stage_id': self.permanent_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Test bulk assignment',
        })
        
        self.assertTrue(wizard.exists())
        self.assertEqual(wizard.filter_criteria, 'no_stage')
        self.assertEqual(wizard.new_stage_id.id, self.permanent_stage.id)

    def test_02_advanced_bulk_wizard_filtering(self):
        """Test advanced bulk wizard filtering functionality"""
        wizard = self.env['hr.employment.stage.advanced.bulk.wizard'].create({
            'filter_criteria': 'by_company',
            'company_filter_ids': [(6, 0, [self.company1.id])],
            'new_stage_id': self.permanent_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Test filtering',
        })
        
        # Test company filtering
        wizard._compute_filtered_employees()
        self.assertIn(self.employee1.id, wizard.filtered_employee_ids.ids)
        self.assertIn(self.employee2.id, wizard.filtered_employee_ids.ids)
        self.assertNotIn(self.employee3.id, wizard.filtered_employee_ids.ids)

    def test_03_advanced_bulk_wizard_department_filtering(self):
        """Test department-based filtering"""
        wizard = self.env['hr.employment.stage.advanced.bulk.wizard'].create({
            'filter_criteria': 'by_department',
            'department_filter_ids': [(6, 0, [self.dept1.id])],
            'new_stage_id': self.permanent_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Test department filtering',
        })
        
        wizard._compute_filtered_employees()
        self.assertIn(self.employee1.id, wizard.filtered_employee_ids.ids)
        self.assertNotIn(self.employee2.id, wizard.filtered_employee_ids.ids)

    def test_04_advanced_bulk_wizard_custom_domain(self):
        """Test custom domain filtering"""
        custom_domain = [('name', 'like', 'Test Employee 1')]
        wizard = self.env['hr.employment.stage.advanced.bulk.wizard'].create({
            'filter_criteria': 'by_custom_domain',
            'custom_domain': json.dumps(custom_domain),
            'new_stage_id': self.permanent_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Test custom domain',
        })
        
        wizard._compute_filtered_employees()
        self.assertIn(self.employee1.id, wizard.filtered_employee_ids.ids)
        self.assertNotIn(self.employee2.id, wizard.filtered_employee_ids.ids)

    def test_05_data_import_wizard_creation(self):
        """Test creating data import wizard"""
        wizard = self.env['hr.employment.stage.data.import'].create({
            'import_type': 'stages',
            'create_missing_stages': True,
            'update_existing': False,
        })
        
        self.assertTrue(wizard.exists())
        self.assertEqual(wizard.import_type, 'stages')
        self.assertTrue(wizard.create_missing_stages)

    def test_06_data_audit_wizard_creation(self):
        """Test creating data audit wizard"""
        wizard = self.env['hr.employment.data.audit'].create({
            'audit_type': 'comprehensive',
            'company_ids': [(6, 0, [self.company1.id])],
        })
        
        self.assertTrue(wizard.exists())
        self.assertEqual(wizard.audit_type, 'comprehensive')

    def test_07_data_audit_comprehensive_audit(self):
        """Test comprehensive data audit"""
        wizard = self.env['hr.employment.data.audit'].create({
            'audit_type': 'comprehensive',
            'company_ids': [(6, 0, [self.company1.id])],
        })
        
        result = wizard.action_run_audit()
        self.assertTrue(result)
        self.assertIsNotNone(wizard.audit_results)
        self.assertIsNotNone(wizard.issues_found)

    def test_08_data_audit_missing_stages(self):
        """Test missing stages audit"""
        wizard = self.env['hr.employment.data.audit'].create({
            'audit_type': 'missing_stages',
            'company_ids': [(6, 0, [self.company1.id])],
        })
        
        result = wizard.action_run_audit()
        self.assertTrue(result)
        self.assertIsNotNone(wizard.audit_results)

    def test_09_department_assignment_wizard_creation(self):
        """Test creating department assignment wizard"""
        wizard = self.env['hr.employment.department.assignment'].create({
            'department_ids': [(6, 0, [self.dept1.id])],
            'effective_date_type': 'today',
            'change_reason': 'Test department assignment',
        })
        
        self.assertTrue(wizard.exists())
        self.assertIn(self.dept1.id, wizard.department_ids.ids)

    def test_10_department_assignment_mapping_creation(self):
        """Test creating department stage mapping"""
        wizard = self.env['hr.employment.department.assignment'].create({
            'department_ids': [(6, 0, [self.dept1.id])],
            'effective_date_type': 'today',
            'change_reason': 'Test mapping',
        })
        
        mapping = self.env['hr.employment.department.stage.mapping'].create({
            'wizard_id': wizard.id,
            'department_id': self.dept1.id,
            'stage_id': self.permanent_stage.id,
            'effective_date': date.today(),
            'reason': 'Test mapping reason',
        })
        
        self.assertTrue(mapping.exists())
        self.assertEqual(mapping.department_id.id, self.dept1.id)
        self.assertEqual(mapping.stage_id.id, self.permanent_stage.id)

    def test_11_status_assignment_wizard_creation(self):
        """Test creating status assignment wizard"""
        wizard = self.env['hr.employment.status.assignment'].create({
            'status_criteria': 'active_inactive',
            'active_stage_id': self.permanent_stage.id,
            'inactive_stage_id': self.probation_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Test status assignment',
        })
        
        self.assertTrue(wizard.exists())
        self.assertEqual(wizard.status_criteria, 'active_inactive')

    def test_12_status_assignment_employment_type_mapping(self):
        """Test employment type mapping creation"""
        wizard = self.env['hr.employment.status.assignment'].create({
            'status_criteria': 'employment_type',
            'effective_date_type': 'today',
            'change_reason': 'Test employment type',
        })
        
        mapping = self.env['hr.employment.type.mapping'].create({
            'wizard_id': wizard.id,
            'employment_type': 'full_time',
            'stage_id': self.permanent_stage.id,
            'reason': 'Full time employees get permanent stage',
        })
        
        self.assertTrue(mapping.exists())
        self.assertEqual(mapping.employment_type, 'full_time')

    def test_13_error_manager_wizard_creation(self):
        """Test creating error manager wizard"""
        wizard = self.env['hr.employment.error.manager'].create({
            'error_type_filter': 'all',
            'status_filter': 'unresolved',
        })
        
        self.assertTrue(wizard.exists())
        self.assertEqual(wizard.error_type_filter, 'all')

    def test_14_error_log_creation(self):
        """Test creating error log"""
        wizard = self.env['hr.employment.error.manager'].create({
            'error_type_filter': 'all',
            'status_filter': 'unresolved',
        })
        
        error_log = self.env['hr.employment.error.log'].create({
            'manager_id': wizard.id,
            'employee_id': self.employee1.id,
            'error_type': 'validation',
            'error_message': 'Test error message',
            'status': 'unresolved',
        })
        
        self.assertTrue(error_log.exists())
        self.assertEqual(error_log.error_type, 'validation')

    def test_15_migration_dashboard_creation(self):
        """Test creating migration dashboard"""
        wizard = self.env['hr.employment.migration.dashboard'].create({
            'migration_status': 'not_started',
        })
        
        self.assertTrue(wizard.exists())
        self.assertEqual(wizard.migration_status, 'not_started')

    def test_16_migration_dashboard_statistics(self):
        """Test migration dashboard statistics computation"""
        wizard = self.env['hr.employment.migration.dashboard'].create({
            'migration_status': 'not_started',
        })
        
        wizard._compute_migration_statistics()
        self.assertIsNotNone(wizard.total_employees)
        self.assertIsNotNone(wizard.migrated_employees)
        self.assertIsNotNone(wizard.pending_employees)

    def test_17_migration_company_stat_creation(self):
        """Test creating migration company statistics"""
        dashboard = self.env['hr.employment.migration.dashboard'].create({
            'migration_status': 'not_started',
        })
        
        company_stat = self.env['hr.employment.migration.company.stat'].create({
            'dashboard_id': dashboard.id,
            'company_id': self.company1.id,
            'total_employees': 2,
            'migrated_employees': 1,
            'pending_employees': 1,
        })
        
        self.assertTrue(company_stat.exists())
        self.assertEqual(company_stat.company_id.id, self.company1.id)

    def test_18_advanced_bulk_wizard_validation(self):
        """Test advanced bulk wizard validation"""
        wizard = self.env['hr.employment.stage.advanced.bulk.wizard'].create({
            'filter_criteria': 'no_stage',
            'new_stage_id': self.permanent_stage.id,
            'effective_date_type': 'custom',
            'custom_effective_date': date.today() + timedelta(days=1),
            'change_reason': 'Test validation',
        })
        
        # Test custom effective date validation
        wizard._check_custom_effective_date()
        self.assertEqual(wizard.custom_effective_date, date.today() + timedelta(days=1))

    def test_19_advanced_bulk_wizard_employee_count_computation(self):
        """Test employee count computation in advanced bulk wizard"""
        wizard = self.env['hr.employment.stage.advanced.bulk.wizard'].create({
            'filter_criteria': 'by_company',
            'company_filter_ids': [(6, 0, [self.company1.id])],
            'new_stage_id': self.permanent_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Test count',
        })
        
        wizard._compute_filtered_employees()
        wizard._compute_employee_count()
        self.assertGreaterEqual(wizard.employee_count, 0)

    def test_20_advanced_bulk_wizard_company_computation(self):
        """Test company computation in advanced bulk wizard"""
        wizard = self.env['hr.employment.stage.advanced.bulk.wizard'].create({
            'filter_criteria': 'by_company',
            'company_filter_ids': [(6, 0, [self.company1.id])],
            'new_stage_id': self.permanent_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Test companies',
        })
        
        wizard._compute_filtered_employees()
        wizard._compute_companies()
        self.assertIsNotNone(wizard.companies)

    def test_21_advanced_bulk_wizard_department_computation(self):
        """Test department computation in advanced bulk wizard"""
        wizard = self.env['hr.employment.stage.advanced.bulk.wizard'].create({
            'filter_criteria': 'by_department',
            'department_filter_ids': [(6, 0, [self.dept1.id])],
            'new_stage_id': self.permanent_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Test departments',
        })
        
        wizard._compute_filtered_employees()
        wizard._compute_departments()
        self.assertIsNotNone(wizard.departments)

    def test_22_advanced_bulk_wizard_progress_computation(self):
        """Test progress computation in advanced bulk wizard"""
        wizard = self.env['hr.employment.stage.advanced.bulk.wizard'].create({
            'filter_criteria': 'no_stage',
            'new_stage_id': self.permanent_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Test progress',
            'current_batch': 1,
            'total_batches': 5,
        })
        
        wizard._compute_progress()
        self.assertEqual(wizard.progress_percentage, 20.0)  # 1/5 * 100

    def test_23_advanced_bulk_wizard_employee_status_summary(self):
        """Test employee status summary computation"""
        wizard = self.env['hr.employment.stage.advanced.bulk.wizard'].create({
            'filter_criteria': 'by_company',
            'company_filter_ids': [(6, 0, [self.company1.id])],
            'new_stage_id': self.permanent_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Test summary',
        })
        
        wizard._compute_filtered_employees()
        wizard._compute_employee_status_summary()
        self.assertIsNotNone(wizard.employee_status_summary)

    def test_24_advanced_bulk_wizard_stage_company_compatibility(self):
        """Test stage company compatibility validation"""
        wizard = self.env['hr.employment.stage.advanced.bulk.wizard'].create({
            'filter_criteria': 'by_company',
            'company_filter_ids': [(6, 0, [self.company1.id])],
            'new_stage_id': self.permanent_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Test compatibility',
        })
        
        wizard._compute_filtered_employees()
        # This should not raise an exception as permanent_stage is compatible with company1
        # This should not raise an exception as permanent_stage is compatible with company1
        # Verify no exception is raised
        try:
            wizard._check_stage_company_compatibility()
            # If we get here, the validation passed
            self.assertTrue(True, "Stage company compatibility validation passed")
        except Exception as e:
            self.fail(f"Stage company compatibility validation failed: {e}")

    def test_25_advanced_bulk_wizard_preview_employees(self):
        """Test preview employees functionality"""
        wizard = self.env['hr.employment.stage.advanced.bulk.wizard'].create({
            'filter_criteria': 'by_company',
            'company_filter_ids': [(6, 0, [self.company1.id])],
            'new_stage_id': self.permanent_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Test preview',
        })
        
        result = wizard.action_preview_employees()
        self.assertTrue(result)
        self.assertEqual(result['type'], 'ir.actions.act_window')

    def test_26_advanced_bulk_wizard_export_template(self):
        """Test export template functionality"""
        wizard = self.env['hr.employment.stage.advanced.bulk.wizard'].create({
            'filter_criteria': 'no_stage',
            'new_stage_id': self.permanent_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Test export',
        })
        
        result = wizard.action_export_template()
        self.assertTrue(result)
        self.assertEqual(result['type'], 'ir.actions.act_url')

    def test_27_department_assignment_onchange(self):
        """Test department assignment onchange functionality"""
        wizard = self.env['hr.employment.department.assignment'].create({
            'department_ids': [(6, 0, [self.dept1.id])],
            'effective_date_type': 'today',
            'change_reason': 'Test onchange',
        })
        
        wizard._onchange_department_ids()
        self.assertIsNotNone(wizard.stage_mapping_ids)

    def test_28_department_assignment_preview(self):
        """Test department assignment preview functionality"""
        wizard = self.env['hr.employment.department.assignment'].create({
            'department_ids': [(6, 0, [self.dept1.id])],
            'effective_date_type': 'today',
            'change_reason': 'Test preview',
        })
        
        # Create a mapping
        self.env['hr.employment.department.stage.mapping'].create({
            'wizard_id': wizard.id,
            'department_id': self.dept1.id,
            'stage_id': self.permanent_stage.id,
            'effective_date': date.today(),
            'reason': 'Test mapping',
        })
        
        result = wizard.action_preview_assignments()
        self.assertTrue(result)
        self.assertEqual(result['type'], 'ir.actions.act_window')

    def test_29_status_assignment_onchange(self):
        """Test status assignment onchange functionality"""
        wizard = self.env['hr.employment.status.assignment'].create({
            'status_criteria': 'employment_type',
            'effective_date_type': 'today',
            'change_reason': 'Test onchange',
        })
        
        wizard._onchange_status_criteria()
        self.assertIsNotNone(wizard.employment_type_mapping_ids)

    def test_30_status_assignment_preview(self):
        """Test status assignment preview functionality"""
        wizard = self.env['hr.employment.status.assignment'].create({
            'status_criteria': 'active_inactive',
            'active_stage_id': self.permanent_stage.id,
            'inactive_stage_id': self.probation_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Test preview',
        })
        
        result = wizard.action_preview_assignments()
        self.assertTrue(result)
        self.assertEqual(result['type'], 'ir.actions.act_window')

    def test_31_error_manager_retry_operations(self):
        """Test error manager retry operations"""
        wizard = self.env['hr.employment.error.manager'].create({
            'error_type_filter': 'all',
            'status_filter': 'unresolved',
        })
        
        # Create an error log
        error_log = self.env['hr.employment.error.log'].create({
            'manager_id': wizard.id,
            'employee_id': self.employee1.id,
            'error_type': 'validation',
            'error_message': 'Test error for retry',
            'status': 'unresolved',
        })
        
        result = wizard.action_retry_failed_operations()
        self.assertTrue(result)

    def test_32_error_manager_export_report(self):
        """Test error manager export report functionality"""
        wizard = self.env['hr.employment.error.manager'].create({
            'error_type_filter': 'all',
            'status_filter': 'unresolved',
        })
        
        result = wizard.action_export_error_report()
        self.assertTrue(result)
        self.assertEqual(result['type'], 'ir.actions.act_url')

    def test_33_error_manager_cleanup_errors(self):
        """Test error manager cleanup functionality"""
        wizard = self.env['hr.employment.error.manager'].create({
            'error_type_filter': 'all',
            'status_filter': 'unresolved',
        })
        
        result = wizard.action_cleanup_resolved_errors()
        self.assertTrue(result)

    def test_34_migration_dashboard_start_migration(self):
        """Test migration dashboard start migration functionality"""
        wizard = self.env['hr.employment.migration.dashboard'].create({
            'migration_status': 'not_started',
        })
        
        result = wizard.action_start_migration()
        self.assertTrue(result)

    def test_35_migration_dashboard_pause_migration(self):
        """Test migration dashboard pause migration functionality"""
        wizard = self.env['hr.employment.migration.dashboard'].create({
            'migration_status': 'in_progress',
        })
        
        result = wizard.action_pause_migration()
        self.assertTrue(result)

    def test_36_migration_dashboard_resume_migration(self):
        """Test migration dashboard resume migration functionality"""
        wizard = self.env['hr.employment.migration.dashboard'].create({
            'migration_status': 'paused',
        })
        
        result = wizard.action_resume_migration()
        self.assertTrue(result)

    def test_37_migration_dashboard_complete_migration(self):
        """Test migration dashboard complete migration functionality"""
        wizard = self.env['hr.employment.migration.dashboard'].create({
            'migration_status': 'in_progress',
        })
        
        result = wizard.action_complete_migration()
        self.assertTrue(result)

    def test_38_migration_dashboard_view_pending_employees(self):
        """Test migration dashboard view pending employees functionality"""
        wizard = self.env['hr.employment.migration.dashboard'].create({
            'migration_status': 'in_progress',
        })
        
        result = wizard.action_view_pending_employees()
        self.assertTrue(result)
        self.assertEqual(result['type'], 'ir.actions.act_window')

    def test_39_migration_dashboard_view_migrated_employees(self):
        """Test migration dashboard view migrated employees functionality"""
        wizard = self.env['hr.employment.migration.dashboard'].create({
            'migration_status': 'in_progress',
        })
        
        result = wizard.action_view_migrated_employees()
        self.assertTrue(result)
        self.assertEqual(result['type'], 'ir.actions.act_window')

    def test_40_migration_dashboard_export_report(self):
        """Test migration dashboard export report functionality"""
        wizard = self.env['hr.employment.migration.dashboard'].create({
            'migration_status': 'completed',
        })
        
        result = wizard.action_export_migration_report()
        self.assertTrue(result)
        self.assertEqual(result['type'], 'ir.actions.act_url')

    def test_41_migration_dashboard_refresh(self):
        """Test migration dashboard refresh functionality"""
        wizard = self.env['hr.employment.migration.dashboard'].create({
            'migration_status': 'in_progress',
        })
        
        result = wizard.action_refresh_dashboard()
        self.assertTrue(result)

    def test_42_migration_company_stat_view_employees(self):
        """Test migration company stat view employees functionality"""
        dashboard = self.env['hr.employment.migration.dashboard'].create({
            'migration_status': 'in_progress',
        })
        
        company_stat = self.env['hr.employment.migration.company.stat'].create({
            'dashboard_id': dashboard.id,
            'company_id': self.company1.id,
            'total_employees': 2,
            'migrated_employees': 1,
            'pending_employees': 1,
        })
        
        result = company_stat.action_view_company_employees()
        self.assertTrue(result)
        self.assertEqual(result['type'], 'ir.actions.act_window')

    def test_43_error_log_resolve_error(self):
        """Test error log resolve error functionality"""
        wizard = self.env['hr.employment.error.manager'].create({
            'error_type_filter': 'all',
            'status_filter': 'unresolved',
        })
        
        error_log = self.env['hr.employment.error.log'].create({
            'manager_id': wizard.id,
            'employee_id': self.employee1.id,
            'error_type': 'validation',
            'error_message': 'Test error for resolve',
            'status': 'unresolved',
        })
        
        result = error_log.action_resolve_error()
        self.assertTrue(result)
        self.assertEqual(error_log.status, 'resolved')

    def test_44_error_log_ignore_error(self):
        """Test error log ignore error functionality"""
        wizard = self.env['hr.employment.error.manager'].create({
            'error_type_filter': 'all',
            'status_filter': 'unresolved',
        })
        
        error_log = self.env['hr.employment.error.log'].create({
            'manager_id': wizard.id,
            'employee_id': self.employee1.id,
            'error_type': 'validation',
            'error_message': 'Test error for ignore',
            'status': 'unresolved',
        })
        
        result = error_log.action_ignore_error()
        self.assertTrue(result)
        self.assertEqual(error_log.status, 'ignored')

    def test_45_error_log_view_employee(self):
        """Test error log view employee functionality"""
        wizard = self.env['hr.employment.error.manager'].create({
            'error_type_filter': 'all',
            'status_filter': 'unresolved',
        })
        
        error_log = self.env['hr.employment.error.log'].create({
            'manager_id': wizard.id,
            'employee_id': self.employee1.id,
            'error_type': 'validation',
            'error_message': 'Test error for view',
            'status': 'unresolved',
        })
        
        result = error_log.action_view_employee()
        self.assertTrue(result)
        self.assertEqual(result['type'], 'ir.actions.act_window')

    def tearDown(self):
        """Clean up test data"""
        try:
            # Clean up any remaining records
            employees = self.env['hr.employee'].search([
                ('company_id', 'in', [self.company1.id, self.company2.id])
            ])
            for emp in employees:
                emp.unlink()
            
            if self.company1.exists():
                self.company1.unlink()
            if self.company2.exists():
                self.company2.unlink()
        except Exception as e:
            _logger.warning(f"Error during test cleanup: {e}")
        
        super(TestMigrationWizards, self).tearDown()
