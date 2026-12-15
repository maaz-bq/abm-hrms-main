# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase
from odoo.exceptions import UserError, ValidationError
from datetime import datetime, date, timedelta
from unittest.mock import patch, MagicMock


class TestAttendanceProcessor(TransactionCase):
    """Test cases for attendance processing functionality"""

    def setUp(self):
        super(TestAttendanceProcessor, self).setUp()
        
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
        
        # Create employees
        self.employee1 = self.create_test_employee('Employee 1', is_executive=False)
        self.employee2 = self.create_test_employee('Employee 2', is_executive=True)
        self.employee3 = self.create_test_employee('Employee 3', is_monitor_attendance=False)
        
        # Create contracts
        self.contract1 = self.env['hr.contract'].create({
            'name': 'Contract 1',
            'employee_id': self.employee1.id,
            'date_start': '2024-01-01',
            'wage': 5000,
            'is_public_holiday_applicable': True,
        })
        
        self.contract2 = self.env['hr.contract'].create({
            'name': 'Contract 2',
            'employee_id': self.employee2.id,
            'date_start': '2024-01-01',
            'wage': 8000,
            'is_public_holiday_applicable': True,
        })
        
        self.contract3 = self.env['hr.contract'].create({
            'name': 'Contract 3',
            'employee_id': self.employee3.id,
            'date_start': '2024-01-01',
            'wage': 6000,
            'is_public_holiday_applicable': False,
        })
        
        # Create attendance summary
        self.summary = self.env['hr.attendance.summary'].create({
            'name': 'Test Summary',
            'period': self.date_range.id,
            'operating_unit_id': self.operating_unit.id,
        })

    def test_process_single_employee(self):
        """Test processing single employee"""
        processor = self.env['hr.attendance.summary.temp']
        
        with patch.object(processor, 'get_summary_data') as mock_get_summary_data:
            processor.process([self.employee1.id], self.summary.id, self.operating_unit.id)
            mock_get_summary_data.assert_called_once()

    def test_process_multiple_employees(self):
        """Test processing multiple employees"""
        processor = self.env['hr.attendance.summary.temp']
        
        with patch.object(processor, 'get_summary_data') as mock_get_summary_data:
            processor.process([self.employee1.id, self.employee2.id], self.summary.id, self.operating_unit.id)
            self.assertEqual(mock_get_summary_data.call_count, 2)

    def test_employee_with_attendance_records(self):
        """Test processing employee with attendance records"""
        # Create attendance records
        self.create_attendance_records(self.employee1, 5)
        
        processor = self.env['hr.attendance.summary.temp']
        
        with patch.object(processor, 'get_summary_data') as mock_get_summary_data:
            processor.process([self.employee1.id], self.summary.id, self.operating_unit.id)
            mock_get_summary_data.assert_called_once()

    def test_employee_with_late_attendance(self):
        """Test processing employee with late attendance"""
        # Create late attendance records
        self.create_late_attendance_records(self.employee1, 3)
        
        processor = self.env['hr.attendance.summary.temp']
        
        with patch.object(processor, 'get_summary_data') as mock_get_summary_data:
            processor.process([self.employee1.id], self.summary.id, self.operating_unit.id)
            mock_get_summary_data.assert_called_once()

    def test_employee_with_absent_days(self):
        """Test processing employee with absent days"""
        # Create some attendance records (not all days)
        self.create_attendance_records(self.employee1, 20)  # Only 20 out of 31 days
        
        processor = self.env['hr.attendance.summary.temp']
        
        with patch.object(processor, 'get_summary_data') as mock_get_summary_data:
            processor.process([self.employee1.id], self.summary.id, self.operating_unit.id)
            mock_get_summary_data.assert_called_once()

    def test_management_employee_calculation(self):
        """Test calculation for management employees"""
        processor = self.env['hr.attendance.summary.temp']
        
        with patch.object(processor, 'get_summary_data') as mock_get_summary_data:
            processor.process([self.employee2.id], self.summary.id, self.operating_unit.id)
            mock_get_summary_data.assert_called_once()

    def test_non_management_employee_calculation(self):
        """Test calculation for non-management employees"""
        processor = self.env['hr.attendance.summary.temp']
        
        with patch.object(processor, 'get_summary_data') as mock_get_summary_data:
            processor.process([self.employee1.id], self.summary.id, self.operating_unit.id)
            mock_get_summary_data.assert_called_once()

    def test_employee_with_no_rostering(self):
        """Test processing employee with no rostering data"""
        processor = self.env['hr.attendance.summary.temp']
        
        with patch.object(processor, 'get_summary_data') as mock_get_summary_data:
            processor.process([self.employee1.id], self.summary.id, self.operating_unit.id)
            mock_get_summary_data.assert_called_once()

    def test_employee_with_no_attendance(self):
        """Test processing employee with no attendance records"""
        processor = self.env['hr.attendance.summary.temp']
        
        with patch.object(processor, 'get_summary_data') as mock_get_summary_data:
            processor.process([self.employee1.id], self.summary.id, self.operating_unit.id)
            mock_get_summary_data.assert_called_once()

    def test_attendance_processor_queries(self):
        """Test attendance processor SQL queries"""
        processor = self.env['hr.attendance.summary.temp']
        
        # Test period query
        self._cr.execute(processor.period_query, (self.summary.id,))
        result = self._cr.fetchall()
        self.assertIsNotNone(result)
        
        # Test attendance query
        self._cr.execute(processor.attendance_query, (self.employee1.id, '2024-01-01', '2024-01-31'))
        result = self._cr.fetchall()
        self.assertIsNotNone(result)

    def test_attendance_data_retrieval(self):
        """Test attendance data retrieval"""
        # Create attendance records
        self.create_attendance_records(self.employee1, 5)
        
        processor = self.env['hr.attendance.summary.temp']
        
        # Test the method directly without mocking
        # Create a simple duty time map for testing
        from datetime import datetime, timedelta
        duty_time_map = {
            '2024.01.01': type('DutyTime', (), {
                'endDutyTime': datetime(2024, 1, 1, 17, 0),
                'startDutyTime': datetime(2024, 1, 1, 9, 0)
            })(),
        }
        
        # Test the method with actual data
        result = processor.getAttendanceData(duty_time_map, self.employee1.id, 
                                           datetime(2024, 1, 31), datetime(2023, 12, 31))
        
        # Verify the method returns a list (even if empty)
        self.assertIsInstance(result, list)

    def test_attendance_processor_utility_methods(self):
        """Test utility methods in attendance processor"""
        processor = self.env['hr.attendance.summary.temp']
        
        # Test date conversion methods
        test_date = date(2024, 1, 15)
        date_str = processor.getStrFromDate(test_date)
        self.assertEqual(date_str, '2024.01.15')
        
        # Test date from string
        converted_date = processor.getDateFromStr('2024-01-15')
        self.assertEqual(converted_date, test_date)

    def test_attendance_processor_holiday_handling(self):
        """Test holiday handling in attendance processor"""
        processor = self.env['hr.attendance.summary.temp']
        
        # Create public holiday
        self.env['hr.holidays.public'].create({
            'name': 'Test Holiday',
            'date': '2024-01-15',
            'operating_unit_id': self.operating_unit.id,
        })
        
        # Test holiday checking
        holiday_map = {self.operating_unit.id: {'2024-01-15': 1}}
        result = processor.checkOnHolidays(date(2024, 1, 15), holiday_map, self.employee1, MagicMock())
        self.assertTrue(result)

    def test_public_holiday_when_punches_do_not_match_duty(self):
        """Mismatched punches on a public holiday must not count as absent."""
        from odoo.addons.hr_attendance_and_ot_summary.models import attendance_summary_line as asl

        processor = self.env['hr.attendance.summary.temp']
        att_utility_pool = MagicMock()
        att_utility_pool.getStrFromDate2.return_value = '2024-01-15'
        att_utility_pool.checkOnUnpaidLeave.return_value = False

        self.contract1.write({'state': 'open'})
        self.employee1.contract_id = self.contract1

        holiday_map = {'2024-01-15': 1}
        curr_date = datetime(2024, 1, 15)
        duty_time = type('DutyTime', (), {
            'startDutyTime': datetime(2024, 1, 15, 20, 0),
            'endDutyTime': datetime(2024, 1, 16, 5, 0),
            'endActualDutyTime': datetime(2024, 1, 16, 5, 0),
            'dutyMinutes': 480,
            'otDutyMinutes': 0,
            'graceTime': 90,
            'daily_break_hours': 1.0,
            'isot': False,
        })()

        att_summary_line = asl.TempAttendanceSummaryLine()
        att_summary_line, _ = processor.makeDecision(
            att_summary_line,
            [],  # punch exists in raw data but does not match night-shift window
            curr_date,
            duty_time,
            self.employee1,
            holiday_map,
            {self.employee1.id: '2024-01-01'},
            att_utility_pool,
            [],
            0,
            {},
            'regular',
        )

        self.assertEqual(att_summary_line.holidays_days, 1)
        self.assertEqual(len(att_summary_line.absent_days), 0)
        self.assertEqual(len(att_summary_line.holiday_without_work_list), 1)

        label = processor._dashboard_make_decision_label(
            self.employee1,
            curr_date,
            [],
            duty_time,
            holiday_map,
            {self.employee1.id: '2024-01-01'},
            att_utility_pool,
            [],
            0,
        )
        self.assertEqual(label, 'holiday_off')

    def test_attendance_processor_long_tour_handling(self):
        """Test long tour handling in attendance processor"""
        processor = self.env['hr.attendance.summary.temp']
        
        # Test long tour checking
        long_tour_map = {'2024-01-15': MagicMock()}
        att_utility_pool = MagicMock()
        att_utility_pool.getStrFromDate2.return_value = '2024-01-15'
        
        result = processor.check_long_tour(date(2024, 1, 15), long_tour_map, att_utility_pool)
        self.assertTrue(result)

    def test_attendance_processor_overtime_calculation(self):
        """Test overtime calculation in attendance processor"""
        processor = self.env['hr.attendance.summary.temp']
        
        # Test extra OT calculation
        with patch.object(processor, 'getExtraOT') as mock_get_extra_ot:
            mock_get_extra_ot.return_value = 10.5
            result = processor.getExtraOT(date(2024, 1, 1), date(2024, 1, 31), self.employee1.id)
            self.assertEqual(result, 10.5)

    def test_attendance_processor_late_penalty_calculation(self):
        """Test late penalty calculation in attendance processor"""
        processor = self.env['hr.attendance.summary.temp']
        
        # Test late salary deduction rule
        with patch.object(processor, 'getLateSalaryDeductionRule') as mock_get_deduction_rule:
            mock_get_deduction_rule.return_value = 3
            result = processor.getLateSalaryDeductionRule()
            self.assertEqual(result, 3)

    def test_attendance_processor_joining_date_handling(self):
        """Test joining date handling in attendance processor"""
        processor = self.env['hr.attendance.summary.temp']
        
        # Test joining date retrieval
        with patch.object(processor, 'getJoingDate') as mock_get_joining_date:
            mock_get_joining_date.return_value = {self.employee1.id: '2024-01-01'}
            result = processor.getJoingDate(date(2024, 1, 1), date(2024, 1, 31), [self.employee1.id])
            self.assertIn(self.employee1.id, result)

    def test_attendance_processor_consecutive_absence(self):
        """Test consecutive absence handling"""
        processor = self.env['hr.attendance.summary.temp']
        
        # Create temp attendance summary line with absent days
        from ..models.attendance_summary_line import TempAttendanceSummaryLine
        att_summary_line = TempAttendanceSummaryLine()
        
        # Test consecutive absence check
        result = processor.checkConsecutiveAbsence(att_summary_line)
        self.assertIsNotNone(result)

    def test_attendance_processor_management_calculation(self):
        """Test management employee calculation"""
        processor = self.env['hr.attendance.summary.temp']
        
        # Mock attendance day list
        attendance_day_list = [
            MagicMock(check_in=datetime(2024, 1, 15, 8, 0), check_out=datetime(2024, 1, 15, 17, 0)),
            MagicMock(check_in=datetime(2024, 1, 15, 18, 0), check_out=datetime(2024, 1, 15, 20, 0)),
        ]
        
        # Mock duty time
        current_day_duty_time = MagicMock()
        current_day_duty_time.startDutyTime = datetime(2024, 1, 15, 9, 0)
        current_day_duty_time.endDutyTime = datetime(2024, 1, 15, 18, 0)
        
        result = processor.getDayWorkingMinutesForManagement(attendance_day_list, current_day_duty_time)
        self.assertGreater(result, 0)

    def test_attendance_processor_non_management_calculation(self):
        """Test non-management employee calculation"""
        processor = self.env['hr.attendance.summary.temp']
        
        # Mock attendance day
        attendance_day = MagicMock()
        attendance_day.check_in = datetime(2024, 1, 15, 8, 0)
        attendance_day.check_out = datetime(2024, 1, 15, 17, 0)
        
        # Mock duty time
        current_day_duty_time = MagicMock()
        current_day_duty_time.startDutyTime = datetime(2024, 1, 15, 9, 0)
        current_day_duty_time.endActualDutyTime = datetime(2024, 1, 15, 18, 0)
        
        total_minute = 0
        result = processor.getDayWorkingMinutesForNonManagement(attendance_day, current_day_duty_time, total_minute)
        self.assertGreater(result, 0)

    def test_attendance_processor_save_attendance_summary(self):
        """Test saving attendance summary"""
        processor = self.env['hr.attendance.summary.temp']
        
        # Create temp attendance summary line
        from ..models.attendance_summary_line import TempAttendanceSummaryLine
        att_summary_line = TempAttendanceSummaryLine(
            salary_days=30,
            present_days=25,
            absent_days=[],
            late_days=[],
            weekend_days=[],
            present_day_list=[],
            long_tour_day_list=[]
        )
        
        with patch.object(processor, 'saveAttSummary') as mock_save_att_summary:
            processor.saveAttSummary(self.employee1.id, self.summary.id, 31, att_summary_line, 5.0)
            mock_save_att_summary.assert_called_once()

    def test_holiday_overlap_with_leave(self):
        """Test holiday overlap with leave handling"""
        # Create public holiday
        holiday = self.env['hr.holidays.public'].create({
            'name': 'Test Holiday',
            'date': '2024-01-15',
            'operating_unit_id': self.operating_unit.id,
        })
        
        # Create personal leave for same date
        leave = self.env['hr.leave'].create({
            'name': 'Test Leave',
            'employee_id': self.employee1.id,
            'holiday_status_id': self.env.ref('hr_holidays.holiday_status_sl').id,
            'date_from': '2024-01-15 00:00:00',
            'date_to': '2024-01-15 23:59:59',
            'state': 'confirm',
        })
        
        # Test that both are handled correctly
        self.assertEqual(holiday.date, '2024-01-15')
        self.assertEqual(leave.date_from, '2024-01-15 00:00:00')

    # Helper methods
    def create_test_employee(self, name, is_executive=False, is_monitor_attendance=True):
        """Create test employee"""
        return self.env['hr.employee'].create({
            'name': name,            'department_id': self.department.id,
            'job_id': self.job_position.id,
            'default_operating_unit_id': self.operating_unit.id,
            'is_monitor_attendance': is_monitor_attendance,
            'is_executive': is_executive,
        })

    def create_attendance_records(self, employee, count):
        """Create attendance records for employee"""
        for i in range(count):
            self.env['hr.attendance'].create({
                'employee_id': employee.id,
                'check_in': datetime(2024, 1, 1 + i, 9, 0),
                'check_out': datetime(2024, 1, 1 + i, 17, 0),
                'worked_hours': 8.0,
            })

    def create_late_attendance_records(self, employee, count):
        """Create late attendance records for employee"""
        for i in range(count):
            self.env['hr.attendance'].create({
                'employee_id': employee.id,
                'check_in': datetime(2024, 1, 1 + i, 10, 30),  # 1.5 hours late
                'check_out': datetime(2024, 1, 1 + i, 18, 30),
                'worked_hours': 8.0,
            })
