# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase
from datetime import datetime, date, timedelta


class TestReportGeneration(TransactionCase):
    """Test cases for report generation functionality"""

    def setUp(self):
        super(TestReportGeneration, self).setUp()
        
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

    def test_attendance_summary_report_generation(self):
        """Test generation of attendance summary report"""
        summary = self.create_test_summary()
        
        # Create attendance data
        self.create_attendance_data(summary)
        
        # Generate report
        report = self.env['report.hr_attendance_and_ot_summary.report_att_summary']
        report_values = report._get_report_values(summary.ids)
        
        # Check report values
        self.assertIn('docs', report_values)
        self.assertIn('doc_ids', report_values)
        self.assertIn('doc_model', report_values)
        self.assertEqual(report_values['doc_model'], 'hr.attendance.summary')

    def test_department_wise_report_generation(self):
        """Test generation of department-wise report"""
        summary = self.create_test_summary()
        
        # Create attendance data for multiple departments
        self.create_multi_department_data(summary)
        
        # Generate report
        report = self.env['report.hr_attendance_and_ot_summary.report_att_summary']
        report_values = report._get_report_values(summary.ids)
        
        # Check report values
        self.assertIn('docs', report_values)
        self.assertIn('doc_ids', report_values)
        self.assertIn('doc_model', report_values)

    def test_employee_detail_report_generation(self):
        """Test generation of employee detail report"""
        summary = self.create_test_summary()
        
        # Create detailed attendance data
        self.create_detailed_attendance_data(summary)
        
        # Generate report
        report = self.env['report.hr_attendance_and_ot_summary.report_att_summary']
        report_values = report._get_report_values(summary.ids)
        
        # Check report values
        self.assertIn('docs', report_values)
        self.assertIn('doc_ids', report_values)
        self.assertIn('doc_model', report_values)

    def test_overtime_report_generation(self):
        """Test generation of overtime report"""
        summary = self.create_test_summary()
        
        # Create overtime data
        self.create_overtime_data(summary)
        
        # Generate report
        report = self.env['report.hr_attendance_and_ot_summary.report_att_summary']
        report_values = report._get_report_values(summary.ids)
        
        # Check report values
        self.assertIn('docs', report_values)
        self.assertIn('doc_ids', report_values)
        self.assertIn('doc_model', report_values)

    def test_late_arrival_report_generation(self):
        """Test generation of late arrival report"""
        summary = self.create_test_summary()
        
        # Create late arrival data
        self.create_late_arrival_data(summary)
        
        # Generate report
        report = self.env['report.hr_attendance_and_ot_summary.report_att_summary']
        report_values = report._get_report_values(summary.ids)
        
        # Check report values
        self.assertIn('docs', report_values)
        self.assertIn('doc_ids', report_values)
        self.assertIn('doc_model', report_values)

    def test_absence_report_generation(self):
        """Test generation of absence report"""
        summary = self.create_test_summary()
        
        # Create absence data
        self.create_absence_data(summary)
        
        # Generate report
        report = self.env['report.hr_attendance_and_ot_summary.report_att_summary']
        report_values = report._get_report_values(summary.ids)
        
        # Check report values
        self.assertIn('docs', report_values)
        self.assertIn('doc_ids', report_values)
        self.assertIn('doc_model', report_values)

    def test_working_hours_report_generation(self):
        """Test generation of working hours report"""
        summary = self.create_test_summary()
        
        # Create working hours data
        self.create_working_hours_data(summary)
        
        # Generate report
        report = self.env['report.hr_attendance_and_ot_summary.report_att_summary']
        report_values = report._get_report_values(summary.ids)
        
        # Check report values
        self.assertIn('docs', report_values)
        self.assertIn('doc_ids', report_values)
        self.assertIn('doc_model', report_values)

    def test_report_template_rendering(self):
        """Test report template rendering"""
        summary = self.create_test_summary()
        
        # Create attendance data
        self.create_attendance_data(summary)
        
        # Generate report
        report = self.env['report.hr_attendance_and_ot_summary.report_att_summary']
        report_values = report._get_report_values(summary.ids)
        
        # Check template rendering
        self.assertIn('docs', report_values)
        self.assertIsInstance(report_values['docs'], list)

    def test_report_data_validation(self):
        """Test report data validation"""
        summary = self.create_test_summary()
        
        # Create attendance data
        self.create_attendance_data(summary)
        
        # Generate report
        report = self.env['report.hr_attendance_and_ot_summary.report_att_summary']
        report_values = report._get_report_values(summary.ids)
        
        # Validate report data
        self.assertIn('docs', report_values)
        self.assertIn('doc_ids', report_values)
        self.assertIn('doc_model', report_values)
        self.assertEqual(report_values['doc_model'], 'hr.attendance.summary')

    def test_report_performance(self):
        """Test report generation performance"""
        summary = self.create_test_summary()
        
        # Create large dataset
        self.create_large_attendance_data(summary)
        
        # Generate report
        start_time = datetime.now()
        report = self.env['report.hr_attendance_and_ot_summary.report_att_summary']
        report_values = report._get_report_values(summary.ids)
        end_time = datetime.now()
        
        # Check processing time
        processing_time = (end_time - start_time).total_seconds()
        self.assertLess(processing_time, 15.0)  # Should complete within 15 seconds
        
        # Check report values
        self.assertIn('docs', report_values)
        self.assertIn('doc_ids', report_values)
        self.assertIn('doc_model', report_values)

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

    def create_attendance_data(self, summary):
        """Create basic attendance data"""
        summary_line = self.env['hr.attendance.summary.line'].create({
            'att_summary_id': summary.id,
            'employee_id': self.employee.id,
            'salary_days': 31,
            'present_days': 25,
            'nis_days': 0,
            'holidays_days': 2,
            'leave_days': 1,
            'unpaid_holidays': 0,
            'absent_deduction_days': 3,
            'deduction_days': 0,
            'late_hrs': 0.0,
            'schedule_ot_hrs': 0.0,
            'cal_ot_hrs': 0.0,
            'extra_ot': 0.0,
        })

    def create_multi_department_data(self, summary):
        """Create attendance data for multiple departments"""
        # Create additional department
        dept2 = self.env['hr.department'].create({
            'name': 'Test Department 2',
            'company_id': self.company.id,
        })
        
        # Create employee in second department
        emp2 = self.env['hr.employee'].create({
            'name': 'Test Employee 2',
            'company_id': self.company.id,
            'department_id': dept2.id,
            'job_id': self.job_position.id,
            'default_operating_unit_id': self.operating_unit.id,
            'is_monitor_attendance': True,
            'is_executive': False,
        })
        
        # Create summary lines for both employees
        self.create_attendance_data(summary)
        self.env['hr.attendance.summary.line'].create({
            'att_summary_id': summary.id,
            'employee_id': emp2.id,
            'salary_days': 31,
            'present_days': 28,
            'nis_days': 0,
            'holidays_days': 1,
            'leave_days': 0,
            'unpaid_holidays': 0,
            'absent_deduction_days': 2,
            'deduction_days': 0,
            'late_hrs': 0.0,
            'schedule_ot_hrs': 0.0,
            'cal_ot_hrs': 0.0,
            'extra_ot': 0.0,
        })

    def create_detailed_attendance_data(self, summary):
        """Create detailed attendance data"""
        summary_line = self.create_attendance_data(summary)
        
        # Create present day records
        for i in range(5):
            self.env['hr.attendance.present.day'].create({
                'att_summary_line_id': summary_line.id,
                'date': date(2024, 1, i + 1),
                'check_in': datetime(2024, 1, i + 1, 9, 0),
                'check_out': datetime(2024, 1, i + 1, 17, 0),
                'duration': 8.0,
                'working_hours': 8.0,
                'break_time': 0.0,
            })

    def create_overtime_data(self, summary):
        """Create overtime data"""
        summary_line = self.create_attendance_data(summary)
        summary_line.schedule_ot_hrs = 10.0
        summary_line.cal_ot_hrs = 8.0
        summary_line.extra_ot = 5.0

    def create_late_arrival_data(self, summary):
        """Create late arrival data"""
        summary_line = self.create_attendance_data(summary)
        summary_line.late_hrs = 5.0
        summary_line.deduction_days = 2

    def create_absence_data(self, summary):
        """Create absence data"""
        summary_line = self.create_attendance_data(summary)
        summary_line.absent_deduction_days = 3

    def create_working_hours_data(self, summary):
        """Create working hours data"""
        summary_line = self.create_attendance_data(summary)
        summary_line.working_hours = 200.0
        summary_line.working_schedule_hours = 180.0

    def create_large_attendance_data(self, summary):
        """Create large attendance dataset"""
        # Create multiple employees and summary lines
        for i in range(50):
            emp = self.env['hr.employee'].create({
                'name': f'Test Employee {i}',
                'company_id': self.company.id,
                'department_id': self.department.id,
                'job_id': self.job_position.id,
                'default_operating_unit_id': self.operating_unit.id,
                'is_monitor_attendance': True,
                'is_executive': False,
            })
            
            self.env['hr.attendance.summary.line'].create({
                'att_summary_id': summary.id,
                'employee_id': emp.id,
                'salary_days': 31,
                'present_days': 25,
                'nis_days': 0,
                'holidays_days': 2,
                'leave_days': 1,
                'unpaid_holidays': 0,
                'absent_deduction_days': 3,
                'deduction_days': 0,
                'late_hrs': 0.0,
                'schedule_ot_hrs': 0.0,
                'cal_ot_hrs': 0.0,
                'extra_ot': 0.0,
            }) 