# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase
from odoo.exceptions import UserError, ValidationError
from datetime import datetime, date, timedelta


class TestAttendanceSummary(TransactionCase):
    """Test cases for HR Attendance Summary functionality"""

    def setUp(self):
        super(TestAttendanceSummary, self).setUp()
        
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
        self.employee = self.env['hr.employee'].create({
            'name': 'Test Employee',            'department_id': self.department.id,
            'job_id': self.job_position.id,
            'default_operating_unit_id': self.operating_unit.id,
            'is_monitor_attendance': True,
            'is_executive': False,
        })
        
        # Create contract
        self.contract = self.env['hr.contract'].create({
            'name': 'Test Contract',
            'employee_id': self.employee.id,
            'date_start': '2024-01-01',
            'wage': 5000,
            'is_public_holiday_applicable': True,
        })

    def test_create_attendance_summary(self):
        """Test creating attendance summary"""
        summary = self.env['hr.attendance.summary'].create({
            'name': 'Test Summary',
            'period': self.date_range.id,
            'operating_unit_id': self.operating_unit.id,
        })
        
        self.assertEqual(summary.name, 'Test Summary')
        self.assertEqual(summary.state, 'draft')
        self.assertEqual(summary.operating_unit_id.id, self.operating_unit.id)

    def test_attendance_summary_state_transitions(self):
        """Test state transitions: draft -> confirmed -> approved"""
        summary = self.create_test_summary()
        
        # Test draft to confirmed
        summary.action_confirm()
        self.assertEqual(summary.state, 'confirmed')
        
        # Test confirmed to approved
        summary.action_done()
        self.assertEqual(summary.state, 'approved')
        
        # Test approved to draft
        summary.action_draft()
        self.assertEqual(summary.state, 'draft')

    def test_delete_non_draft_summary(self):
        """Test that non-draft summaries cannot be deleted"""
        summary = self.create_test_summary()
        summary.action_confirm()
        
        with self.assertRaises(UserError):
            summary.unlink()

    def test_attendance_summary_line_creation(self):
        """Test creating attendance summary line"""
        summary = self.create_test_summary()
        summary_line = self.create_test_summary_line(summary)
        
        self.assertEqual(summary_line.employee_id.id, self.employee.id)
        self.assertEqual(summary_line.att_summary_id.id, summary.id)
        self.assertEqual(summary_line.state, 'draft')

    def test_attendance_summary_validation(self):
        """Test attendance summary validation"""
        # Test required fields validation
        with self.assertRaises(ValidationError):
            self.env['hr.attendance.summary'].create({})
        
        # Create a date range for the period
        date_range = self.env['date.range'].create({
            'name': 'Test Period',
            'date_start': '2024-01-01',
            'date_end': '2024-01-31',
            'type_id': self.env.ref('date_range.date_range_month').id,
        })
        
        # operating_unit_id is optional (stored for reporting), so creation should succeed without it
        summary = self.env['hr.attendance.summary'].create({
            'name': 'Test Summary',
            'period': date_range.id,
        })
        self.assertEqual(summary.name, 'Test Summary')

    def test_attendance_summary_line_computed_fields(self):
        """Test computed fields in attendance summary line"""
        summary = self.create_test_summary()
        summary_line = self.create_test_summary_line(summary)
        
        # Test absent days count
        self.create_test_absent_days(summary_line, 3)
        summary_line._set_absent_days_count()
        self.assertEqual(summary_line.absent_days_count, 3)
        
        # Test late days count
        self.create_test_late_days(summary_line, 2)
        summary_line._set_late_days_count()
        self.assertEqual(summary_line.late_days_count, 2)

    def test_attendance_summary_line_regeneration(self):
        """Test regenerating attendance summary line"""
        summary = self.create_test_summary()
        summary_line = self.create_test_summary_line(summary)
        
        result = summary_line.action_regenerate()
        self.assertEqual(result['res_model'], 'hr.attendance.summary')
        self.assertEqual(result['res_id'], summary.id)

    def test_working_hours_computation(self):
        """Test working hours computation"""
        summary = self.create_test_summary()
        summary_line = self.create_test_summary_line(summary)
        
        # Create present days with specific hours
        self.create_test_present_days(summary_line, 2, 8.0)
        summary_line._compute_working_hours()
        
        # Should calculate total working hours from present days
        self.assertGreater(summary_line.working_hours, 0)

    def test_working_schedule_hours_computation(self):
        """Test working schedule hours computation"""
        summary = self.create_test_summary()
        summary_line = self.create_test_summary_line(summary)
        
        # Create present days with schedule hours
        self.create_test_present_days_with_schedule(summary_line, 2, 8.0)
        summary_line._compute_working_schedule_hours()
        
        # Should calculate total schedule hours
        self.assertGreater(summary_line.working_schedule_hours, 0)

    def test_overwork_percentage_computation(self):
        """Test overwork percentage computation"""
        summary = self.create_test_summary()
        summary_line = self.create_test_summary_line(summary)
        
        # Set working hours and schedule hours
        summary_line.working_hours = 45.0
        summary_line.working_schedule_hours = 40.0
        summary_line._compute_over_work_percentage()
        
        # Should calculate 12.5% overwork
        self.assertEqual(summary_line.over_work_percentage, 12.5)

    def test_late_penalty_applicability(self):
        """Test late penalty applicability computation"""
        summary = self.create_test_summary()
        summary_line = self.create_test_summary_line(summary)
        
        # Test with deduction days
        summary_line.deduction_days = 2
        summary_line._compute_is_late_penalty_applicable()
        self.assertTrue(summary_line.is_late_penalty_applicable)
        
        # Test without deduction days
        summary_line.deduction_days = 0
        summary_line._compute_is_late_penalty_applicable()
        self.assertFalse(summary_line.is_late_penalty_applicable)

    def test_redmin_override_logic(self):
        """Test Redmin override logic for late penalty"""
        summary = self.create_test_summary()
        summary_line = self.create_test_summary_line(summary)
        
        # Create late days
        self.create_test_late_days(summary_line, 1)
        summary_line.late_days_count = 1
        
        # Test with high overwork percentage (should waive penalty)
        summary_line.over_work_percentage = 15.0
        summary_line._compute_is_late_penalty_applicable()
        self.assertFalse(summary_line.is_late_penalty_applicable)
        
        # Test with low overwork percentage (should apply penalty)
        summary_line.over_work_percentage = 5.0
        summary_line._compute_is_late_penalty_applicable()
        self.assertTrue(summary_line.is_late_penalty_applicable)

    def test_attendance_summary_line_mail_tracking(self):
        """Test mail tracking functionality"""
        summary = self.create_test_summary()
        summary_line = self.create_test_summary_line(summary)
        
        # Test that mail tracking is inherited
        self.assertTrue(hasattr(summary_line, 'message_ids'))
        self.assertTrue(hasattr(summary_line, 'message_follower_ids'))

    def test_attendance_summary_line_department_relation(self):
        """Test department relationship"""
        summary = self.create_test_summary()
        summary_line = self.create_test_summary_line(summary)
        
        # Test that department is automatically set from employee
        self.assertEqual(summary_line.department_id.id, self.employee.department_id.id)

    def test_attendance_summary_line_state_sync(self):
        """Test that summary line state syncs with summary state"""
        summary = self.create_test_summary()
        summary_line = self.create_test_summary_line(summary)
        
        # Test state sync on confirm
        summary.action_confirm()
        self.assertEqual(summary_line.state, 'confirmed')
        
        # Test state sync on approve
        summary.action_done()
        self.assertEqual(summary_line.state, 'approved')
        
        # Test state sync on draft
        summary.action_draft()
        self.assertEqual(summary_line.state, 'draft')

    def test_attendance_summary_line_weekend_count(self):
        """Test weekend days count computation"""
        summary = self.create_test_summary()
        summary_line = self.create_test_summary_line(summary)
        
        # Create weekend days
        for i in range(3):
            self.env['hr.attendance.weekend.day'].create({
                'date': date(2024, 1, 6 + i),  # Saturday, Sunday, Monday
                'att_summary_line_id': summary_line.id,
            })
        
        summary_line._set_weekend_days_count()
        self.assertEqual(summary_line.weekend_days_count, 3)

    def test_attendance_summary_line_long_tour_count(self):
        """Test long tour days count computation"""
        summary = self.create_test_summary()
        summary_line = self.create_test_summary_line(summary)
        
        # Create long tour days
        for i in range(2):
            self.env['hr.attendance.long.tour.day'].create({
                'date': date(2024, 1, 10 + i),
                'att_summary_line_id': summary_line.id,
            })
        
        summary_line._set_long_tour_days_count()
        self.assertEqual(summary_line.long_tour_days_count, 2)

    def test_attendance_summary_line_late_hours_count(self):
        """Test late hours count computation"""
        summary = self.create_test_summary()
        summary_line = self.create_test_summary_line(summary)
        
        # Create late days with late checkin hours
        late_day1 = self.env['hr.attendance.late.day'].create({
            'date': date(2024, 1, 5),
            'late_checkin': 1.5,
            'att_summary_line_id': summary_line.id,
        })
        
        late_day2 = self.env['hr.attendance.late.day'].create({
            'date': date(2024, 1, 6),
            'late_checkin': 2.0,
            'att_summary_line_id': summary_line.id,
        })
        
        summary_line._set_late_days_count()
        self.assertEqual(summary_line.late_hours_count, 3.5)

    def test_attendance_summary_line_absent_count_onchange(self):
        """Test absent count onchange functionality"""
        summary = self.create_test_summary()
        summary_line = self.create_test_summary_line(summary)
        
        # Test onchange when absent_days_count changes
        summary_line.absent_days_count = 5
        summary_line.onchange_absent_days_count()
        self.assertEqual(summary_line.absent_count, 5)

    def test_attendance_summary_line_working_hours_with_break_time(self):
        """Test working hours calculation with break time"""
        summary = self.create_test_summary()
        summary_line = self.create_test_summary_line(summary)
        
        # Create present day with break time
        present_day = self.env['hr.attendance.present.day'].create({
            'date': date(2024, 1, 5),
            'duration': 8.0,  # 8 hours
            'break_time': 1.0,  # 1 hour break
            'att_summary_line_id': summary_line.id,
        })
        
        summary_line._compute_working_hours()
        # Should be 8 - 1 = 7 hours
        self.assertEqual(summary_line.working_hours, 7.0)

    def test_attendance_summary_line_working_schedule_hours_with_break_time(self):
        """Test working schedule hours calculation with break time"""
        summary = self.create_test_summary()
        summary_line = self.create_test_summary_line(summary)
        
        # Create present day with schedule hours and break time
        present_day = self.env['hr.attendance.present.day'].create({
            'date': date(2024, 1, 5),
            'duration': 8.0,  # 8 hours scheduled
            'working_hours': 8.0,  # 8 hours scheduled
            'break_time': 1.0,  # 1 hour break
            'att_summary_line_id': summary_line.id,
        })
        
        summary_line._compute_working_schedule_hours()
        # Should be 8 - 1 = 7 hours
        self.assertEqual(summary_line.working_schedule_hours, 7.0)

    def test_attendance_summary_line_edge_cases(self):
        """Test edge cases for attendance summary line"""
        summary = self.create_test_summary()
        summary_line = self.create_test_summary_line(summary)
        
        # Test with zero working hours
        summary_line.working_hours = 0.0
        summary_line.working_schedule_hours = 0.0
        summary_line._compute_over_work_percentage()
        self.assertEqual(summary_line.over_work_percentage, 0.0)
        
        # Test with zero schedule hours
        summary_line.working_hours = 40.0
        summary_line.working_schedule_hours = 0.0
        summary_line._compute_over_work_percentage()
        self.assertEqual(summary_line.over_work_percentage, 0.0)

    # Helper methods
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

    def create_test_absent_days(self, summary_line, count):
        """Create test absent days"""
        for i in range(count):
            self.env['hr.attendance.absent.day'].create({
                'date': date(2024, 1, 5 + i),
                'att_summary_line_id': summary_line.id,
            })

    def create_test_late_days(self, summary_line, count):
        """Create test late days"""
        for i in range(count):
            self.env['hr.attendance.late.day'].create({
                'date': date(2024, 1, 5 + i),
                'late_checkin': 1.5,
                'att_summary_line_id': summary_line.id,
            })

    def create_test_present_days(self, summary_line, count, hours):
        """Create test present days"""
        for i in range(count):
            self.env['hr.attendance.present.day'].create({
                'date': date(2024, 1, 5 + i),
                'duration': hours,
                'att_summary_line_id': summary_line.id,
            })

    def create_test_present_days_with_schedule(self, summary_line, count, hours):
        """Create test present days with schedule hours"""
        for i in range(count):
            self.env['hr.attendance.present.day'].create({
                'date': date(2024, 1, 5 + i),
                'duration': hours,
                'working_hours': hours,
                'att_summary_line_id': summary_line.id,
            }) 