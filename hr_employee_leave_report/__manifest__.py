# -*- coding: utf-8 -*-
{
    'name': "hr_employee_leave_report",
    'summary': """Advanced Employee Leave Reporting""",
    'description': """This module extends the HR functionalities by introducing a comprehensive leave reporting tool for employees. It allows HR managers to generate detailed reports, track leave history, analyze leave trends, and gain insights into employee leave behavior. Fully customizable and compatible with Odoo's HR management system.""",
    'author': "Binary Quest Limited",
    'website': "https://www.binaryquest.com/",
    'category': 'Human Resources',
    'version': '0.1',
    'depends': [
        'base',
        'hr',
        'hr_holiday_year',
        'date_range'
    ],
    'data': [
        'security/ir.model.access.csv',
        'reports/employee_leave_report_template.xml',
        'views/employee_leave_report_action.xml',
        'views/employee_leave_report_wizard.xml',
        'views/management_leave_report_wizard.xml',
        'views/menu.xml',
    ],
    'license': 'LGPL-3',
}
