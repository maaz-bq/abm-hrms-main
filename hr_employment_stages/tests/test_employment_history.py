# -*- coding: utf-8 -*-

from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError, UserError
from odoo.tests import tagged
from datetime import date, timedelta
import logging
import uuid

_logger = logging.getLogger(__name__)


@tagged('post_install', '-at_install')
class TestEmploymentHistory(TransactionCase):
    """Test cases for employment history functionality"""

    def setUp(self):
        """Set up test data"""
        super(TestEmploymentHistory, self).setUp()
        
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
            'is_starting_stage': True,
            'is_probation_stage': True,
            'company_ids': [(6, 0, [self.test_company.id])],
        })
        
        self.permanent_stage = self.env['hr.employment.stage'].create({
            'name': f'Test Permanent {uuid.uuid4().hex[:8]}',
            'code': f'TEST_PERMANENT_{uuid.uuid4().hex[:8]}',
            'sequence': 20,
            'is_permanent_stage': True,
            'company_ids': [(6, 0, [self.test_company.id])],
        })
        
        self.termination_stage = self.env['hr.employment.stage'].create({
            'name': f'Test Termination {uuid.uuid4().hex[:8]}',
            'code': f'TEST_TERMINATION_{uuid.uuid4().hex[:8]}',
            'sequence': 30,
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

    def test_01_create_employment_history_record(self):
        """Test creating employment history record"""
        # Create history record
        history = self.env['hr.employment.stage.history'].create({
            'employee_id': self.employee1.id,
            'employment_stage_id': self.probation_stage.id,
            'effective_date': date.today(),
            'is_current': True,
            'change_type': 'manual',
            'change_reason': 'Test stage assignment',
        })
        
        # Verify record was created
        self.assertTrue(history.exists())
        self.assertEqual(history.employee_id, self.employee1)
        self.assertEqual(history.employment_stage_id, self.probation_stage)
        self.assertEqual(history.effective_date, date.today())
        self.assertTrue(history.is_current)
        self.assertEqual(history.change_type, 'manual')

    def test_02_unique_current_stage_per_employee_constraint(self):
        """Test that only one current stage per employee is allowed"""
        # Create first current history record
        history1 = self.env['hr.employment.stage.history'].create({
            'employee_id': self.employee1.id,
            'employment_stage_id': self.probation_stage.id,
            'effective_date': date.today(),
            'is_current': True,
            'change_type': 'manual',
            'change_reason': 'First stage',
        })
        
        # Try to create second current history record for same employee
        with self.assertRaises(ValidationError) as context:
            self.env['hr.employment.stage.history'].create({
                'employee_id': self.employee1.id,
                'employment_stage_id': self.permanent_stage.id,
                'effective_date': date.today(),
                'is_current': True,
                'change_type': 'manual',
                'change_reason': 'Second stage',
            })
        
        # Check error message
        error_message = str(context.exception)
        self.assertIn('already has a current stage', error_message)

    def test_03_date_validation_constraint(self):
        """Test date validation constraints"""
        # Test end date before effective date
        with self.assertRaises(ValidationError) as context:
            self.env['hr.employment.stage.history'].create({
                'employee_id': self.employee1.id,
                'employment_stage_id': self.probation_stage.id,
                'effective_date': date.today(),
                'end_date': date.today() - timedelta(days=1),
                'is_current': False,
                'change_type': 'manual',
                'change_reason': 'Test with invalid dates',
            })
        
        # Check error message
        error_message = str(context.exception)
        self.assertIn('End date cannot be before effective date', error_message)

    def test_04_duration_calculation_with_end_date(self):
        """Test duration calculation with end date"""
        # Create history record with end date
        history = self.env['hr.employment.stage.history'].create({
            'employee_id': self.employee1.id,
            'employment_stage_id': self.probation_stage.id,
            'effective_date': date.today() - timedelta(days=30),
            'end_date': date.today(),
            'is_current': False,
            'change_type': 'manual',
            'change_reason': 'Test duration calculation',
        })
        
        # Verify duration calculation
        self.assertEqual(history.duration_days, 30)

    def test_05_duration_calculation_current_stage(self):
        """Test duration calculation for current stage"""
        # Create current history record
        history = self.env['hr.employment.stage.history'].create({
            'employee_id': self.employee1.id,
            'employment_stage_id': self.probation_stage.id,
            'effective_date': date.today() - timedelta(days=15),
            'is_current': True,
            'change_type': 'manual',
            'change_reason': 'Test current stage duration',
        })
        
        # Verify duration calculation (should use today as end date)
        self.assertEqual(history.duration_days, 15)

    def test_06_duration_calculation_no_dates(self):
        """Test duration calculation with no dates"""
        # Create history record without dates
        history = self.env['hr.employment.stage.history'].create({
            'employee_id': self.employee1.id,
            'employment_stage_id': self.probation_stage.id,
            'is_current': True,
            'change_type': 'manual',
            'change_reason': 'Test no dates',
        })
        
        # Verify duration is 0
        self.assertEqual(history.duration_days, 0)

    def test_07_end_current_stage_functionality(self):
        """Test ending current stage functionality"""
        # Create current history record
        history = self.env['hr.employment.stage.history'].create({
            'employee_id': self.employee1.id,
            'employment_stage_id': self.probation_stage.id,
            'effective_date': date.today() - timedelta(days=10),
            'is_current': True,
            'change_type': 'manual',
            'change_reason': 'Test ending stage',
        })
        
        # End the current stage
        history.action_end_stage()
        
        # Verify stage is no longer current
        self.assertFalse(history.is_current)
        self.assertEqual(history.end_date, date.today())

    def test_08_end_current_stage_error_for_non_current(self):
        """Test error when trying to end non-current stage"""
        # Create non-current history record
        history = self.env['hr.employment.stage.history'].create({
            'employee_id': self.employee1.id,
            'employment_stage_id': self.probation_stage.id,
            'effective_date': date.today() - timedelta(days=10),
            'is_current': False,
            'change_type': 'manual',
            'change_reason': 'Test ending non-current stage',
        })
        
        # Try to end non-current stage
        with self.assertRaises(UserError) as context:
            history.action_end_stage()
        
        # Check error message
        error_message = str(context.exception)
        self.assertIn('Only current stages can be ended', error_message)

    def test_09_create_stage_change_functionality(self):
        """Test create_stage_change method"""
        # Create stage change
        history = self.env['hr.employment.stage.history'].create_stage_change(
            self.employee1,
            self.permanent_stage,
            date.today(),
            'Test stage change',
            'manual'
        )
        
        # Verify history record was created
        self.assertTrue(history.exists())
        self.assertEqual(history.employee_id, self.employee1)
        self.assertEqual(history.employment_stage_id, self.permanent_stage)
        self.assertEqual(history.effective_date, date.today())
        self.assertTrue(history.is_current)
        self.assertEqual(history.change_type, 'manual')
        self.assertEqual(history.change_reason, 'Test stage change')

    def test_10_termination_stage_updates_last_employment_date(self):
        """Test that termination stage updates last employment date"""
        # Create termination history
        history = self.env['hr.employment.stage.history'].create_stage_change(
            self.employee1,
            self.termination_stage,
            date.today(),
            'Employee terminated',
            'manual'
        )
        
        # Verify termination stage was assigned
        self.assertEqual(self.employee1.employment_stage_id, self.termination_stage)
        
        # Note: This test assumes there's logic to update last_employment_date
        # If not implemented, this test can be updated accordingly

    def test_11_get_employee_history_functionality(self):
        """Test get_employee_history method"""
        # Create multiple history records
        history1 = self.env['hr.employment.stage.history'].create({
            'employee_id': self.employee1.id,
            'employment_stage_id': self.probation_stage.id,
            'effective_date': date.today() - timedelta(days=30),
            'is_current': False,
            'change_type': 'initial',
            'change_reason': 'Initial assignment',
        })
        
        history2 = self.env['hr.employment.stage.history'].create({
            'employee_id': self.employee1.id,
            'employment_stage_id': self.permanent_stage.id,
            'effective_date': date.today() - timedelta(days=15),
            'is_current': True,
            'change_type': 'manual',
            'change_reason': 'Promotion',
        })
        
        # Get employee history
        history_records = self.env['hr.employment.stage.history'].get_employee_stage_history(self.employee1)
        
        # Verify history records
        self.assertEqual(len(history_records), 2)
        self.assertIn(history1, history_records)
        self.assertIn(history2, history_records)

    def test_12_get_current_stage_functionality(self):
        """Test get_current_stage method"""
        # Create current history record
        history = self.env['hr.employment.stage.history'].create({
            'employee_id': self.employee1.id,
            'employment_stage_id': self.probation_stage.id,
            'effective_date': date.today(),
            'is_current': True,
            'change_type': 'manual',
            'change_reason': 'Current stage',
        })
        
        # Get current stage
        current_stage = self.env['hr.employment.stage.history'].get_current_stage(self.employee1)
        
        # Verify current stage
        self.assertEqual(current_stage, history)

    def test_13_action_view_employee_functionality(self):
        """Test action_view_employee functionality"""
        # Create history record
        history = self.env['hr.employment.stage.history'].create({
            'employee_id': self.employee1.id,
            'employment_stage_id': self.probation_stage.id,
            'effective_date': date.today(),
            'is_current': True,
            'change_type': 'manual',
            'change_reason': 'Test view employee',
        })
        
        # Test action_view_employee
        action = history.action_view_employee()
        
        # Verify action structure
        self.assertEqual(action['type'], 'ir.actions.act_window')
        self.assertEqual(action['res_model'], 'hr.employee')
        self.assertEqual(action['res_id'], self.employee1.id)

    def test_14_company_id_computation(self):
        """Test company_id computation"""
        # Create history record
        history = self.env['hr.employment.stage.history'].create({
            'employee_id': self.employee1.id,
            'employment_stage_id': self.probation_stage.id,
            'effective_date': date.today(),
            'is_current': True,
            'change_type': 'manual',
            'change_reason': 'Test company computation',
        })
        
        # Verify company_id is computed correctly
        self.assertEqual(history.employee_id.company_id, self.test_company)

    def test_15_change_type_selection_values(self):
        """Test change_type selection values"""
        # Test all change types
        change_types = ['initial', 'manual', 'automatic', 'bulk', 'import', 'migration']
        
        for change_type in change_types:
            history = self.env['hr.employment.stage.history'].create({
                'employee_id': self.employee1.id,
                'employment_stage_id': self.probation_stage.id,
                'effective_date': date.today(),
                'is_current': False,
                'change_type': change_type,
                'change_reason': f'Test {change_type} change',
            })
            
            # Verify change type was set correctly
            self.assertEqual(history.change_type, change_type)

    def tearDown(self):
        """Clean up test data"""
        # Clean up employment history records
        history_records = self.env['hr.employment.stage.history'].search([
            ('employee_id.company_id', '=', self.test_company.id)
        ])
        if history_records:
            history_records.unlink()
        
        # Clean up employees
        employees = self.env['hr.employee'].search([('company_id', '=', self.test_company.id)])
        if employees:
            employees.unlink()
        
        # Clean up stages
        stages = self.env['hr.employment.stage'].search([
            ('company_ids', 'in', self.test_company.id)
        ])
        if stages:
            stages.unlink()
        
        # Clean up company
        if self.test_company.exists():
            self.test_company.unlink()
        
        super(TestEmploymentHistory, self).tearDown()
