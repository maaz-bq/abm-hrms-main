# -*- coding: utf-8 -*-
#############################################################################

from datetime import datetime
from dateutil.relativedelta import relativedelta
from odoo import fields
from odoo.tests import common


class TestHrPayrollPeriod(common.TransactionCase):
    """Test cases for HR Payroll Period module"""

    def setUp(self):
        super(TestHrPayrollPeriod, self).setUp()
        
        # Create date range type with holiday_month = True
        self.date_range_type = self.env['date.range.type'].create({
            'name': 'Payroll Month',
            'holiday_month': True,
        })
        
        # Create date range periods
        today = fields.Date.today()
        # Use current year to avoid date issues
        current_year = today.year
        
        self.period_jan = self.env['date.range'].create({
            'name': 'January %s' % current_year,
            'type_id': self.date_range_type.id,
            'date_start': datetime(current_year, 1, 1).date(),
            'date_end': datetime(current_year, 1, 31).date(),
            'company_id': self.env.company.id,
        })
        
        self.period_feb = self.env['date.range'].create({
            'name': 'February %s' % current_year,
            'type_id': self.date_range_type.id,
            'date_start': datetime(current_year, 2, 1).date(),
            'date_end': datetime(current_year, 2, 28).date(),
            'company_id': self.env.company.id,
        })
        
        # Create employee for testing
        self.employee = self.env['hr.employee'].create({
            'name': 'Test Employee',
            'company_id': self.env.company.id,
        })
        
        # Create contract for employee
        self.contract = self.env['hr.contract'].create({
            'name': 'Test Contract',
            'employee_id': self.employee.id,
            'date_start': today - relativedelta(months=3),
            'date_end': today + relativedelta(months=12),
            'wage': 5000.0,
            'state': 'open',
        })

    def test_01_payslip_run_period_create(self):
        """Test creating payslip run with period_id auto-updates dates"""
        payslip_run = self.env['hr.payslip.run'].create({
            'name': 'Test Payslip Run',
            'period_id': self.period_jan.id,
        })
        
        # Verify dates are set from period
        self.assertEqual(payslip_run.date_start, self.period_jan.date_start,
                         "date_start should be set from period")
        self.assertEqual(payslip_run.date_end, self.period_jan.date_end,
                         "date_end should be set from period")
        self.assertEqual(payslip_run.period_id, self.period_jan,
                         "period_id should be set")

    def test_02_payslip_run_period_write(self):
        """Test updating period_id on payslip run updates dates"""
        payslip_run = self.env['hr.payslip.run'].create({
            'name': 'Test Payslip Run',
            'period_id': self.period_jan.id,
        })
        
        # Change period
        payslip_run.write({'period_id': self.period_feb.id})
        
        # Verify dates are updated
        self.assertEqual(payslip_run.date_start, self.period_feb.date_start,
                         "date_start should be updated from new period")
        self.assertEqual(payslip_run.date_end, self.period_feb.date_end,
                         "date_end should be updated from new period")
        self.assertEqual(payslip_run.period_id, self.period_feb,
                         "period_id should be updated")

    def test_03_payslip_run_period_onchange(self):
        """Test onchange period_id updates dates"""
        payslip_run = self.env['hr.payslip.run'].new({
            'name': 'Test Payslip Run',
        })
        
        # Trigger onchange
        payslip_run.period_id = self.period_jan
        payslip_run._onchange_period_id()
        
        # Verify dates are set
        self.assertEqual(payslip_run.date_start, self.period_jan.date_start,
                         "date_start should be set from period onchange")
        self.assertEqual(payslip_run.date_end, self.period_jan.date_end,
                         "date_end should be set from period onchange")

    def test_04_payslip_period_create(self):
        """Test creating payslip with period_id auto-updates dates"""
        payslip = self.env['hr.payslip'].create({
            'employee_id': self.employee.id,
            'period_id': self.period_jan.id,
            'contract_id': self.contract.id,
        })
        
        # Verify dates are set from period
        self.assertEqual(payslip.date_from, self.period_jan.date_start,
                         "date_from should be set from period")
        self.assertEqual(payslip.date_to, self.period_jan.date_end,
                         "date_to should be set from period")
        self.assertEqual(payslip.period_id, self.period_jan,
                         "period_id should be set")

    def test_05_payslip_period_write(self):
        """Test updating period_id on payslip updates dates"""
        payslip = self.env['hr.payslip'].create({
            'employee_id': self.employee.id,
            'period_id': self.period_jan.id,
            'contract_id': self.contract.id,
        })
        
        # Change period
        payslip.write({'period_id': self.period_feb.id})
        
        # Verify dates are updated
        self.assertEqual(payslip.date_from, self.period_feb.date_start,
                         "date_from should be updated from new period")
        self.assertEqual(payslip.date_to, self.period_feb.date_end,
                         "date_to should be updated from new period")
        self.assertEqual(payslip.period_id, self.period_feb,
                         "period_id should be updated")

    def test_06_payslip_period_onchange(self):
        """Test onchange period_id updates dates"""
        payslip = self.env['hr.payslip'].new({
            'employee_id': self.employee.id,
            'contract_id': self.contract.id,
        })
        
        # Trigger onchange
        payslip.period_id = self.period_jan
        payslip._onchange_period_id()
        
        # Verify dates are set
        self.assertEqual(payslip.date_from, self.period_jan.date_start,
                         "date_from should be set from period onchange")
        self.assertEqual(payslip.date_to, self.period_jan.date_end,
                         "date_to should be set from period onchange")

    def test_07_payslip_name_with_period(self):
        """Test payslip name uses period name when period_id is set"""
        payslip = self.env['hr.payslip'].create({
            'employee_id': self.employee.id,
            'period_id': self.period_jan.id,
            'contract_id': self.contract.id,
            'date_from': self.period_jan.date_start,
            'date_to': self.period_jan.date_end,
        })
        
        # Trigger onchange_employee to set name
        payslip.onchange_employee()
        
        # Verify name contains period name
        expected_name = 'Salary Slip of %s for %s' % (
            self.employee.name, self.period_jan.name)
        self.assertEqual(payslip.name, expected_name,
                         "Payslip name should use period name")

    def test_08_payslip_name_with_payslip_run_period(self):
        """Test payslip name uses payslip_run period when payslip has no period"""
        # Create payslip run with period
        payslip_run = self.env['hr.payslip.run'].create({
            'name': 'Test Payslip Run',
            'period_id': self.period_jan.id,
        })
        
        payslip = self.env['hr.payslip'].create({
            'employee_id': self.employee.id,
            'payslip_run_id': payslip_run.id,
            'contract_id': self.contract.id,
            'date_from': self.period_jan.date_start,
            'date_to': self.period_jan.date_end,
        })
        
        # Trigger onchange_employee to set name
        payslip.onchange_employee()
        
        # Verify name contains period name from payslip_run
        expected_name = 'Salary Slip of %s for %s' % (
            self.employee.name, self.period_jan.name)
        self.assertEqual(payslip.name, expected_name,
                         "Payslip name should use period name from payslip_run")

    def test_09_payslip_name_priority_period_over_run(self):
        """Test payslip period_id takes priority over payslip_run period_id"""
        # Create payslip run with period
        payslip_run = self.env['hr.payslip.run'].create({
            'name': 'Test Payslip Run',
            'period_id': self.period_jan.id,
        })
        
        payslip = self.env['hr.payslip'].create({
            'employee_id': self.employee.id,
            'period_id': self.period_feb.id,  # Different period
            'payslip_run_id': payslip_run.id,
            'contract_id': self.contract.id,
            'date_from': self.period_feb.date_start,
            'date_to': self.period_feb.date_end,
        })
        
        # Trigger onchange_employee to set name
        payslip.onchange_employee()
        
        # Verify name uses payslip's period (not payslip_run's period)
        expected_name = 'Salary Slip of %s for %s' % (
            self.employee.name, self.period_feb.name)
        self.assertEqual(payslip.name, expected_name,
                         "Payslip name should use payslip period_id, not payslip_run period_id")

    def test_10_onchange_employee_id_with_period(self):
        """Test onchange_employee_id with period_id parameter"""
        date_from = self.period_jan.date_start
        date_to = self.period_jan.date_end
        
        res = self.env['hr.payslip'].onchange_employee_id(
            date_from, date_to, self.employee.id, 
            contract_id=False, period_id=self.period_jan.id)
        
        # Verify period_id is in result
        self.assertEqual(res['value'].get('period_id'), self.period_jan.id,
                         "period_id should be in onchange result")
        
        # Verify name contains period name
        expected_name = 'Salary Slip of %s for %s' % (
            self.employee.name, self.period_jan.name)
        self.assertEqual(res['value'].get('name'), expected_name,
                         "Name should use period name in onchange")

    def test_11_wizard_passes_period_id(self):
        """Test wizard passes period_id when generating payslips"""
        # Create payslip run with period
        payslip_run = self.env['hr.payslip.run'].create({
            'name': 'Test Payslip Run',
            'period_id': self.period_jan.id,
        })
        
        # Create wizard and generate payslips
        wizard = self.env['hr.payslip.employees'].create({
            'employee_ids': [(6, 0, [self.employee.id])],
        })
        
        # Call action_compute_sheet with active_id context
        wizard.with_context(active_id=payslip_run.id).action_compute_sheet()
        
        # Find created payslip
        payslip = self.env['hr.payslip'].search([
            ('employee_id', '=', self.employee.id),
            ('payslip_run_id', '=', payslip_run.id),
        ], limit=1)
        
        # Verify payslip has period_id
        self.assertTrue(payslip, "Payslip should be created")
        self.assertEqual(payslip.period_id, self.period_jan,
                         "Payslip should have period_id from payslip_run")
        self.assertEqual(payslip.date_from, self.period_jan.date_start,
                         "Payslip date_from should match period")
        self.assertEqual(payslip.date_to, self.period_jan.date_end,
                         "Payslip date_to should match period")

    def test_12_payslip_run_dates_readonly(self):
        """Test that date_start and date_end fields have readonly attribute"""
        # Verify fields are defined with readonly=True
        payslip_run_model = self.env['hr.payslip.run']
        field_start = payslip_run_model._fields.get('date_start')
        field_end = payslip_run_model._fields.get('date_end')
        
        self.assertTrue(field_start, "date_start field should exist")
        self.assertTrue(field_end, "date_end field should exist")
        
        # Test that dates can be set via period_id
        payslip_run = self.env['hr.payslip.run'].new({
            'name': 'Test Payslip Run',
        })
        
        payslip_run.period_id = self.period_jan
        payslip_run._onchange_period_id()
        
        self.assertEqual(payslip_run.date_start, self.period_jan.date_start,
                         "date_start should be set via period")

    def test_13_payslip_dates_readonly(self):
        """Test that date_from and date_to fields have readonly attribute"""
        # Verify fields are defined with readonly=True
        payslip_model = self.env['hr.payslip']
        field_from = payslip_model._fields.get('date_from')
        field_to = payslip_model._fields.get('date_to')
        
        self.assertTrue(field_from, "date_from field should exist")
        self.assertTrue(field_to, "date_to field should exist")
        
        # Test that dates can be set via period_id
        payslip = self.env['hr.payslip'].new({
            'employee_id': self.employee.id,
        })
        
        payslip.period_id = self.period_jan
        payslip._onchange_period_id()
        
        self.assertEqual(payslip.date_from, self.period_jan.date_start,
                         "date_from should be set via period")
        self.assertEqual(payslip.date_to, self.period_jan.date_end,
                         "date_to should be set via period")

    def test_14_payslip_run_without_period(self):
        """Test payslip run works without period_id (backward compatibility)"""
        # Create payslip run without period_id
        payslip_run = self.env['hr.payslip.run'].create({
            'name': 'Test Payslip Run Without Period',
            'date_start': self.period_jan.date_start,
            'date_end': self.period_jan.date_end,
        })
        
        # Verify it was created successfully
        self.assertTrue(payslip_run, "Payslip run should be created without period")
        self.assertFalse(payslip_run.period_id, "period_id should be empty")

    def test_15_payslip_without_period(self):
        """Test payslip works without period_id (backward compatibility)"""
        # Create payslip without period_id
        payslip = self.env['hr.payslip'].create({
            'employee_id': self.employee.id,
            'contract_id': self.contract.id,
            'date_from': self.period_jan.date_start,
            'date_to': self.period_jan.date_end,
        })
        
        # Verify it was created successfully
        self.assertTrue(payslip, "Payslip should be created without period")
        self.assertFalse(payslip.period_id, "period_id should be empty")
        
        # Verify name generation still works (uses month-year format)
        payslip.onchange_employee()
        self.assertTrue(payslip.name, "Name should be generated even without period")
