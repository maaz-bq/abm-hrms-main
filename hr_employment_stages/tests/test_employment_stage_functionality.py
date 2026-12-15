# -*- coding: utf-8 -*-

from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError, UserError
from odoo.tests import tagged
from datetime import date, timedelta
import logging
import uuid

_logger = logging.getLogger(__name__)


@tagged('post_install', '-at_install')
class TestEmploymentStageFunctionality(TransactionCase):
    """Test cases for employment stage functionality"""

    def setUp(self):
        """Set up test data"""
        super(TestEmploymentStageFunctionality, self).setUp()
        
        # Create test company with unique name to avoid conflicts
        company_name = f'Test Company {uuid.uuid4().hex[:8]}'
        self.test_company = self.env['res.company'].create({
            'name': company_name,
        })
        
        # Create test employment stages
        self.onboarding_stage = self.env['hr.employment.stage'].create({
            'name': f'On-Boarding {uuid.uuid4().hex[:8]}',
            'code': f'TEST_ONBOARDING_{uuid.uuid4().hex[:8]}',
            'sequence': 5,
            'is_starting_stage': True,
            'company_ids': [(6, 0, [self.test_company.id])],
        })
        
        self.probation_stage = self.env['hr.employment.stage'].create({
            'name': f'Probation {uuid.uuid4().hex[:8]}',
            'code': f'TEST_PROBATION_{uuid.uuid4().hex[:8]}',
            'sequence': 10,
            'is_probation_stage': True,
            'company_ids': [(6, 0, [self.test_company.id])],
        })
        
        self.permanent_stage = self.env['hr.employment.stage'].create({
            'name': f'Permanent {uuid.uuid4().hex[:8]}',
            'code': f'TEST_PERMANENT_{uuid.uuid4().hex[:8]}',
            'sequence': 20,
            'is_permanent_stage': True,
            'company_ids': [(6, 0, [self.test_company.id])],
        })

    def test_01_create_basic_employment_stage(self):
        """Test creating a basic employment stage"""
        stage = self.env['hr.employment.stage'].create({
            'name': f'Test Stage {uuid.uuid4().hex[:8]}',
            'code': f'TEST_STAGE_{uuid.uuid4().hex[:8]}',
            'sequence': 15,
            'description': 'Test stage description',
            'company_ids': [(6, 0, [self.test_company.id])],
        })
        
        # Verify stage was created
        self.assertTrue(stage.exists())
        self.assertEqual(stage.name, f'Test Stage {stage.name.split()[-1]}')
        self.assertEqual(stage.sequence, 15)
        self.assertIn(self.test_company, stage.company_ids)

    def test_02_unique_code_constraint(self):
        """Test that stage codes must be unique"""
        # Create first stage
        stage1 = self.env['hr.employment.stage'].create({
            'name': f'Stage 1 {uuid.uuid4().hex[:8]}',
            'code': f'UNIQUE_CODE_{uuid.uuid4().hex[:8]}',
            'sequence': 10,
            'company_ids': [(6, 0, [self.test_company.id])],
        })
        
        # Try to create second stage with same code
        with self.assertRaises(ValidationError) as context:
            self.env['hr.employment.stage'].create({
                'name': f'Stage 2 {uuid.uuid4().hex[:8]}',
                'code': stage1.code,  # Same code
                'sequence': 20,
                'company_ids': [(6, 0, [self.test_company.id])],
            })
        
        # Check error message
        error_message = str(context.exception)
        self.assertIn('Stage code must be unique', error_message)

    def test_03_starting_stage_per_company_constraint(self):
        """Test that only one starting stage per company is allowed"""
        # Create first starting stage
        stage1 = self.env['hr.employment.stage'].create({
            'name': f'Starting Stage 1 {uuid.uuid4().hex[:8]}',
            'code': f'START1_{uuid.uuid4().hex[:8]}',
            'sequence': 5,
            'is_starting_stage': True,
            'company_ids': [(6, 0, [self.test_company.id])],
        })
        
        # Try to create second starting stage for same company
        with self.assertRaises(ValidationError) as context:
            self.env['hr.employment.stage'].create({
                'name': f'Starting Stage 2 {uuid.uuid4().hex[:8]}',
                'code': f'START2_{uuid.uuid4().hex[:8]}',
                'sequence': 6,
                'is_starting_stage': True,
                'company_ids': [(6, 0, [self.test_company.id])],
            })
        
        # Check error message
        error_message = str(context.exception)
        self.assertIn('already has a starting stage', error_message)

    def test_04_starting_stage_different_companies(self):
        """Test that different companies can have different starting stages"""
        # Create second company
        company2_name = f'Test Company 2 {uuid.uuid4().hex[:8]}'
        company2 = self.env['res.company'].create({
            'name': company2_name,
        })
        
        # Create starting stage for first company
        stage1 = self.env['hr.employment.stage'].create({
            'name': f'Starting Stage 1 {uuid.uuid4().hex[:8]}',
            'code': f'START1_{uuid.uuid4().hex[:8]}',
            'sequence': 5,
            'is_starting_stage': True,
            'company_ids': [(6, 0, [self.test_company.id])],
        })
        
        # Create starting stage for second company (should work)
        stage2 = self.env['hr.employment.stage'].create({
            'name': f'Starting Stage 2 {uuid.uuid4().hex[:8]}',
            'code': f'START2_{uuid.uuid4().hex[:8]}',
            'sequence': 5,
            'is_starting_stage': True,
            'company_ids': [(6, 0, [company2.id])],
        })
        
        # Both stages should exist
        self.assertTrue(stage1.exists())
        self.assertTrue(stage2.exists())
        self.assertTrue(stage1.is_starting_stage)
        self.assertTrue(stage2.is_starting_stage)

    def test_05_auto_progression_constraint(self):
        """Test that next stage must be set when auto progression is enabled"""
        with self.assertRaises(ValidationError) as context:
            self.env['hr.employment.stage'].create({
                'name': f'Auto Stage {uuid.uuid4().hex[:8]}',
                'code': f'AUTO_{uuid.uuid4().hex[:8]}',
                'sequence': 10,
                'auto_progression': True,
                'progression_days': 30,
                'next_stage_id': False,  # No next stage
                'company_ids': [(6, 0, [self.test_company.id])],
            })
        
        # Check error message
        error_message = str(context.exception)
        self.assertIn('Next stage must be set when auto progression is enabled', error_message)

    def test_06_auto_progression_with_next_stage(self):
        """Test that auto progression works with next stage set"""
        stage = self.env['hr.employment.stage'].create({
            'name': f'Auto Stage {uuid.uuid4().hex[:8]}',
            'code': f'AUTO_{uuid.uuid4().hex[:8]}',
            'sequence': 10,
            'auto_progression': True,
            'progression_days': 30,
            'next_stage_id': self.permanent_stage.id,
            'company_ids': [(6, 0, [self.test_company.id])],
        })
        
        # Verify stage was created
        self.assertTrue(stage.exists())
        self.assertTrue(stage.auto_progression)
        self.assertEqual(stage.next_stage_id, self.permanent_stage)

    def test_07_stage_sequence_ordering(self):
        """Test that stages are ordered by sequence"""
        # Create stages with different sequences
        stage1 = self.env['hr.employment.stage'].create({
            'name': f'Stage 1 {uuid.uuid4().hex[:8]}',
            'code': f'SEQ1_{uuid.uuid4().hex[:8]}',
            'sequence': 30,
            'company_ids': [(6, 0, [self.test_company.id])],
        })
        
        stage2 = self.env['hr.employment.stage'].create({
            'name': f'Stage 2 {uuid.uuid4().hex[:8]}',
            'code': f'SEQ2_{uuid.uuid4().hex[:8]}',
            'sequence': 10,
            'company_ids': [(6, 0, [self.test_company.id])],
        })
        
        stage3 = self.env['hr.employment.stage'].create({
            'name': f'Stage 3 {uuid.uuid4().hex[:8]}',
            'code': f'SEQ3_{uuid.uuid4().hex[:8]}',
            'sequence': 20,
            'company_ids': [(6, 0, [self.test_company.id])],
        })
        
        # Search stages and verify ordering
        stages = self.env['hr.employment.stage'].search([
            ('company_ids', 'in', self.test_company.id)
        ], order='sequence, id')
        
        # Should be ordered by sequence: 5, 10, 10, 20, 20, 30
        expected_sequences = [5, 10, 10, 20, 20, 30]
        actual_sequences = [stage.sequence for stage in stages]
        self.assertEqual(actual_sequences, expected_sequences)

    def test_08_stage_type_flags(self):
        """Test stage type flags"""
        # Test probation stage
        self.assertTrue(self.probation_stage.is_probation_stage)
        self.assertFalse(self.probation_stage.is_permanent_stage)
        self.assertFalse(self.probation_stage.is_termination_stage)
        
        # Test permanent stage
        self.assertTrue(self.permanent_stage.is_permanent_stage)
        self.assertFalse(self.permanent_stage.is_probation_stage)
        self.assertFalse(self.permanent_stage.is_termination_stage)
        
        # Test starting stage
        self.assertTrue(self.onboarding_stage.is_starting_stage)

    def test_09_stage_company_assignment(self):
        """Test stage company assignment"""
        # Create second company
        company2_name = f'Test Company 2 {uuid.uuid4().hex[:8]}'
        company2 = self.env['res.company'].create({
            'name': company2_name,
        })
        
        # Create stage assigned to both companies
        stage = self.env['hr.employment.stage'].create({
            'name': f'Multi Company Stage {uuid.uuid4().hex[:8]}',
            'code': f'MULTI_{uuid.uuid4().hex[:8]}',
            'sequence': 10,
            'company_ids': [(6, 0, [self.test_company.id, company2.id])],
        })
        
        # Verify stage is assigned to both companies
        self.assertIn(self.test_company, stage.company_ids)
        self.assertIn(company2, stage.company_ids)

    def test_10_stage_employee_count_computation(self):
        """Test stage employee count computation"""
        # Create employees in different stages
        employee1 = self.env['hr.employee'].create({
            'name': f'Employee 1 {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
            'employment_stage_id': self.onboarding_stage.id,
        })
        
        employee2 = self.env['hr.employee'].create({
            'name': f'Employee 2 {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
            'employment_stage_id': self.onboarding_stage.id,
        })
        
        employee3 = self.env['hr.employee'].create({
            'name': f'Employee 3 {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
            'employment_stage_id': self.probation_stage.id,
        })
        
        # Refresh computation
        self.onboarding_stage.invalidate_recordset(['employee_count'])
        self.probation_stage.invalidate_recordset(['employee_count'])
        
        # Verify employee counts
        self.assertEqual(self.onboarding_stage.employee_count, 2)
        self.assertEqual(self.probation_stage.employee_count, 1)

    def tearDown(self):
        """Clean up test data"""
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
        
        super(TestEmploymentStageFunctionality, self).tearDown()
