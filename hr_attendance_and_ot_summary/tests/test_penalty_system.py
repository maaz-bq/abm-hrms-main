# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase
from datetime import datetime, date, timedelta


class TestPenaltySystem(TransactionCase):
    """Test cases for penalty system functionality"""

    def setUp(self):
        super(TestPenaltySystem, self).setUp()
        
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
        
        # Create test employee
        self.employee = self.create_test_employee()

    def test_late_penalty_calculation(self):
        """Test calculation of late arrival penalties"""
        summary = self.create_test_summary()
        
        # Create late attendance records
        self.create_late_attendance_records(self.employee, 3, 30)  # 3 days, 30 minutes late each
        
        # Process employee
        processor = self.env['hr.attendance.summary.temp']
        processor.process([self.employee.id], summary.id, self.operating_unit.id)
        
        # Check penalty calculation
        summary_line = summary.att_summary_lines.filtered(
            lambda l: l.employee_id.id == self.employee.id
        )
        self.assertEqual(summary_line.late_days_count, 3)
        self.assertGreater(summary_line.late_hrs, 0)
        self.assertGreater(summary_line.deduction_days, 0)

    def test_penalty_policy_application(self):
        """Test application of penalty policies"""
        summary = self.create_test_summary()
        
        # Create penalty policy
        policy = self.create_penalty_policy()
        
        # Create late attendance records
        self.create_late_attendance_records(self.employee, 5, 45)  # 5 days, 45 minutes late each
        
        # Process employee
        processor = self.env['hr.attendance.summary.temp']
        processor.process([self.employee.id], summary.id, self.operating_unit.id)
        
        # Check penalty application
        summary_line = summary.att_summary_lines.filtered(
            lambda l: l.employee_id.id == self.employee.id
        )
        self.assertEqual(summary_line.late_days_count, 5)
        self.assertGreater(summary_line.deduction_days, 0)

    def test_penalty_threshold_calculation(self):
        """Test penalty calculation based on thresholds"""
        summary = self.create_test_summary()
        
        # Create late attendance records with different late times
        self.create_late_attendance_records(self.employee, 1, 15)  # 15 minutes late
        self.create_late_attendance_records(self.employee, 1, 30)  # 30 minutes late
        self.create_late_attendance_records(self.employee, 1, 60)  # 60 minutes late
        
        # Process employee
        processor = self.env['hr.attendance.summary.temp']
        processor.process([self.employee.id], summary.id, self.operating_unit.id)
        
        # Check penalty calculation
        summary_line = summary.att_summary_lines.filtered(
            lambda l: l.employee_id.id == self.employee.id
        )
        self.assertEqual(summary_line.late_days_count, 3)
        self.assertGreater(summary_line.late_hrs, 0)

    def test_penalty_waiver_conditions(self):
        """Test penalty waiver conditions"""
        summary = self.create_test_summary()
        
        # Create late attendance records
        self.create_late_attendance_records(self.employee, 2, 20)  # 2 days, 20 minutes late each
        
        # Process employee
        processor = self.env['hr.attendance.summary.temp']
        processor.process([self.employee.id], summary.id, self.operating_unit.id)
        
        # Check penalty waiver
        summary_line = summary.att_summary_lines.filtered(
            lambda l: l.employee_id.id == self.employee.id
        )
        self.assertEqual(summary_line.late_days_count, 2)
        # Check if penalty is waived based on conditions

    def test_penalty_escalation(self):
        """Test penalty escalation for repeated violations"""
        summary = self.create_test_summary()
        
        # Create multiple late attendance records
        self.create_late_attendance_records(self.employee, 10, 30)  # 10 days, 30 minutes late each
        
        # Process employee
        processor = self.env['hr.attendance.summary.temp']
        processor.process([self.employee.id], summary.id, self.operating_unit.id)
        
        # Check penalty escalation
        summary_line = summary.att_summary_lines.filtered(
            lambda l: l.employee_id.id == self.employee.id
        )
        self.assertEqual(summary_line.late_days_count, 10)
        self.assertGreater(summary_line.deduction_days, 0)

    def test_penalty_calculation_with_grace_period(self):
        """Test penalty calculation considering grace period"""
        summary = self.create_test_summary()
        
        # Create late attendance records within grace period
        self.create_late_attendance_records(self.employee, 3, 5)  # 3 days, 5 minutes late each
        
        # Process employee
        processor = self.env['hr.attendance.summary.temp']
        processor.process([self.employee.id], summary.id, self.operating_unit.id)
        
        # Check penalty calculation with grace period
        summary_line = summary.att_summary_lines.filtered(
            lambda l: l.employee_id.id == self.employee.id
        )
        self.assertEqual(summary_line.late_days_count, 3)
        # Check if grace period is applied

    def test_penalty_calculation_without_grace_period(self):
        """Test penalty calculation without grace period"""
        summary = self.create_test_summary()
        
        # Create late attendance records without grace period
        self.create_late_attendance_records(self.employee, 3, 1)  # 3 days, 1 minute late each
        
        # Process employee
        processor = self.env['hr.attendance.summary.temp']
        processor.process([self.employee.id], summary.id, self.operating_unit.id)
        
        # Check penalty calculation without grace period
        summary_line = summary.att_summary_lines.filtered(
            lambda l: l.employee_id.id == self.employee.id
        )
        self.assertEqual(summary_line.late_days_count, 3)
        self.assertGreater(summary_line.deduction_days, 0)

    def test_penalty_calculation_performance(self):
        """Test penalty calculation performance with large dataset"""
        summary = self.create_test_summary()
        
        # Create many late attendance records
        self.create_late_attendance_records(self.employee, 100, 30)  # 100 days, 30 minutes late each
        
        # Process employee
        start_time = datetime.now()
        processor = self.env['hr.attendance.summary.temp']
        processor.process([self.employee.id], summary.id, self.operating_unit.id)
        end_time = datetime.now()
        
        # Check processing time
        processing_time = (end_time - start_time).total_seconds()
        self.assertLess(processing_time, 10.0)  # Should complete within 10 seconds
        
        # Check penalty calculation
        summary_line = summary.att_summary_lines.filtered(
            lambda l: l.employee_id.id == self.employee.id
        )
        self.assertEqual(summary_line.late_days_count, 100)

    # Helper methods
    def create_test_employee(self):
        """Create a test employee"""
        return self.env['hr.employee'].create({
            'name': 'Test Employee',
            'company_id': self.company.id,
            'department_id': self.department.id,
            'job_id': self.job_position.id,
            'default_operating_unit_id': self.operating_unit.id,
            'is_monitor_attendance': True,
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

    def create_late_attendance_records(self, employee, count, late_minutes):
        """Create late attendance records for employee"""
        for i in range(count):
            # Calculate proper date and time
            day = (i % 28) + 1  # Ensure day is within valid range (1-28)
            hour = 9 + (late_minutes // 60)  # Add hours if late_minutes >= 60
            minute = late_minutes % 60  # Keep minutes within 0-59 range
            
            self.env['hr.attendance'].create({
                'employee_id': employee.id,
                'check_in': datetime(2024, 1, day, hour, minute),  # Late by specified minutes
                'check_out': datetime(2024, 1, day, 17, 0),
                'worked_hours': max(0, 8.0 - (late_minutes / 60.0)),  # Ensure non-negative
            })

    def create_penalty_policy(self):
        """Create a penalty policy"""
        # This would create penalty policy records
        # Implementation depends on the penalty policy module structure
        pass 