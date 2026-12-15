# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models, _


class EmployeeJoiningExitWizard(models.TransientModel):
    _name = 'employee.joining.exit.wizard'
    _description = 'Employee Joining and Exit Report Wizard'

    start_date = fields.Date('Start Date', required=True)
    end_date = fields.Date('End Date', required=True)
    company_ids = fields.Many2many('res.company', string='Company(s)', required=False)
    department_ids = fields.Many2many('hr.department', string='Department(s)', required=False)
    work_location_ids = fields.Many2many('hr.work.location', string='Work Location(s)', required=False)
    report_type = fields.Selection([
        ('joining', 'Employee Joining Report'),
        ('exit', 'Employee Exit Report'),
    ], string='Report Type', required=True, default='joining')

    def _get_employees_joining(self):
        """Get employees for joining report based on initial_employment_date"""
        domain = [
            ('initial_employment_date', '>=', self.start_date),
            ('initial_employment_date', '<=', self.end_date),
        ]
        
        if self.company_ids:
            domain.append(('company_id', 'in', self.company_ids.ids))
        if self.department_ids:
            domain.append(('department_id', 'in', self.department_ids.ids))
        if self.work_location_ids:
            domain.append(('work_location_id', 'in', self.work_location_ids.ids))
        
        return self.env['hr.employee'].search(domain, order='company_id, department_id, work_location_id, name')

    def _get_employees_exit(self):
        """Get employees for exit report based on last_employment_date"""
        domain = [
            ('last_employment_date', '>=', self.start_date),
            ('last_employment_date', '<=', self.end_date),
        ]
        
        if self.company_ids:
            domain.append(('company_id', 'in', self.company_ids.ids))
        if self.department_ids:
            domain.append(('department_id', 'in', self.department_ids.ids))
        if self.work_location_ids:
            domain.append(('work_location_id', 'in', self.work_location_ids.ids))
        
        return self.env['hr.employee'].with_context(active_test=False).search(domain, order='company_id, department_id, work_location_id, name')

    def _prepare_report_data(self):
        """Prepare data for the report"""
        if self.report_type == 'joining':
            employees = self._get_employees_joining()
        else:
            employees = self._get_employees_exit()
        
        # Get unique work locations and departments
        work_locations = employees.mapped('work_location_id').filtered(lambda x: x)
        departments = employees.mapped('department_id').filtered(lambda x: x)
        
        # Get company name(s)
        if self.company_ids:
            company_name = ', '.join(self.company_ids.mapped('name'))
        elif employees:
            # Get unique companies from employees
            companies = employees.mapped('company_id').filtered(lambda x: x)
            company_name = ', '.join(companies.mapped('name')) if companies else self.env.company.name
        else:
            company_name = self.env.company.name
        
        # Prepare employee data
        employee_data = []
        for emp in employees:
            # Get contract wage - try contract_id first, then get latest from contract_ids
            wage = 0.0
            if hasattr(emp, 'contract_id') and emp.contract_id:
                wage = emp.contract_id.wage or 0.0
            elif hasattr(emp, 'contract_ids') and emp.contract_ids:
                # Get the latest contract
                latest_contract = emp.contract_ids.sorted('date_start', reverse=True)[0]
                wage = latest_contract.wage or 0.0
            
            # For exit reports, exit date is the last employment date
            if self.report_type == 'exit':
                exit_date = emp.last_employment_date or ''
            else:
                exit_date = ''
            
            employee_data.append({
                'employee_id': emp.identification_id or '',
                'employee_name': emp.name or '',
                'join_date': emp.initial_employment_date or '',
                'exit_date': exit_date,
                'department': emp.department_id.name if emp.department_id else '',
                'designation': emp.job_id.name if emp.job_id else '',
                'work_location': emp.work_location_id.name if emp.work_location_id else '',
                'gross_salary': wage,
                'company': emp.company_id.name if emp.company_id else '',
                'confirmation_date': '',
                'remarks': '',
            })
        
        return {
            'company_name': company_name,
            'report_title': 'Employee Joining Report' if self.report_type == 'joining' else 'Employee Exit Report',
            'work_locations': ', '.join(work_locations.mapped('name')),
            'departments': ', '.join(departments.mapped('name')),
            'start_date': self.start_date,
            'end_date': self.end_date,
            'employees': employee_data,
        }

    def generate_joining_report(self):
        """Generate Employee Joining Report"""
        self.report_type = 'joining'
        data = self._prepare_report_data()
        return self.env.ref('hr_employee_joining_exit_report.action_employee_joining_xlsx').report_action(self, data=data)

    def generate_exit_report(self):
        """Generate Employee Exit Report"""
        self.report_type = 'exit'
        data = self._prepare_report_data()
        return self.env.ref('hr_employee_joining_exit_report.action_employee_exit_xlsx').report_action(self, data=data)

