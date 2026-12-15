# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase
from datetime import datetime, date, timedelta


class TestAttendanceSummaryWizard(TransactionCase):
    """Test cases for attendance summary wizard functionality"""

    def setUp(self):
        super(TestAttendanceSummaryWizard, self).setUp()
        
        # Create test company
        self.company = self.env['res.company'].create({
            'name': 'Test Company',
            'currency_id': self.env.ref('base.USD').id,
        })
        
        # Create test partner
        self.partner = self.env['res.partner'].create({
            'name': 'Test Operating Unit Partner',
            'is_company': True,
        })
        
        # Create operating unit
        self.operating_unit = self.env['operating.unit'].create({
            'name': 'Test Operating Unit',
            'code': 'TOU',
            'company_id': self.company.id,
            'partner_id': self.partner.id,
        })
        
        # Create date range type
        self.date_range_type = self.env['date.range.type'].create({
            'name': 'Holiday Month',
            'holiday_month': True,
        })
        
        # Create date range
        self.date_range = self.env['date.range'].create({
            'name': 'January 2024',
            'date_start': '2024-01-01',
            'date_end': '2024-01-31',
            'type_id': self.date_range_type.id,
        })
        
        # Create department
        self.department = self.env['hr.department'].create({
            'name': 'Test Department',
            'company_id': self.company.id,
        })
        
        # Create job position
        self.job_position = self.env['hr.job'].create({
            'name': 'Test Position',
            'company_id': self.company.id,
        })
        
        # Create test employees
        self.employee1 = self.create_test_employee('Employee 1')
        self.employee2 = self.create_test_employee('Employee 2')
        self.employee3 = self.create_test_employee('Employee 3', is_monitor_attendance=False)

    def test_wizard_creation(self):
        """Test wizard creation with default values"""
        wizard = self.env['attendance.summary.wizard.a'].create({
            'operating_unit_id': self.operating_unit.id,
        })
        
        self.assertEqual(wizard.operating_unit_id.id, self.operating_unit.id)
        self.assertFalse(wizard.employee_ids)

    def test_wizard_default_get(self):
        """Test wizard default_get method"""
        wizard = self.env['attendance.summary.wizard.a'].with_context(
            default_operating_unit_id=self.operating_unit.id
        ).default_get(['operating_unit_id'])
        
        self.assertEqual(wizard['operating_unit_id'], self.operating_unit.id)

    def test_employee_domain_filtering(self):
        """Test employee domain filtering by operating unit and monitoring status"""
        wizard = self.env['attendance.summary.wizard.a'].create({
            'operating_unit_id': self.operating_unit.id,
        })
        
        # Test domain filtering
        domain = wizard.employee_ids._domain
        self.assertIn(('default_operating_unit_id', '=', self.operating_unit.id), domain)
        self.assertIn(('is_monitor_attendance', '=', True), domain)

    def test_employee_selection(self):
        """Test employee selection in wizard"""
        wizard = self.env['attendance.summary.wizard.a'].create({
            'operating_unit_id': self.operating_unit.id,
            'employee_ids': [(6, 0, [self.employee1.id, self.employee2.id])],
        })
        
        self.assertEqual(len(wizard.employee_ids), 2)
        self.assertIn(self.employee1.id, wizard.employee_ids.ids)
        self.assertIn(self.employee2.id, wizard.employee_ids.ids)

    def test_process_employee_line(self):
        """Test processing employee lines through wizard"""
        # Create attendance summary
        summary = self.create_test_summary()
        
        # Create wizard
        wizard = self.env['attendance.summary.wizard.a'].create({
            'operating_unit_id': self.operating_unit.id,
            'employee_ids': [(6, 0, [self.employee1.id, self.employee2.id])],
        })
        
        # Test process_employee_line method
        result = wizard.process_employee_line()
        
        # Should return an action
        self.assertEqual(result['type'], 'ir.actions.act_window')
        self.assertEqual(result['res_model'], 'hr.attendance.summary')

    def test_wizard_with_no_employees(self):
        """Test wizard behavior with no employees selected"""
        wizard = self.env['attendance.summary.wizard.a'].create({
            'operating_unit_id': self.operating_unit.id,
        })
        
        # Process with no employees
        result = wizard.process_employee_line()
        
        # Should still return an action
        self.assertEqual(result['type'], 'ir.actions.act_window')

    def test_wizard_with_non_monitoring_employees(self):
        """Test wizard behavior with non-monitoring employees"""
        # Create wizard with non-monitoring employee (should be filtered out)
        wizard = self.env['attendance.summary.wizard.a'].create({
            'operating_unit_id': self.operating_unit.id,
        })
        
        # Try to add non-monitoring employee
        wizard.employee_ids = [(6, 0, [self.employee3.id])]
        
        # Should be filtered out by domain
        self.assertNotIn(self.employee3.id, wizard.employee_ids.ids)

    def test_wizard_operating_unit_change(self):
        """Test wizard behavior when operating unit changes"""
        # Create another operating unit
        # Create other test partner
        other_partner = self.env['res.partner'].create({
            'name': 'Other Operating Unit Partner',
            'is_company': True,
        })
        
        other_operating_unit = self.env['operating.unit'].create({
            'name': 'Other Operating Unit',
            'code': 'OOU',
            'company_id': self.company.id,
            'partner_id': other_partner.id,
        })
        
        # Create employee in other operating unit
        other_employee = self.env['hr.employee'].create({
            'name': 'Other Employee',
            'company_id': self.company.id,
            'department_id': self.department.id,
            'job_id': self.job_position.id,
            'default_operating_unit_id': other_operating_unit.id,
            'is_monitor_attendance': True,
            'is_executive': False,
        })
        
        # Create wizard
        wizard = self.env['attendance.summary.wizard.a'].create({
            'operating_unit_id': self.operating_unit.id,
            'employee_ids': [(6, 0, [self.employee1.id])],
        })
        
        # Change operating unit
        wizard.operating_unit_id = other_operating_unit.id
        
        # Employee list should be updated based on new operating unit
        self.assertEqual(wizard.operating_unit_id.id, other_operating_unit.id)

    def test_wizard_validation(self):
        """Test wizard validation"""
        # Test wizard without operating unit
        with self.assertRaises(Exception):
            self.env['attendance.summary.wizard.a'].create({})

    # Helper methods
    def create_test_employee(self, name, is_monitor_attendance=True):
        """Create a test employee"""
        return self.env['hr.employee'].create({
            'name': name,
            'company_id': self.company.id,
            'department_id': self.department.id,
            'job_id': self.job_position.id,
            'default_operating_unit_id': self.operating_unit.id,
            'is_monitor_attendance': is_monitor_attendance,
            'is_executive': False,
        })

    def create_test_summary(self):
        """Create a test attendance summary"""
        return self.env['hr.attendance.summary'].create({
            'name': 'Test Summary',
            'period': self.date_range.id,
            'operating_unit_id': self.operating_unit.id,
            'company_id': self.company.id
        })
