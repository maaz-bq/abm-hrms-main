# -*- coding: utf-8 -*-

from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError, UserError
from odoo.tests import tagged
from datetime import date, timedelta
import logging
import json
import uuid

from .test_base import TestHrEmploymentStagesBase

_logger = logging.getLogger(__name__)


@tagged('post_install', '-at_install')
class TestBulkOperations(TestHrEmploymentStagesBase):
    """Test cases for bulk operations functionality"""

    def setUp(self):
        """Set up test data"""
        super(TestBulkOperations, self).setUp()
        
        # Create additional test stages for bulk operations
        self.onboarding_stage = self.create_test_stage(
            name=f'On-Boarding {uuid.uuid4().hex[:8]}',
            code=f'TEST_ONBOARDING_{uuid.uuid4().hex[:8]}',
            is_starting=True
        )
        
        self.probation_stage = self.create_test_stage(
            name=f'Probation {uuid.uuid4().hex[:8]}',
            code=f'TEST_PROBATION_{uuid.uuid4().hex[:8]}',
            is_starting=False
        )
        
        self.confirmed_stage = self.create_test_stage(
            name=f'Confirmed {uuid.uuid4().hex[:8]}',
            code=f'TEST_CONFIRMED_{uuid.uuid4().hex[:8]}',
            is_starting=False
        )
        
        # Create additional test employees for bulk operations
        self.employee4 = self.create_test_employee(
            name=f'Alice Brown {uuid.uuid4().hex[:8]}',
            stage_id=self.onboarding_stage.id
        )
        
        self.employee5 = self.create_test_employee(
            name=f'Charlie Wilson {uuid.uuid4().hex[:8]}',
            stage_id=self.probation_stage.id
        )

    def test_01_bulk_change_wizard_creation(self):
        """Test bulk change wizard creation"""
        wizard = self.env['hr.employment.stage.bulk.change.wizard'].create({
            'new_stage_id': self.confirmed_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Bulk promotion test',
        })
        
        self.assertTrue(wizard)
        self.assertEqual(wizard.new_stage_id, self.confirmed_stage)
        self.assertEqual(wizard.effective_date_type, 'today')
        self.assertEqual(wizard.change_reason, 'Bulk promotion test')

    def test_02_bulk_change_wizard_employee_selection(self):
        """Test bulk change wizard employee selection"""
        wizard = self.env['hr.employment.stage.bulk.change.wizard'].create({
            'new_stage_id': self.confirmed_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Bulk promotion test',
        })
        
        # Add employees to wizard
        wizard.employee_ids = [(6, 0, [self.employee1.id, self.employee2.id, self.employee3.id])]
        
        self.assertEqual(len(wizard.employee_ids), 3)
        self.assertEqual(wizard.employee_count, 3)

    def test_03_bulk_change_wizard_execution(self):
        """Test bulk change wizard execution"""
        wizard = self.env['hr.employment.stage.bulk.change.wizard'].create({
            'new_stage_id': self.confirmed_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Bulk promotion test',
            'employee_ids': [(6, 0, [self.employee1.id, self.employee2.id])],
        })
        
        # Execute the wizard
        wizard.action_assign_stages()
        
        # Verify employees were updated
        self.employee1.refresh()
        self.employee2.refresh()
        
        self.assertEqual(self.employee1.employment_stage_id, self.confirmed_stage)
        self.assertEqual(self.employee2.employment_stage_id, self.confirmed_stage)

    def test_04_advanced_bulk_wizard_creation(self):
        """Test advanced bulk wizard creation"""
        wizard = self.env['hr.employment.stage.advanced.bulk.wizard'].create({
            'new_stage_id': self.confirmed_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Advanced bulk promotion test',
            'filter_criteria': 'all',
            'batch_size': 10,
        })
        
        self.assertTrue(wizard)
        self.assertEqual(wizard.new_stage_id, self.confirmed_stage)
        self.assertEqual(wizard.filter_criteria, 'all')
        self.assertEqual(wizard.batch_size, 10)

    def test_05_advanced_bulk_wizard_company_filter(self):
        """Test advanced bulk wizard company filtering"""
        wizard = self.env['hr.employment.stage.advanced.bulk.wizard'].create({
            'new_stage_id': self.confirmed_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Company filter test',
            'filter_criteria': 'company',
            'company_filter_ids': [(6, 0, [self.test_company.id])],
        })
        
        # Execute the wizard
        wizard.action_assign_stages()
        
        # Verify all employees in the company were updated
        company_employees = self.get_employees_by_company(self.test_company)
        for employee in company_employees:
            employee.refresh()
            self.assertEqual(employee.employment_stage_id, self.confirmed_stage)

    def test_06_advanced_bulk_wizard_department_filter(self):
        """Test advanced bulk wizard department filtering"""
        wizard = self.env['hr.employment.stage.advanced.bulk.wizard'].create({
            'new_stage_id': self.confirmed_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Department filter test',
            'filter_criteria': 'department',
            'department_filter_ids': [(6, 0, [self.dept1.id])],
        })
        
        # Execute the wizard
        wizard.action_assign_stages()
        
        # Verify employees in the department were updated
        dept_employees = self.get_employees_by_department(self.dept1)
        for employee in dept_employees:
            employee.refresh()
            self.assertEqual(employee.employment_stage_id, self.confirmed_stage)

    def test_07_advanced_bulk_wizard_stage_filter(self):
        """Test advanced bulk wizard stage filtering"""
        wizard = self.env['hr.employment.stage.advanced.bulk.wizard'].create({
            'new_stage_id': self.confirmed_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Stage filter test',
            'filter_criteria': 'stage',
            'stage_filter_ids': [(6, 0, [self.stage1.id])],
        })
        
        # Execute the wizard
        wizard.action_assign_stages()
        
        # Verify employees in the specific stage were updated
        stage_employees = self.get_employees_by_stage(self.stage1)
        for employee in stage_employees:
            employee.refresh()
            self.assertEqual(employee.employment_stage_id, self.confirmed_stage)

    def test_08_bulk_wizard_validation(self):
        """Test bulk wizard validation"""
        wizard = self.env['hr.employment.stage.bulk.change.wizard'].create({
            'new_stage_id': self.confirmed_stage.id,
            'effective_date_type': 'custom',
            'custom_effective_date': date.today() - timedelta(days=1),  # Past date
            'change_reason': 'Validation test',
        })
        
        # This should raise a validation error
        with self.assertRaises(ValidationError):
            wizard._check_custom_effective_date()

    def test_09_bulk_wizard_stage_compatibility(self):
        """Test bulk wizard stage company compatibility"""
        # Create another company
        other_company = self.create_test_company(f'Other Company {uuid.uuid4().hex[:8]}')
        
        # Create stage for other company only
        other_stage = self.create_test_stage(
            name=f'Other Stage {uuid.uuid4().hex[:8]}',
            code=f'OTHER_{uuid.uuid4().hex[:8]}',
            company_ids=[(6, 0, [other_company.id])]
        )
        
        wizard = self.env['hr.employment.stage.bulk.change.wizard'].create({
            'new_stage_id': other_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Compatibility test',
            'employee_ids': [(6, 0, [self.employee1.id])],
        })
        
        # This should raise a validation error due to company mismatch
        with self.assertRaises(ValidationError):
            wizard._check_stage_company_compatibility()

    def test_10_bulk_wizard_effective_date_calculation(self):
        """Test bulk wizard effective date calculation"""
        wizard = self.env['hr.employment.stage.bulk.change.wizard'].create({
            'new_stage_id': self.confirmed_stage.id,
            'effective_date_type': 'initial_date',
            'change_reason': 'Effective date test',
        })
        
        # Test effective date calculation for different types
        test_date = wizard._get_effective_date(self.employee1)
        self.assertEqual(test_date, self.employee1.initial_employment_date)
        
        wizard.effective_date_type = 'today'
        test_date = wizard._get_effective_date(self.employee1)
        self.assertEqual(test_date, date.today())
        
        wizard.effective_date_type = 'custom'
        wizard.custom_effective_date = date.today() + timedelta(days=7)
        test_date = wizard._get_effective_date(self.employee1)
        self.assertEqual(test_date, date.today() + timedelta(days=7))

    def test_11_bulk_wizard_employee_assignment(self):
        """Test bulk wizard employee assignment method"""
        wizard = self.env['hr.employment.stage.bulk.change.wizard'].create({
            'new_stage_id': self.confirmed_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Assignment test',
        })
        
        # Test individual employee assignment
        result = wizard._assign_stage_to_employee(self.employee1, self.confirmed_stage, 'Test assignment')
        self.assertTrue(result)
        
        # Verify employee was updated
        self.employee1.refresh()
        self.assertEqual(self.employee1.employment_stage_id, self.confirmed_stage)
        
        # Verify history record was created
        self.assert_history_record(self.employee1, self.confirmed_stage)

    def test_12_bulk_wizard_companies_computation(self):
        """Test bulk wizard companies computation"""
        wizard = self.env['hr.employment.stage.bulk.change.wizard'].create({
            'new_stage_id': self.confirmed_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Companies computation test',
            'employee_ids': [(6, 0, [self.employee1.id, self.employee2.id, self.employee3.id])],
        })
        
        # Test companies computation
        wizard._compute_companies()
        self.assertIn(self.test_company.name, wizard.companies)

    def test_13_bulk_wizard_employee_count_computation(self):
        """Test bulk wizard employee count computation"""
        wizard = self.env['hr.employment.stage.bulk.change.wizard'].create({
            'new_stage_id': self.confirmed_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Employee count test',
            'employee_ids': [(6, 0, [self.employee1.id, self.employee2.id])],
        })
        
        # Test employee count computation
        wizard._compute_employee_count()
        self.assertEqual(wizard.employee_count, 2)

    def test_14_advanced_bulk_wizard_batch_processing(self):
        """Test advanced bulk wizard batch processing"""
        # Create many employees for batch testing
        employees = []
        for i in range(15):  # More than default batch size
            emp = self.create_test_employee(
                name=f'Batch Employee {i} {uuid.uuid4().hex[:8]}',
                stage_id=self.stage1.id
            )
            employees.append(emp)
        
        wizard = self.env['hr.employment.stage.advanced.bulk.wizard'].create({
            'new_stage_id': self.confirmed_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Batch processing test',
            'filter_criteria': 'stage',
            'stage_filter_ids': [(6, 0, [self.stage1.id])],
            'batch_size': 5,
        })
        
        # Execute the wizard
        wizard.action_assign_stages()
        
        # Verify all employees were updated
        for emp in employees:
            emp.refresh()
            self.assertEqual(emp.employment_stage_id, self.confirmed_stage)

    def test_15_bulk_wizard_error_handling(self):
        """Test bulk wizard error handling"""
        # Test with invalid stage
        wizard = self.env['hr.employment.stage.bulk.change.wizard'].create({
            'new_stage_id': False,  # Invalid stage
            'effective_date_type': 'today',
            'change_reason': 'Error handling test',
            'employee_ids': [(6, 0, [self.employee1.id])],
        })
        
        # This should raise an error when trying to execute
        with self.assertRaises((ValidationError, UserError)):
            wizard.action_assign_stages()

    def test_16_bulk_wizard_performance(self):
        """Test bulk wizard performance with large dataset"""
        # Create a large number of employees
        employees = []
        for i in range(50):
            emp = self.create_test_employee(
                name=f'Performance Employee {i} {uuid.uuid4().hex[:8]}',
                stage_id=self.stage1.id
            )
            employees.append(emp)
        
        wizard = self.env['hr.employment.stage.advanced.bulk.wizard'].create({
            'new_stage_id': self.confirmed_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Performance test',
            'filter_criteria': 'stage',
            'stage_filter_ids': [(6, 0, [self.stage1.id])],
            'batch_size': 10,
        })
        
        # Execute and measure performance
        import time
        start_time = time.time()
        wizard.action_assign_stages()
        end_time = time.time()
        
        # Verify all employees were updated
        for emp in employees:
            emp.refresh()
            self.assertEqual(emp.employment_stage_id, self.confirmed_stage)
        
        # Performance should be reasonable (less than 30 seconds for 50 employees)
        self.assertLess(end_time - start_time, 30)

    def test_17_bulk_wizard_transaction_rollback(self):
        """Test bulk wizard transaction rollback on error"""
        # Create wizard with invalid data that will cause an error
        wizard = self.env['hr.employment.stage.bulk.change.wizard'].create({
            'new_stage_id': self.confirmed_stage.id,
            'effective_date_type': 'custom',
            'custom_effective_date': date.today() - timedelta(days=1),  # Past date
            'change_reason': 'Rollback test',
            'employee_ids': [(6, 0, [self.employee1.id, self.employee2.id])],
        })
        
        # Record original stages
        original_stage1 = self.employee1.employment_stage_id
        original_stage2 = self.employee2.employment_stage_id
        
        # This should raise an error and rollback changes
        with self.assertRaises(ValidationError):
            wizard.action_assign_stages()
        
        # Verify no changes were made
        self.employee1.refresh()
        self.employee2.refresh()
        self.assertEqual(self.employee1.employment_stage_id, original_stage1)
        self.assertEqual(self.employee2.employment_stage_id, original_stage2)

    def test_18_bulk_wizard_multi_company(self):
        """Test bulk wizard with multiple companies"""
        # Create another company
        other_company = self.create_test_company(f'Other Company {uuid.uuid4().hex[:8]}')
        
        # Create stage for both companies
        multi_stage = self.create_test_stage(
            name=f'Multi Company Stage {uuid.uuid4().hex[:8]}',
            code=f'MULTI_{uuid.uuid4().hex[:8]}',
            company_ids=[(6, 0, [self.test_company.id, other_company.id])]
        )
        
        # Create employee in other company
        other_employee = self.create_test_employee(
            name=f'Other Company Employee {uuid.uuid4().hex[:8]}',
            company_id=other_company.id,
            stage_id=self.stage1.id
        )
        
        wizard = self.env['hr.employment.stage.bulk.change.wizard'].create({
            'new_stage_id': multi_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Multi company test',
            'employee_ids': [(6, 0, [self.employee1.id, other_employee.id])],
        })
        
        # Execute the wizard
        wizard.action_assign_stages()
        
        # Verify both employees were updated
        self.employee1.refresh()
        other_employee.refresh()
        self.assertEqual(self.employee1.employment_stage_id, multi_stage)
        self.assertEqual(other_employee.employment_stage_id, multi_stage)

    def test_19_bulk_wizard_empty_employee_list(self):
        """Test bulk wizard with empty employee list"""
        wizard = self.env['hr.employment.stage.bulk.change.wizard'].create({
            'new_stage_id': self.confirmed_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Empty list test',
            'employee_ids': [(6, 0, [])],  # Empty list
        })
        
        # Execute the wizard - should not raise an error
        wizard.action_assign_stages()
        
        # Verify no changes were made
        self.employee1.refresh()
        self.assertNotEqual(self.employee1.employment_stage_id, self.confirmed_stage)

    def test_20_bulk_wizard_concurrent_execution(self):
        """Test bulk wizard concurrent execution"""
        # Create two wizards for the same employees
        wizard1 = self.env['hr.employment.stage.bulk.change.wizard'].create({
            'new_stage_id': self.confirmed_stage.id,
            'effective_date_type': 'today',
            'change_reason': 'Concurrent test 1',
            'employee_ids': [(6, 0, [self.employee1.id])],
        })
        
        wizard2 = self.env['hr.employment.stage.bulk.change.wizard'].create({
            'new_stage_id': self.stage2.id,
            'effective_date_type': 'today',
            'change_reason': 'Concurrent test 2',
            'employee_ids': [(6, 0, [self.employee1.id])],
        })
        
        # Execute both wizards
        wizard1.action_assign_stages()
        wizard2.action_assign_stages()
        
        # Verify the last execution won
        self.employee1.refresh()
        self.assertEqual(self.employee1.employment_stage_id, self.stage2)
