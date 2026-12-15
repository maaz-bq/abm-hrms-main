# -*- coding: utf-8 -*-
#############################################################################
{
    'name': 'HR Payroll Period',
    'version': '18.0.1.0.0',
    'category': 'Human Resources',
    'summary': 'Add date.range period support to payroll runs and payslips',
    'description': """
        This module extends hr.payslip.run and hr.payslip models to:
        - Add period_id field (date.range) for selecting monthly periods
        - Automatically update date_start/date_end (or date_from/date_to) when period changes
        - Make date fields readonly when period_id is used
        - Update payslip name to use period name instead of month-year format
    """,
    'author': 'ABM HRMS',
    'depends': [
        'hr_payroll_community',
        'date_range',
        'hr_holiday_year',
    ],
    'data': [
        'views/hr_payslip_run_views.xml',
        'views/hr_payslip_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
