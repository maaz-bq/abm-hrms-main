# -*- coding: utf-8 -*-

from odoo.tests.common import TransactionCase
from odoo.tests import tagged
from datetime import date, timedelta
import logging
import uuid

_logger = logging.getLogger(__name__)


@tagged('post_install', '-at_install')
class TestHrEmploymentStagesBase(TransactionCase):
    """Base test class for HR Employment Stages module"""

    def setUp(self):
        """Set up common test data"""
        super(TestHrEmploymentStagesBase, self).setUp()
        
        # Create test company with unique name to avoid conflicts
        company_name = f'Test Company {uuid.uuid4().hex[:8]}'
        self.test_company = self.env['res.company'].create({
            'name': company_name,
        })
        
        # Create test departments
        self.dept1 = self.env['hr.department'].create({
            'name': f'IT Department {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
        })
        
        self.dept2 = self.env['hr.department'].create({
            'name': f'HR Department {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
        })
        
        # Create test employment stages
        self.stage1 = self.env['hr.employment.stage'].create({
            'name': f'Probation {uuid.uuid4().hex[:8]}',
            'code': f'PROB_{uuid.uuid4().hex[:8]}',
            'is_starting_stage': True,
            'company_ids': [(6, 0, [self.test_company.id])],
            'sequence': 1,
        })
        
        self.stage2 = self.env['hr.employment.stage'].create({
            'name': f'Confirmed {uuid.uuid4().hex[:8]}',
            'code': f'CONF_{uuid.uuid4().hex[:8]}',
            'is_starting_stage': False,
            'company_ids': [(6, 0, [self.test_company.id])],
            'sequence': 2,
        })
        
        self.stage3 = self.env['hr.employment.stage'].create({
            'name': f'Senior {uuid.uuid4().hex[:8]}',
            'code': f'SEN_{uuid.uuid4().hex[:8]}',
            'is_starting_stage': False,
            'company_ids': [(6, 0, [self.test_company.id])],
            'sequence': 3,
        })
        
        # Create test employees
        self.employee1 = self.env['hr.employee'].create({
            'name': f'John Doe {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
            'department_id': self.dept1.id,
            'employment_stage_id': self.stage1.id,
            'initial_employment_date': date.today(),
        })
        
        self.employee2 = self.env['hr.employee'].create({
            'name': f'Jane Smith {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
            'department_id': self.dept2.id,
            'employment_stage_id': self.stage2.id,
            'initial_employment_date': date.today() - timedelta(days=30),
        })
        
        self.employee3 = self.env['hr.employee'].create({
            'name': f'Bob Johnson {uuid.uuid4().hex[:8]}',
            'company_id': self.test_company.id,
            'department_id': self.dept1.id,
            'employment_stage_id': self.stage3.id,
            'initial_employment_date': date.today() - timedelta(days=90),
        })

    def tearDown(self):
        """Clean up test data"""
        super(TestHrEmploymentStagesBase, self).tearDown()

    def create_test_company(self, name=None):
        """Helper method to create a test company"""
        if not name:
            name = f'Test Company {uuid.uuid4().hex[:8]}'
        return self.env['res.company'].create({
            'name': name,
        })

    def create_test_department(self, name=None, company_id=None):
        """Helper method to create a test department"""
        if not name:
            name = f'Test Department {uuid.uuid4().hex[:8]}'
        if not company_id:
            company_id = self.test_company.id
        return self.env['hr.department'].create({
            'name': name,
            'company_id': company_id,
        })

    def create_test_stage(self, name=None, code=None, is_starting=False, company_ids=None):
        """Helper method to create a test employment stage"""
        if not name:
            name = f'Test Stage {uuid.uuid4().hex[:8]}'
        if not code:
            code = f'TEST_{uuid.uuid4().hex[:8]}'
        if not company_ids:
            company_ids = [(6, 0, [self.test_company.id])]
        return self.env['hr.employment.stage'].create({
            'name': name,
            'code': code,
            'is_starting_stage': is_starting,
            'company_ids': company_ids,
            'sequence': 1,
        })

    def create_test_employee(self, name=None, company_id=None, department_id=None, stage_id=None):
        """Helper method to create a test employee"""
        if not name:
            name = f'Test Employee {uuid.uuid4().hex[:8]}'
        if not company_id:
            company_id = self.test_company.id
        if not department_id:
            department_id = self.dept1.id
        if not stage_id:
            stage_id = self.stage1.id
        return self.env['hr.employee'].create({
            'name': name,
            'company_id': company_id,
            'department_id': department_id,
            'employment_stage_id': stage_id,
            'initial_employment_date': date.today(),
        })

    def create_test_history(self, employee_id, stage_id, effective_date=None, change_type='manual'):
        """Helper method to create test employment history"""
        if not effective_date:
            effective_date = date.today()
        return self.env['hr.employment.stage.history'].create({
            'employee_id': employee_id,
            'employment_stage_id': stage_id,
            'effective_date': effective_date,
            'is_current': True,
            'change_type': change_type,
            'changed_by': self.env.user.id,
            'change_reason': f'Test change {uuid.uuid4().hex[:8]}',
        })

    def assert_employee_stage(self, employee, expected_stage):
        """Helper method to assert employee stage"""
        self.assertEqual(employee.employment_stage_id, expected_stage)
        self.assertEqual(employee.employment_stage_id.name, expected_stage.name)

    def assert_history_record(self, employee, stage, effective_date=None):
        """Helper method to assert history record exists"""
        if not effective_date:
            effective_date = date.today()
        history = self.env['hr.employment.stage.history'].search([
            ('employee_id', '=', employee.id),
            ('employment_stage_id', '=', stage.id),
            ('effective_date', '=', effective_date),
            ('is_current', '=', True)
        ])
        self.assertTrue(history, f'History record not found for employee {employee.name} and stage {stage.name}')

    def get_employees_by_stage(self, stage):
        """Helper method to get employees by stage"""
        return self.env['hr.employee'].search([('employment_stage_id', '=', stage.id)])

    def get_employees_by_company(self, company):
        """Helper method to get employees by company"""
        return self.env['hr.employee'].search([('company_id', '=', company.id)])

    def get_employees_by_department(self, department):
        """Helper method to get employees by department"""
        return self.env['hr.employee'].search([('department_id', '=', department.id)])
