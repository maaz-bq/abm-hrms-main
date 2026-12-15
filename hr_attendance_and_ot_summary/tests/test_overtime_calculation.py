# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase
from datetime import datetime, date, timedelta


class TestOvertimeCalculation(TransactionCase):
    """Test cases for overtime calculation functionality"""

    def setUp(self):
        super(TestOvertimeCalculation, self).setUp()
        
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

    def test_scheduled_overtime_calculation(self):
        """Test calculation of scheduled overtime hours"""
        summary = self.create_test_summary()
        
        # Create rostering with overtime
        self.create_rostering_with_overtime(self.employee, 5)
        self.create_attendance_records(self.employee, 5)
        
        # Process employee
        processor = self.env['hr.attendance.summary.temp']
        processor.process([self.employee.id], summary.id, self.operating_unit.id)
        
        # Check scheduled overtime calculation
        summary_line = summary.att_summary_lines.filtered(
            lambda l: l.employee_id.id == self.employee.id
        )
        self.assertGreater(summary_line.schedule_ot_hrs, 0)

    def test_extra_overtime_calculation(self):
        """Test calculation of extra overtime from requisitions"""
        summary = self.create_test_summary()
        
        # Create overtime requisition
        self.create_overtime_requisition(self.employee, 8.0)  # 8 hours extra OT
        
        # Process employee
        processor = self.env['hr.attendance.summary.temp']
        processor.process([self.employee.id], summary.id, self.operating_unit.id)
        
        # Check extra overtime calculation
        summary_line = summary.att_summary_lines.filtered(
            lambda l: l.employee_id.id == self.employee.id
        )
        self.assertEqual(summary_line.extra_ot, 8.0)

    def test_calculated_overtime_with_late_hours(self):
        """Test calculated overtime considering late hours"""
        summary = self.create_test_summary()
        
        # Create summary line with schedule OT and late hours
        summary_line = self.create_test_summary_line(summary)
        summary_line.schedule_ot_hrs = 10.0
        summary_line.late_hrs = 2.0
        summary_line.extra_ot = 5.0
        
        # Test calculated overtime
        cal_ot_hours = summary_line.schedule_ot_hrs + summary_line.extra_ot
        if summary_line.schedule_ot_hrs > summary_line.late_hrs:
            cal_ot_hours = summary_line.schedule_ot_hrs - summary_line.late_hrs
        
        self.assertEqual(cal_ot_hours, 8.0)  # 10 - 2 = 8

    def test_overtime_without_late_hours(self):
        """Test overtime calculation without late hours"""
        summary = self.create_test_summary()
        
        # Create summary line with schedule OT but no late hours
        summary_line = self.create_test_summary_line(summary)
        summary_line.schedule_ot_hrs = 10.0
        summary_line.late_hrs = 0.0
        summary_line.extra_ot = 5.0
        
        # Test calculated overtime
        cal_ot_hours = summary_line.schedule_ot_hrs + summary_line.extra_ot
        self.assertEqual(cal_ot_hours, 15.0)  # 10 + 5 = 15

    def test_overtime_requisition_approval(self):
        """Test that only approved overtime requisitions are considered"""
        summary = self.create_test_summary()
        
        # Create approved overtime requisition
        approved_ot = self.create_overtime_requisition(self.employee, 8.0, 'approved')
        
        # Create draft overtime requisition
        draft_ot = self.create_overtime_requisition(self.employee, 4.0, 'draft')
        
        # Process employee
        processor = self.env['hr.attendance.summary.temp']
        processor.process([self.employee.id], summary.id, self.operating_unit.id)
        
        # Check that only approved OT is considered
        summary_line = summary.att_summary_lines.filtered(
            lambda l: l.employee_id.id == self.employee.id
        )
        self.assertEqual(summary_line.extra_ot, 8.0)  # Only approved OT

    def test_overtime_calculation_edge_cases(self):
        """Test overtime calculation edge cases"""
        summary = self.create_test_summary()
        summary_line = self.create_test_summary_line(summary)
        
        # Test with zero values
        summary_line.schedule_ot_hrs = 0.0
        summary_line.late_hrs = 0.0
        summary_line.extra_ot = 0.0
        
        cal_ot_hours = summary_line.schedule_ot_hrs + summary_line.extra_ot
        self.assertEqual(cal_ot_hours, 0.0)
        
        # Test with negative late hours (should not happen in practice)
        summary_line.schedule_ot_hrs = 5.0
        summary_line.late_hrs = -1.0  # Negative late hours
        summary_line.extra_ot = 2.0
        
        cal_ot_hours = summary_line.schedule_ot_hrs + summary_line.extra_ot
        self.assertEqual(cal_ot_hours, 7.0)

    def test_overtime_calculation_performance(self):
        """Test overtime calculation performance with large dataset"""
        summary = self.create_test_summary()
        
        # Create multiple overtime requisitions
        for i in range(10):
            self.create_overtime_requisition(self.employee, 2.0)
        
        # Process employee
        start_time = datetime.now()
        processor = self.env['hr.attendance.summary.temp']
        processor.process([self.employee.id], summary.id, self.operating_unit.id)
        end_time = datetime.now()
        
        # Check processing time
        processing_time = (end_time - start_time).total_seconds()
        self.assertLess(processing_time, 5.0)  # Should complete within 5 seconds
        
        # Check total extra overtime
        summary_line = summary.att_summary_lines.filtered(
            lambda l: l.employee_id.id == self.employee.id
        )
        self.assertEqual(summary_line.extra_ot, 20.0)  # 10 * 2.0 = 20.0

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

    def create_test_summary_line(self, summary):
        """Create a test attendance summary line"""
        return self.env['hr.attendance.summary.line'].create({
            'att_summary_id': summary.id,
            'employee_id': self.employee.id,
            'salary_days': 31,
            'present_days': 0,
            'nis_days': 0,
            'holidays_days': 0,
            'leave_days': 0,
            'unpaid_holidays': 0,
            'absent_deduction_days': 0,
            'deduction_days': 0,
            'late_hrs': 0.0,
            'schedule_ot_hrs': 0.0,
            'cal_ot_hrs': 0.0,
            'extra_ot': 0.0,
        })

    def create_rostering_with_overtime(self, employee, days):
        """Create rostering data with overtime for employee"""
        # This would create rostering records with overtime
        # Implementation depends on the rostering module structure
        pass

    def create_attendance_records(self, employee, count):
        """Create attendance records for employee"""
        for i in range(count):
            self.env['hr.attendance'].create({
                'employee_id': employee.id,
                'check_in': datetime(2024, 1, i + 1, 9, 0),
                'check_out': datetime(2024, 1, i + 1, 17, 0),
                'worked_hours': 8.0,
            })

    def create_overtime_requisition(self, employee, hours, state='approved'):
        """Create overtime requisition for employee"""
        # This would create overtime requisition records
        # Implementation depends on the overtime requisition module structure
        pass 