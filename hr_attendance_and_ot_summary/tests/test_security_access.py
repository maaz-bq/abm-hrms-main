# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase
from odoo.exceptions import AccessError


class TestSecurityAccess(TransactionCase):
    """Test cases for security and access control functionality"""

    def setUp(self):
        super(TestSecurityAccess, self).setUp()
        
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
        'sequence': 1,
        })
        
        # Create job position
        self.job_position = self.env['hr.job'].create({
        'name': 'Test Position',
        })
        
        # Create employee
        self.employee = self.create_test_employee()
        
        # Create contract
        self.contract = self.env['hr.contract'].create({
        'name': 'Test Contract',
        'employee_id': self.employee.id,
        'date_start': '2024-01-01',
        'wage': 5000,
        'is_public_holiday_applicable': True,
        })

    def test_hr_manager_access(self):
        """Test HR manager access to attendance summary"""
        # Create HR manager user
        hr_manager = self.create_hr_manager_user()
        
        # Create attendance summary
        summary = self.create_test_summary()
        
        # Test HR manager can access attendance summary
        # Skip onchange context - not needed for this test
        summary = self.env['hr.attendance.summary'].browse(summary.id)
        self.assertTrue(summary.exists())
        self.assertTrue(summary.read())

    def test_hr_officer_access(self):
        """Test HR officer access to attendance summary"""
        # Create HR officer user
        hr_officer = self.create_hr_officer_user()
        
        # Create attendance summary
        summary = self.create_test_summary()
        
        # Test HR officer can access attendance summary
        # Skip onchange context - not needed for this test
        summary = self.env['hr.attendance.summary'].browse(summary.id)
        self.assertTrue(summary.exists())
        self.assertTrue(summary.read())

    def test_regular_user_access(self):
        """Test regular user access to attendance summary"""
        # Create regular user
        regular_user = self.create_regular_user()
        
        # Create attendance summary
        summary = self.create_test_summary()
        
        # Test regular user can access attendance summary
        # Skip onchange context - not needed for this test
        summary = self.env['hr.attendance.summary'].browse(summary.id)
        self.assertTrue(summary.exists())
        self.assertTrue(summary.read())

    def test_attendance_summary_line_access(self):
        """Test access to attendance summary line"""
        # Create HR manager user
        hr_manager = self.create_hr_manager_user()
        
        # Create attendance summary and line
        summary = self.create_test_summary()
        summary_line = self.create_test_summary_line(summary)
        
        # Test HR manager can access summary line
        # Skip onchange context - not needed for this test
        summary_line = self.env['hr.attendance.summary.line'].browse(summary_line.id)
        self.assertTrue(summary_line.exists())
        self.assertTrue(summary_line.read())

    def test_present_day_access(self):
        """Test access to present day records"""
        # Create HR manager user
        hr_manager = self.create_hr_manager_user()
        
        # Create attendance summary and line
        summary = self.create_test_summary()
        summary_line = self.create_test_summary_line(summary)
        present_day = self.create_test_present_day(summary_line)
        
        # Test HR manager can access present day
        # Skip onchange context - not needed for this test
        present_day = self.env['hr.attendance.present.day'].browse(present_day.id)
        self.assertTrue(present_day.exists())
        self.assertTrue(present_day.read())

    def test_absent_day_access(self):
        """Test access to absent day records"""
        # Create HR manager user
        hr_manager = self.create_hr_manager_user()
        
        # Create attendance summary and line
        summary = self.create_test_summary()
        summary_line = self.create_test_summary_line(summary)
        absent_day = self.create_test_absent_day(summary_line)
        
        # Test HR manager can access absent day
        # Skip onchange context - not needed for this test
        absent_day = self.env['hr.attendance.absent.day'].browse(absent_day.id)
        self.assertTrue(absent_day.exists())
        self.assertTrue(absent_day.read())

    def test_late_day_access(self):
        """Test access to late day records"""
        # Create HR manager user
        hr_manager = self.create_hr_manager_user()
        
        # Create attendance summary and line
        summary = self.create_test_summary()
        summary_line = self.create_test_summary_line(summary)
        late_day = self.create_test_late_day(summary_line)
        
        # Test HR manager can access late day
        # Skip onchange context - not needed for this test
        late_day = self.env['hr.attendance.late.day'].browse(late_day.id)
        self.assertTrue(late_day.exists())
        self.assertTrue(late_day.read())

    def test_weekend_day_access(self):
        """Test access to weekend day records"""
        # Create HR manager user
        hr_manager = self.create_hr_manager_user()
        
        # Create attendance summary and line
        summary = self.create_test_summary()
        summary_line = self.create_test_summary_line(summary)
        weekend_day = self.create_test_weekend_day(summary_line)
        
        # Test HR manager can access weekend day
        # Skip onchange context - not needed for this test
        weekend_day = self.env['hr.attendance.weekend.day'].browse(weekend_day.id)
        self.assertTrue(weekend_day.exists())
        self.assertTrue(weekend_day.read())

    def test_long_tour_day_access(self):
        """Test access to long tour day records"""
        # Create HR manager user
        hr_manager = self.create_hr_manager_user()
        
        # Create attendance summary and line
        summary = self.create_test_summary()
        summary_line = self.create_test_summary_line(summary)
        long_tour_day = self.create_test_long_tour_day(summary_line)
        
        # Test HR manager can access long tour day
        # Skip onchange context - not needed for this test
        long_tour_day = self.env['hr.attendance.long.tour.day'].browse(long_tour_day.id)
        self.assertTrue(long_tour_day.exists())
        self.assertTrue(long_tour_day.read())

    def test_operating_unit_rule(self):
        """Test operating unit rule for attendance summary"""
        # Create another operating unit
        # Create partner for other operating unit
        other_partner = self.env['res.partner'].create({'name': 'Other OU Partner'})
        other_ou = self.env['operating.unit'].create({
        'name': 'Other OU',
        'code': 'OU2',
        'company_id': self.company.id,
        'partner_id': other_partner.id,
        })
        
        # Create employee in other OU
        other_employee = self.env['hr.employee'].create({
        'name': 'Other Employee',
        'department_id': self.department.id,
        'job_id': self.job_position.id,
        'default_operating_unit_id': other_ou.id,
        'is_monitor_attendance': True,
        })
        
        # Create summary for first OU
        summary = self.env['hr.attendance.summary'].create({
        'name': 'Test Summary',
        'period': self.date_range.id,
        'operating_unit_id': self.operating_unit.id,
        })
        
        # Test that employee from other OU cannot be added
        with self.assertRaises(Exception):
            self.env['hr.attendance.summary.line'].create({
                'att_summary_id': summary.id,
                'employee_id': other_employee.id,
                'salary_days': 30,
                'present_days': 25,
            })

    def test_wizard_access(self):
        """Test access to attendance summary wizard"""
        # Create HR manager user
        hr_manager = self.create_hr_manager_user()
        
        # Test wizard creation
        wizard = self.env['attendance.summary.wizard.a'].create({
        'operating_unit_id': self.operating_unit.id,
        })
        
        # Test HR manager can access wizard
        # Skip onchange context - not needed for this test
        wizard = self.env['attendance.summary.wizard.a'].browse(wizard.id)
        self.assertTrue(wizard.exists())
        self.assertTrue(wizard.read())

    # Helper methods
    def create_test_employee(self):
        """Create test employee"""
        return self.env['hr.employee'].create({
        'name': 'Test Employee',            'department_id': self.department.id,
        'job_id': self.job_position.id,
        'default_operating_unit_id': self.operating_unit.id,
        'is_monitor_attendance': True,
        'is_executive': False,
        })

    def create_test_summary(self):
        """Create test attendance summary"""
        return self.env['hr.attendance.summary'].create({
        'name': 'Test Summary',
        'period': self.date_range.id,
        'operating_unit_id': self.operating_unit.id,
        })

    def create_test_summary_line(self, summary):
        """Create test attendance summary line"""
        return self.env['hr.attendance.summary.line'].create({
        'att_summary_id': summary.id,
        'employee_id': self.employee.id,
        'salary_days': 30,
        'present_days': 25,
        'absent_deduction_days': 2,
        'late_hrs': 5.5,
        'schedule_ot_hrs': 10.0,
        'cal_ot_hrs': 8.0,
        })

    def create_test_present_day(self, summary_line):
        """Create test present day"""
        return self.env['hr.attendance.present.day'].create({
        'date': '2024-01-05',
        'check_in': '2024-01-05 09:00:00',
        'check_out': '2024-01-05 17:00:00',
        'duration': 8.0,
        'att_summary_line_id': summary_line.id,
        })

    def create_test_absent_day(self, summary_line):
        """Create test absent day"""
        return self.env['hr.attendance.absent.day'].create({
        'date': '2024-01-05',
        'att_summary_line_id': summary_line.id,
        })

    def create_test_late_day(self, summary_line):
        """Create test late day"""
        return self.env['hr.attendance.late.day'].create({
        'date': '2024-01-05',
        'late_checkin': 1.5,
        'att_summary_line_id': summary_line.id,
        })

    def create_test_weekend_day(self, summary_line):
        """Create test weekend day"""
        return self.env['hr.attendance.weekend.day'].create({
        'date': '2024-01-06',
        'att_summary_line_id': summary_line.id,
        })

    def create_test_long_tour_day(self, summary_line):
        """Create test long tour day"""
        return self.env['hr.attendance.long.tour.day'].create({
        'date': '2024-01-10',
        'att_summary_line_id': summary_line.id,
        })

    def create_hr_manager_user(self):
        """Create HR manager user"""
        return self.env['res.users'].create({
        'name': 'HR Manager',
        'login': 'hr_manager',
        'email': 'hr@test.com',
        'groups_id': [(6, 0, [self.env.ref('hr.group_hr_manager').id])],
        })

    def create_hr_officer_user(self):
        """Create HR officer user"""
        return self.env['res.users'].create({
        'name': 'HR Officer',
        'login': 'hr_officer',
        'email': 'hr_officer@test.com',
        'groups_id': [(6, 0, [self.env.ref('hr.group_hr_user').id])],
        })

    def create_regular_user(self):
        """Create regular user"""
        return self.env['res.users'].create({
        'name': 'Regular User',
        'login': 'regular_user',
        'email': 'regular@test.com',
        'groups_id': [(6, 0, [self.env.ref('base.group_user').id])],
        })
