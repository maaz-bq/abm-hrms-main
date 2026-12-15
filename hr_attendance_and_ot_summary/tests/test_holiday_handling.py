# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase
from datetime import datetime, date, timedelta


class TestHolidayHandling(TransactionCase):
    """Test cases for holiday and leave handling functionality"""

    def setUp(self):
        super(TestHolidayHandling, self).setUp()
        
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

    def test_public_holiday_handling(self):
        """Test handling of public holidays"""
        summary = self.create_test_summary()
        
        # Create public holiday
        self.create_public_holiday('2024-01-15')
        
        # Process employee
        processor = self.env['hr.attendance.summary.temp']
        processor.process([self.employee.id], summary.id, self.operating_unit.id)
        
        # Check holiday days calculation
        summary_line = summary.att_summary_lines.filtered(
            lambda l: l.employee_id.id == self.employee.id
        )
        self.assertEqual(summary_line.holidays_days, 1)

    def test_personal_leave_handling(self):
        """Test handling of personal leaves"""
        summary = self.create_test_summary()
        
        # Create personal leave
        self.create_personal_leave(self.employee, '2024-01-15')
        
        # Process employee
        processor = self.env['hr.attendance.summary.temp']
        processor.process([self.employee.id], summary.id, self.operating_unit.id)
        
        # Check leave days calculation
        summary_line = summary.att_summary_lines.filtered(
            lambda l: l.employee_id.id == self.employee.id
        )
        self.assertEqual(summary_line.leave_days, 1)

    def test_unpaid_leave_handling(self):
        """Test handling of unpaid leaves"""
        summary = self.create_test_summary()
        
        # Create unpaid leave
        self.create_unpaid_leave(self.employee, '2024-01-15')
        
        # Process employee
        processor = self.env['hr.attendance.summary.temp']
        processor.process([self.employee.id], summary.id, self.operating_unit.id)
        
        # Check unpaid holidays calculation
        summary_line = summary.att_summary_lines.filtered(
            lambda l: l.employee_id.id == self.employee.id
        )
        self.assertEqual(summary_line.unpaid_holidays, 1)

    def test_multiple_holidays_in_period(self):
        """Test handling of multiple holidays in the period"""
        summary = self.create_test_summary()
        
        # Create multiple public holidays
        self.create_public_holiday('2024-01-01')  # New Year
        self.create_public_holiday('2024-01-15')  # Mid-month holiday
        self.create_public_holiday('2024-01-31')  # End of month
        
        # Process employee
        processor = self.env['hr.attendance.summary.temp']
        processor.process([self.employee.id], summary.id, self.operating_unit.id)
        
        # Check holiday days calculation
        summary_line = summary.att_summary_lines.filtered(
            lambda l: l.employee_id.id == self.employee.id
        )
        self.assertEqual(summary_line.holidays_days, 3)

    def test_holiday_with_operating_unit(self):
        """Test holiday handling with operating unit"""
        summary = self.create_test_summary()
        
        # Create public holiday for specific operating unit
        self.create_public_holiday_with_unit('2024-01-15', self.operating_unit.id)
        
        # Process employee
        processor = self.env['hr.attendance.summary.temp']
        processor.process([self.employee.id], summary.id, self.operating_unit.id)
        
        # Check holiday days calculation
        summary_line = summary.att_summary_lines.filtered(
            lambda l: l.employee_id.id == self.employee.id
        )
        self.assertEqual(summary_line.holidays_days, 1)

    def test_holiday_without_operating_unit(self):
        """Test holiday handling without operating unit"""
        summary = self.create_test_summary()
        
        # Create public holiday without operating unit (global)
        self.create_public_holiday('2024-01-15')
        
        # Process employee
        processor = self.env['hr.attendance.summary.temp']
        processor.process([self.employee.id], summary.id, self.operating_unit.id)
        
        # Check holiday days calculation
        summary_line = summary.att_summary_lines.filtered(
            lambda l: l.employee_id.id == self.employee.id
        )
        self.assertEqual(summary_line.holidays_days, 1)

    def test_contract_holiday_applicability(self):
        """Test holiday applicability based on contract"""
        summary = self.create_test_summary()
        
        # Create contract without holiday applicability
        contract = self.env['hr.contract'].create({
            'name': 'Test Contract',
            'employee_id': self.employee.id,
            'company_id': self.company.id,
            'date_start': '2024-01-01',
            'wage': 5000.0,
            'is_public_holiday_applicable': False,
        })
        
        # Create public holiday
        self.create_public_holiday('2024-01-15')
        
        # Process employee
        processor = self.env['hr.attendance.summary.temp']
        processor.process([self.employee.id], summary.id, self.operating_unit.id)
        
        # Check that holiday is not counted
        summary_line = summary.att_summary_lines.filtered(
            lambda l: l.employee_id.id == self.employee.id
        )
        self.assertEqual(summary_line.holidays_days, 0)

    def test_weekend_handling(self):
        """Test handling of weekend days"""
        summary = self.create_test_summary()
        
        # Process employee (weekends should be automatically detected)
        processor = self.env['hr.attendance.summary.temp']
        processor.process([self.employee.id], summary.id, self.operating_unit.id)
        
        # Check weekend days calculation
        summary_line = summary.att_summary_lines.filtered(
            lambda l: l.employee_id.id == self.employee.id
        )
        # January 2024 has 8 weekend days (Saturdays and Sundays)
        self.assertEqual(summary_line.weekend_days_count, 8)

    def test_long_tour_handling(self):
        """Test handling of long tour days"""
        summary = self.create_test_summary()
        
        # Create long tour
        self.create_long_tour(self.employee, '2024-01-15')
        
        # Process employee
        processor = self.env['hr.attendance.summary.temp']
        processor.process([self.employee.id], summary.id, self.operating_unit.id)
        
        # Check long tour days calculation
        summary_line = summary.att_summary_lines.filtered(
            lambda l: l.employee_id.id == self.employee.id
        )
        self.assertEqual(summary_line.long_tour_days_count, 1)

    def test_holiday_overlap_with_leave(self):
        """Test handling of holiday overlap with personal leave"""
        summary = self.create_test_summary()
        
        # Create public holiday and personal leave on same date
        self.create_public_holiday('2024-01-15')
        self.create_personal_leave(self.employee, '2024-01-15')
        
        # Process employee
        processor = self.env['hr.attendance.summary.temp']
        processor.process([self.employee.id], summary.id, self.operating_unit.id)
        
        # Check that both are counted appropriately
        summary_line = summary.att_summary_lines.filtered(
            lambda l: l.employee_id.id == self.employee.id
        )
        self.assertEqual(summary_line.holidays_days, 1)
        self.assertEqual(summary_line.leave_days, 1)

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

    def create_public_holiday(self, date_str):
        """Create a public holiday"""
        self.env['hr.holidays.public'].create({
            'name': 'Test Holiday',
            'date': date_str,
            'year_id': self.env['hr.holidays.public.year'].create({
                'year': 2024,
                'company_id': self.company.id,
            }).id,
        })

    def create_public_holiday_with_unit(self, date_str, operating_unit_id):
        """Create a public holiday with operating unit"""
        self.env['hr.holidays.public'].create({
            'name': 'Test Holiday',
            'date': date_str,
            'operating_unit_id': operating_unit_id,
            'year_id': self.env['hr.holidays.public.year'].create({
                'year': 2024,
                'company_id': self.company.id,
            }).id,
        })

    def create_personal_leave(self, employee, date_str):
        """Create a personal leave"""
        self.env['hr.leave'].create({
            'name': 'Test Leave',
            'employee_id': employee.id,
            'holiday_status_id': self.env.ref('hr_holidays.holiday_status_sl').id,
            'date_from': date_str,
            'date_to': date_str,
            'number_of_days': 1,
            'state': 'validate',
        })

    def create_unpaid_leave(self, employee, date_str):
        """Create an unpaid leave"""
        self.env['hr.leave'].create({
            'name': 'Test Unpaid Leave',
            'employee_id': employee.id,
            'holiday_status_id': self.env.ref('hr_holidays.holiday_status_unpaid').id,
            'date_from': date_str,
            'date_to': date_str,
            'number_of_days': 1,
            'state': 'validate',
        })

    def create_long_tour(self, employee, date_str):
        """Create a long tour record"""
        # This would create long tour records
        # Implementation depends on the long tour module structure
        pass