# -*- coding: utf-8 -*-

from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError, UserError
from odoo.tests import tagged
from datetime import date, timedelta
import logging
import uuid

_logger = logging.getLogger(__name__)


@tagged('post_install', '-at_install')
class TestEmployeeStageManagement(TransactionCase):
    """Test cases for employee stage management functionality"""

    def setUp(self):
        """Set up test data"""
        super(TestEmployeeStageManagement, self).setUp()
        
        # Create test company with unique name to avoid conflicts
        company_name = f'Test Company {uuid.uuid4().hex[:8]}'
        self.test_company = self.env['res.company'].create({
            'name': company_name,
        })
        
        # Search for existing stages or create new ones with unique codes
        # Note: On-Boarding is now the starting stage (sequence 5)
        self.onboarding_stage = self.env['hr.employment.stage'].search([
            ('code', '=', 'ONBOARDING')
        ], limit=1)
        
        if not self.onboarding_stage:
            self.onboarding_stage = self.env['hr.employment.stage'].create({
                'name': f'On-Boarding {uuid.uuid4().hex[:8]}',
                'code': f'ONBOARDING_{uuid.uuid4().hex[:8]}',
                'sequence': 5,
                'is_starting_stage': True,
                'is_probation_stage': False,
                'is_permanent_stage': False,
                'is_termination_stage': False,
                'auto_progression': True,
                'progression_days': 7,
                'company_ids': [(6, 0, [self.test_company.id])],
            })
        else:
            # Update existing stage to be starting stage for our test company
            self.onboarding_stage.write({
                'is_starting_stage': True,
                'company_ids': [(4, self.test_company.id)],
            })
        
        # Create probation stage
        self.probation_stage = self.env['hr.employment.stage'].search([
            ('code', '=', 'PROBATION')
        ], limit=1)
        
        if not self.probation_stage:
            self.probation_stage = self.env['hr.employment.stage'].create({
                'name': f'Probation {uuid.uuid4().hex[:8]}',
                'code': f'PROBATION_{uuid.uuid4().hex[:8]}',
                'sequence': 10,
                'is_starting_stage': False,
                'is_probation_stage': True,
                'is_permanent_stage': False,
                'is_termination_stage': False,
                'auto_progression': True,
                'progression_days': 90,
                'company_ids': [(6, 0, [self.test_company.id])],
            })
        else:
            # Update existing stage for our test company
            self.probation_stage.write({
                'is_probation_stage': True,
                'company_ids': [(4, self.test_company.id)],
            })
        
        # Create permanent stage
        self.permanent_stage = self.env['hr.employment.stage'].search([
            ('code', '=', 'PERMANENT')
        ], limit=1)
        
        if not self.permanent_stage:
            self.permanent_stage = self.env['hr.employment.stage'].create({
                'name': f'Permanent {uuid.uuid4().hex[:8]}',
                'code': f'PERMANENT_{uuid.uuid4().hex[:8]}',
                'sequence': 20,
                'is_starting_stage': False,
                'is_probation_stage': False,
                'is_permanent_stage': True,
                'is_termination_stage': False,
                'auto_progression': False,
                'company_ids': [(6, 0, [self.test_company.id])],
            })
        else:
            # Update existing stage for our test company
            self.permanent_stage.write({
                'is_permanent_stage': True,
                'company_ids': [(4, self.test_company.id)],
            })
        
        # Create notice period stage
        self.notice_stage = self.env['hr.employment.stage'].search([
            ('code', '=', 'NOTICE')
        ], limit=1)
        
        if not self.notice_stage:
            self.notice_stage = self.env['hr.employment.stage'].create({
                'name': f'Notice Period {uuid.uuid4().hex[:8]}',
                'code': f'NOTICE_{uuid.uuid4().hex[:8]}',
                'sequence': 30,
                'is_starting_stage': False,
                'is_probation_stage': False,
                'is_permanent_stage': False,
                'is_termination_stage': False,
                'auto_progression': True,
                'progression_days': 30,
                'company_ids': [(6, 0, [self.test_company.id])],
            })
        else:
            # Update existing stage for our test company
            self.notice_stage.write({
                'company_ids': [(4, self.test_company.id)],
            })
        
        # Create terminated stage
        self.terminated_stage = self.env['hr.employment.stage'].search([
            ('code', '=', 'TERMINATED')
        ], limit=1)
        
        if not self.terminated_stage:
            self.terminated_stage = self.env['hr.employment.stage'].create({
                'name': f'Terminated {uuid.uuid4().hex[:8]}',
                'code': f'TERMINATED_{uuid.uuid4().hex[:8]}',
                'sequence': 40,
                'is_starting_stage': False,
                'is_probation_stage': False,
                'is_permanent_stage': False,
                'is_termination_stage': True,
                'auto_progression': False,
                'company_ids': [(6, 0, [self.test_company.id])],
            })
        else:
            # Update existing stage for our test company
            self.terminated_stage.write({
                'is_termination_stage': True,
                'company_ids': [(4, self.test_company.id)],
            })
        
        # Set up stage progression chain
        self.onboarding_stage.write({'next_stage_id': self.probation_stage.id})
        self.probation_stage.write({'next_stage_id': self.permanent_stage.id})
        self.notice_stage.write({'next_stage_id': self.terminated_stage.id})

    def test_01_automatic_starting_stage_assignment(self):
        """Test that new employees automatically get the starting stage"""
        # Create a new employee without specifying stage
        employee = self.env['hr.employee'].create({
            'name': f'Test Employee {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
        })
        
        # Verify employee got the starting stage
        self.assertEqual(employee.employment_stage_id, self.onboarding_stage)
        self.assertEqual(employee.initial_employment_date, date.today())
        
        # Verify employment history was created
        history = self.env['hr.employment.stage.history'].search([
            ('employee_id', '=', employee.id),
            ('is_current', '=', True)
        ])
        self.assertTrue(history)
        self.assertEqual(history.employment_stage_id, self.onboarding_stage)
        self.assertEqual(history.change_type, 'initial')

    def test_02_manual_stage_assignment_override(self):
        """Test that manually assigned stage overrides automatic assignment"""
        # Create employee with manual stage assignment
        employee = self.env['hr.employee'].create({
            'name': f'Test Employee {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
            'employment_stage_id': self.permanent_stage.id,
        })
        
        # Verify employee got the manually assigned stage
        self.assertEqual(employee.employment_stage_id, self.permanent_stage)
        self.assertEqual(employee.employment_stage_change_date, date.today())
        
        # Verify employment history was created
        history = self.env['hr.employment.stage.history'].search([
            ('employee_id', '=', employee.id),
            ('is_current', '=', True)
        ])
        self.assertTrue(history)
        self.assertEqual(history.employment_stage_id, self.permanent_stage)
        self.assertEqual(history.change_type, 'initial')

    def test_03_employee_without_starting_stage_company(self):
        """Test employee creation when company has no starting stage"""
        # Create company without starting stage
        company_no_stage = self.env['res.company'].create({
            'name': f'Company No Stage {uuid.uuid4().hex[:8]}',
        })
        
        # Create employee in company without starting stage
        employee = self.env['hr.employee'].create({
            'name': f'Test Employee {uuid.uuid4().hex[:8]}',
            'company_id': company_no_stage.id,
        })
        
        # Verify employee has no stage assigned
        self.assertFalse(employee.employment_stage_id)
        self.assertEqual(employee.initial_employment_date, date.today())

    def test_04_company_without_starting_stage_no_assignment(self):
        """Test that no stage is assigned when company has no starting stage"""
        # Create company without any stages
        company_no_stages = self.env['res.company'].create({
            'name': f'Company No Stages {uuid.uuid4().hex[:8]}',
        })
        
        # Create employee
        employee = self.env['hr.employee'].create({
            'name': f'Test Employee {uuid.uuid4().hex[:8]}',
            'company_id': company_no_stages.id,
        })
        
        # Verify no stage assignment
        self.assertFalse(employee.employment_stage_id)
        self.assertFalse(employee.employment_stage_change_date)

    def test_05_employment_history_count_computation(self):
        """Test employment history count computation"""
        # Create employee
        employee = self.env['hr.employee'].create({
            'name': f'Test Employee {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
        })
        
        # Verify initial history count
        self.assertEqual(employee.employment_history_count, 1)
        
        # Create additional history record
        self.env['hr.employment.stage.history'].create({
            'employee_id': employee.id,
            'employment_stage_id': self.probation_stage.id,
            'effective_date': date.today(),
            'is_current': False,
            'change_type': 'manual',
            'change_reason': 'Test history',
        })
        
        # Verify updated count
        employee.refresh()
        self.assertEqual(employee.employment_history_count, 2)

    def test_06_days_in_current_stage_computation(self):
        """Test days in current stage computation"""
        # Create employee with stage change date in the past
        past_date = date.today() - timedelta(days=15)
        employee = self.env['hr.employee'].create({
            'name': f'Test Employee {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
            'employment_stage_id': self.onboarding_stage.id,
            'employment_stage_change_date': past_date,
        })
        
        # Verify days in current stage
        self.assertEqual(employee.days_in_current_stage, 15)
        
        # Update stage change date
        employee.write({'employment_stage_change_date': date.today()})
        self.assertEqual(employee.days_in_current_stage, 0)

    def test_07_get_available_stages_functionality(self):
        """Test get_available_stages functionality"""
        # Create employee
        employee = self.env['hr.employee'].create({
            'name': f'Test Employee {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
        })
        
        # Get available stages
        available_stages = employee.get_available_stages()
        
        # Verify stages are available
        self.assertIn(self.onboarding_stage, available_stages)
        self.assertIn(self.probation_stage, available_stages)
        self.assertIn(self.permanent_stage, available_stages)
        self.assertIn(self.notice_stage, available_stages)
        self.assertIn(self.terminated_stage, available_stages)

    def test_08_get_next_stage_functionality(self):
        """Test get_next_stage functionality"""
        # Create employee in onboarding stage
        employee = self.env['hr.employee'].create({
            'name': f'Test Employee {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
            'employment_stage_id': self.onboarding_stage.id,
        })
        
        # Get next stage
        next_stage = employee.get_next_stage()
        
        # Verify next stage
        self.assertEqual(next_stage, self.probation_stage)

    def test_09_stage_change_wizard_action(self):
        """Test stage change wizard action"""
        # Create employee
        employee = self.env['hr.employee'].create({
            'name': f'Test Employee {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
        })
        
        # Test action
        action = employee.action_change_employment_stage()
        
        # Verify action structure
        self.assertEqual(action['type'], 'ir.actions.act_window')
        self.assertEqual(action['res_model'], 'hr.employment.stage.change.wizard')
        self.assertEqual(action['context']['default_employee_id'], employee.id)

    def test_10_view_employment_history_action(self):
        """Test view employment history action"""
        # Create employee
        employee = self.env['hr.employee'].create({
            'name': f'Test Employee {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
        })
        
        # Test action
        action = employee.action_view_employment_history()
        
        # Verify action structure
        self.assertEqual(action['type'], 'ir.actions.act_window')
        self.assertEqual(action['res_model'], 'hr.employment.stage.history')
        self.assertIn(('employee_id', '=', employee.id), action['domain'])

    def test_11_approve_stage_change_functionality(self):
        """Test approve stage change functionality"""
        # Create employee
        employee = self.env['hr.employee'].create({
            'name': f'Test Employee {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
        })
        
        # Set pending stage change
        employee.write({
            'stage_change_pending': True,
            'pending_stage_id': self.permanent_stage.id,
            'pending_effective_date': date.today(),
            'pending_change_reason': 'Test approval',
        })
        
        # Approve stage change
        result = employee.action_approve_stage_change()
        
        # Verify approval
        self.assertTrue(result)
        self.assertEqual(employee.employment_stage_id, self.permanent_stage)
        self.assertFalse(employee.stage_change_pending)
        
        # Verify history was created
        history = self.env['hr.employment.stage.history'].search([
            ('employee_id', '=', employee.id),
            ('is_current', '=', True)
        ])
        self.assertEqual(history.employment_stage_id, self.permanent_stage)

    def test_12_reject_stage_change_functionality(self):
        """Test reject stage change functionality"""
        # Create employee
        employee = self.env['hr.employee'].create({
            'name': f'Test Employee {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
        })
        
        # Set pending stage change
        employee.write({
            'stage_change_pending': True,
            'pending_stage_id': self.permanent_stage.id,
            'pending_effective_date': date.today(),
            'pending_change_reason': 'Test rejection',
        })
        
        # Reject stage change
        result = employee.action_reject_stage_change()
        
        # Verify rejection
        self.assertTrue(result)
        self.assertNotEqual(employee.employment_stage_id, self.permanent_stage)
        self.assertFalse(employee.stage_change_pending)
        self.assertFalse(employee.pending_stage_id)

    def test_13_approve_stage_change_error_no_pending(self):
        """Test error when approving stage change with no pending change"""
        # Create employee
        employee = self.env['hr.employee'].create({
            'name': f'Test Employee {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
        })
        
        # Try to approve without pending change
        with self.assertRaises(UserError) as context:
            employee.action_approve_stage_change()
        
        # Verify error message
        self.assertIn('No pending stage change to approve', str(context.exception))

    def test_14_reject_stage_change_error_no_pending(self):
        """Test error when rejecting stage change with no pending change"""
        # Create employee
        employee = self.env['hr.employee'].create({
            'name': f'Test Employee {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
        })
        
        # Try to reject without pending change
        with self.assertRaises(UserError) as context:
            employee.action_reject_stage_change()
        
        # Verify error message
        self.assertIn('No pending stage change to reject', str(context.exception))

    def test_15_cron_job_stage_progression(self):
        """Test cron job stage progression"""
        # Create employee in onboarding stage with progression date in past
        past_date = date.today() - timedelta(days=10)
        employee = self.env['hr.employee'].create({
            'name': f'Test Employee {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
            'employment_stage_id': self.onboarding_stage.id,
            'employment_stage_change_date': past_date,
            'next_stage_effective_date': past_date,
        })
        
        # Run cron job
        self.env['hr.employee']._cron_process_stage_progression()
        
        # Verify stage progression
        employee.refresh()
        self.assertEqual(employee.employment_stage_id, self.probation_stage)

    def test_16_onboarding_to_probation_progression(self):
        """Test specific onboarding to probation progression"""
        # Create employee in onboarding stage
        employee = self.env['hr.employee'].create({
            'name': f'Test Employee {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
            'employment_stage_id': self.onboarding_stage.id,
            'employment_stage_change_date': date.today() - timedelta(days=8),
            'next_stage_effective_date': date.today() - timedelta(days=1),
        })
        
        # Run cron job
        self.env['hr.employee']._cron_process_stage_progression()
        
        # Verify progression to probation
        employee.refresh()
        self.assertEqual(employee.employment_stage_id, self.probation_stage)
        self.assertEqual(employee.employment_stage_change_date, date.today() - timedelta(days=1))

    def test_17_stage_sequence_verification(self):
        """Test that stage sequence is properly maintained"""
        # Verify stage sequences
        self.assertEqual(self.onboarding_stage.sequence, 5)
        self.assertEqual(self.probation_stage.sequence, 10)
        self.assertEqual(self.permanent_stage.sequence, 20)
        self.assertEqual(self.notice_stage.sequence, 30)
        self.assertEqual(self.terminated_stage.sequence, 40)
        
        # Verify progression chain
        self.assertEqual(self.onboarding_stage.next_stage_id, self.probation_stage)
        self.assertEqual(self.probation_stage.next_stage_id, self.permanent_stage)
        self.assertEqual(self.notice_stage.next_stage_id, self.terminated_stage)

    def test_18_starting_stage_verification(self):
        """Test that only one starting stage exists per company"""
        # Verify onboarding is starting stage
        self.assertTrue(self.onboarding_stage.is_starting_stage)
        
        # Verify other stages are not starting stages
        self.assertFalse(self.probation_stage.is_starting_stage)
        self.assertFalse(self.permanent_stage.is_starting_stage)
        self.assertFalse(self.notice_stage.is_starting_stage)
        self.assertFalse(self.terminated_stage.is_starting_stage)

    def test_19_manual_stage_assignment_to_onboarding(self):
        """Test manual assignment to onboarding stage"""
        # Create employee with manual onboarding assignment
        employee = self.env['hr.employee'].create({
            'name': f'Test Employee {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
            'employment_stage_id': self.onboarding_stage.id,
        })
        
        # Verify assignment
        self.assertEqual(employee.employment_stage_id, self.onboarding_stage)
        self.assertEqual(employee.employment_stage_change_date, date.today())
        
        # Verify history
        history = self.env['hr.employment.stage.history'].search([
            ('employee_id', '=', employee.id),
            ('is_current', '=', True)
        ])
        self.assertEqual(history.employment_stage_id, self.onboarding_stage)

    def test_20_stage_progression_chain_verification(self):
        """Test complete stage progression chain"""
        # Create employee
        employee = self.env['hr.employee'].create({
            'name': f'Test Employee {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
        })
        
        # Verify initial stage
        self.assertEqual(employee.employment_stage_id, self.onboarding_stage)
        
        # Simulate progression through stages
        stages = [self.onboarding_stage, self.probation_stage, self.permanent_stage]
        for i, stage in enumerate(stages):
            if i > 0:  # Skip first stage (already assigned)
                # Create stage change
                self.env['hr.employment.stage.history'].create_stage_change(
                    employee,
                    stage,
                    date.today() + timedelta(days=i),
                    f'Progression to {stage.name}',
                    'automatic'
                )
                employee.write({'employment_stage_id': stage.id})
            
            # Verify current stage
            employee.refresh()
            self.assertEqual(employee.employment_stage_id, stage)

    def tearDown(self):
        """Clean up test data"""
        # Clean up employees
        employees = self.env['hr.employee'].search([('company_id', '=', self.test_company.id)])
        if employees:
            employees.unlink()
        
        # Clean up employment history
        history_records = self.env['hr.employment.stage.history'].search([
            ('employee_id.company_id', '=', self.test_company.id)
        ])
        if history_records:
            history_records.unlink()
        
        # Clean up stages (only if they were created by us)
        if hasattr(self, 'onboarding_stage') and self.onboarding_stage.exists():
            if self.onboarding_stage.code.startswith('ONBOARDING_'):
                self.onboarding_stage.unlink()
        
        if hasattr(self, 'probation_stage') and self.probation_stage.exists():
            if self.probation_stage.code.startswith('PROBATION_'):
                self.probation_stage.unlink()
        
        if hasattr(self, 'permanent_stage') and self.permanent_stage.exists():
            if self.permanent_stage.code.startswith('PERMANENT_'):
                self.permanent_stage.unlink()
        
        if hasattr(self, 'notice_stage') and self.notice_stage.exists():
            if self.notice_stage.code.startswith('NOTICE_'):
                self.notice_stage.unlink()
        
        if hasattr(self, 'terminated_stage') and self.terminated_stage.exists():
            if self.terminated_stage.code.startswith('TERMINATED_'):
                self.terminated_stage.unlink()
        
        # Clean up company
        if self.test_company.exists():
            self.test_company.unlink()
        
        super(TestEmployeeStageManagement, self).tearDown()
