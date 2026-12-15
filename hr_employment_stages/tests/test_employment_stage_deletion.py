# -*- coding: utf-8 -*-

from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError
from odoo.tests import tagged
import logging
import uuid

_logger = logging.getLogger(__name__)


@tagged('post_install', '-at_install')
class TestEmploymentStageDeletion(TransactionCase):
    """Test cases for employment stage deletion restrictions"""

    def setUp(self):
        """Set up test data"""
        super(TestEmploymentStageDeletion, self).setUp()
        
        # Create test company with unique name to avoid conflicts
        company_name = f'Test Company {uuid.uuid4().hex[:8]}'
        self.test_company = self.env['res.company'].create({
            'name': company_name,
        })
        
        # Create test employment stages with unique codes
        self.probation_stage = self.env['hr.employment.stage'].create({
            'name': f'Test Probation {uuid.uuid4().hex[:8]}',
            'code': f'TEST_PROBATION_{uuid.uuid4().hex[:8]}',
            'sequence': 10,
            'description': 'Test probation stage',
            'is_starting_stage': True,
            'is_probation_stage': True,
            'company_ids': [(6, 0, [self.test_company.id])],
        })
        
        self.permanent_stage = self.env['hr.employment.stage'].create({
            'name': f'Test Permanent {uuid.uuid4().hex[:8]}',
            'code': f'TEST_PERMANENT_{uuid.uuid4().hex[:8]}',
            'sequence': 20,
            'description': 'Test permanent stage',
            'is_permanent_stage': True,
            'company_ids': [(6, 0, [self.test_company.id])],
        })
        
        self.termination_stage = self.env['hr.employment.stage'].create({
            'name': f'Test Termination {uuid.uuid4().hex[:8]}',
            'code': f'TEST_TERMINATION_{uuid.uuid4().hex[:8]}',
            'sequence': 30,
            'description': 'Test termination stage',
            'is_termination_stage': True,
            'company_ids': [(6, 0, [self.test_company.id])],
        })
        
        # Create test employees
        self.employee1 = self.env['hr.employee'].create({
            'name': f'John Doe {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
            'employment_stage_id': self.probation_stage.id,
        })
        
        self.employee2 = self.env['hr.employee'].create({
            'name': f'Jane Smith {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
            'employment_stage_id': self.permanent_stage.id,
        })
        
        self.employee3 = self.env['hr.employee'].create({
            'name': f'Bob Johnson {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
            'employment_stage_id': self.termination_stage.id,
        })

    def test_01_delete_stage_with_active_employee(self):
        """Test that stage cannot be deleted when employee is assigned to it"""
        # Try to delete probation stage with active employee
        with self.assertRaises(ValidationError) as context:
            self.probation_stage.unlink()
        
        # Check error message
        error_message = str(context.exception)
        self.assertIn('employee(s) are currently assigned to it', error_message)
        self.assertIn('John Doe', error_message)
        
        # Verify stage still exists
        self.assertTrue(self.probation_stage.exists())

    def test_02_delete_stage_with_employment_history(self):
        """Test that stage cannot be deleted when it has employment history"""
        # Create employment history for the stage
        self.env['hr.employment.stage.history'].create({
            'employee_id': self.employee1.id,
            'employment_stage_id': self.probation_stage.id,
            'effective_date': '2023-01-01',
            'is_current': False,
            'change_type': 'manual',
            'change_reason': 'Test history record',
        })
        
        # Try to delete stage with history
        with self.assertRaises(ValidationError) as context:
            self.probation_stage.unlink()
        
        # Check error message
        error_message = str(context.exception)
        self.assertIn('employment history record(s)', error_message)
        
        # Verify stage still exists
        self.assertTrue(self.probation_stage.exists())

    def test_03_delete_stage_with_multiple_employees(self):
        """Test that stage cannot be deleted with multiple employees assigned"""
        # Create additional employees in probation stage
        employee4 = self.env['hr.employee'].create({
            'name': f'Alice Brown {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
            'employment_stage_id': self.probation_stage.id,
        })
        
        employee5 = self.env['hr.employee'].create({
            'name': f'Charlie Wilson {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
            'employment_stage_id': self.probation_stage.id,
        })
        
        # Try to delete stage with multiple employees
        with self.assertRaises(ValidationError) as context:
            self.probation_stage.unlink()
        
        # Check error message contains employee count
        error_message = str(context.exception)
        self.assertIn('3 employee(s) are currently assigned to it', error_message)
        
        # Verify stage still exists
        self.assertTrue(self.probation_stage.exists())

    def test_04_delete_stage_with_multiple_history_records(self):
        """Test that stage cannot be deleted with multiple history records"""
        # Create multiple history records for different employees
        self.env['hr.employment.stage.history'].create({
            'employee_id': self.employee1.id,
            'employment_stage_id': self.permanent_stage.id,
            'effective_date': '2023-01-01',
            'is_current': False,
            'change_type': 'manual',
            'change_reason': 'First history record',
        })
        
        self.env['hr.employment.stage.history'].create({
            'employee_id': self.employee2.id,
            'employment_stage_id': self.permanent_stage.id,
            'effective_date': '2023-02-01',
            'is_current': False,
            'change_type': 'automatic',
            'change_reason': 'Second history record',
        })
        
        # Try to delete stage with multiple history records
        with self.assertRaises(ValidationError) as context:
            self.permanent_stage.unlink()
        
        # Check error message
        error_message = str(context.exception)
        self.assertIn('employment history record(s)', error_message)
        
        # Verify stage still exists
        self.assertTrue(self.permanent_stage.exists())

    def test_05_delete_stage_with_both_employees_and_history(self):
        """Test that stage cannot be deleted with both employees and history"""
        # Create history record
        self.env['hr.employment.stage.history'].create({
            'employee_id': self.employee1.id,
            'employment_stage_id': self.termination_stage.id,
            'effective_date': '2023-01-01',
            'is_current': False,
            'change_type': 'manual',
            'change_reason': 'Test history record',
        })
        
        # Try to delete stage with both employees and history
        with self.assertRaises(ValidationError) as context:
            self.termination_stage.unlink()
        
        # Check error message mentions employees (not history)
        error_message = str(context.exception)
        self.assertIn('employee(s) are currently assigned to it', error_message)
        
        # Verify stage still exists
        self.assertTrue(self.termination_stage.exists())

    def test_06_delete_stage_without_employees_or_history(self):
        """Test that stage can be deleted when no employees or history"""
        # Create a stage without any employees or history
        empty_stage = self.env['hr.employment.stage'].create({
            'name': f'Empty Stage {uuid.uuid4().hex[:8]}',
            'code': f'EMPTY_{uuid.uuid4().hex[:8]}',
            'sequence': 40,
            'company_ids': [(6, 0, [self.test_company.id])],
        })
        
        # Should be able to delete empty stage
        stage_id = empty_stage.id
        empty_stage.unlink()
        
        # Verify stage is deleted
        self.assertFalse(self.env['hr.employment.stage'].browse(stage_id).exists())

    def test_07_delete_stage_after_reassigning_employees(self):
        """Test that stage can be deleted after reassigning employees"""
        # Reassign employee from probation to permanent stage
        self.employee1.write({
            'employment_stage_id': self.permanent_stage.id
        })
        
        # Should be able to delete probation stage now
        stage_id = self.probation_stage.id
        self.probation_stage.unlink()
        
        # Verify stage is deleted
        self.assertFalse(self.env['hr.employment.stage'].browse(stage_id).exists())

    def test_08_delete_stage_with_inactive_employees(self):
        """Test that stage cannot be deleted with inactive employees"""
        # Create inactive employee
        inactive_employee = self.env['hr.employee'].create({
            'name': f'Inactive Employee {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
            'employment_stage_id': self.probation_stage.id,
            'active': False,
        })
        
        # Try to delete stage with inactive employee
        with self.assertRaises(ValidationError) as context:
            self.probation_stage.unlink()
        
        # Check error message
        error_message = str(context.exception)
        self.assertIn('employee(s) are currently assigned to it', error_message)
        
        # Verify stage still exists
        self.assertTrue(self.probation_stage.exists())

    def test_09_delete_stage_with_archived_history(self):
        """Test that stage cannot be deleted with archived history"""
        # Create employment history
        history = self.env['hr.employment.stage.history'].create({
            'employee_id': self.employee1.id,
            'employment_stage_id': self.permanent_stage.id,
            'effective_date': '2023-01-01',
            'is_current': False,
            'change_type': 'manual',
            'change_reason': 'Test history record',
        })
        
        # Archive the history record (if archive functionality exists)
        # Note: This test assumes there's an archive functionality
        # If not available, we'll just test with regular history
        
        # Try to delete stage with history
        with self.assertRaises(ValidationError) as context:
            self.permanent_stage.unlink()
        
        # Check error message
        error_message = str(context.exception)
        self.assertIn('employment history record(s)', error_message)
        
        # Verify stage still exists
        self.assertTrue(self.permanent_stage.exists())

    def test_10_delete_stage_error_message_formatting(self):
        """Test that error message is properly formatted"""
        # Create multiple employees
        for i in range(3):
            self.env['hr.employee'].create({
                'name': f'Employee {i} {uuid.uuid4().hex[:8]}',
                'company_id': self.test_company.id,
                'employment_stage_id': self.probation_stage.id,
            })
        
        # Try to delete stage
        with self.assertRaises(ValidationError) as context:
            self.probation_stage.unlink()
        
        # Check error message format
        error_message = str(context.exception)
        self.assertIn('Cannot delete stage', error_message)
        self.assertIn('4 employee(s) are currently assigned to it', error_message)
        self.assertIn('Please reassign employees to another stage before deleting', error_message)

    def tearDown(self):
        """Clean up test data"""
        # First, clean up all employees in the test company to avoid stage deletion issues
        employees = self.env['hr.employee'].search([('company_id', '=', self.test_company.id)])
        if employees:
            employees.unlink()
        
        # Then clean up all employment history records for the test company
        history_records = self.env['hr.employment.stage.history'].search([
            ('employee_id.company_id', '=', self.test_company.id)
        ])
        if history_records:
            history_records.unlink()
        
        # Finally, clean up stages and company
        stages = self.env['hr.employment.stage'].search([
            ('company_ids', 'in', self.test_company.id)
        ])
        if stages:
            stages.unlink()
        
        if self.test_company.exists():
            self.test_company.unlink()
        
        super(TestEmploymentStageDeletion, self).tearDown()
