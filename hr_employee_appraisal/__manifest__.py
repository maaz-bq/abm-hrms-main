# -*- coding: utf-8 -*-
{
    'name': "HR Employee Appraisal",
    'description': """
        Create employee appraisal records that, upon approval, 
        expire old contracts and create new contracts with updated wage and/or job position.
    """,
    'author': 'ABM HRMS',
    'version': "18.0.1.0.0",
    'license': 'LGPL-3',
    "depends": [
        'hr',
        'hr_contract',
        'mail',
    ],
    'data': [
        'security/ir.model.access.csv',
        'security/hr_employee_appraisal_security.xml',
        'data/ir_sequence_data.xml',
        'data/mail_template_data.xml',
        'report/hr_employee_appraisal_report_templates.xml',
        'report/hr_employee_appraisal_reports.xml',
        'wizard/hr_employee_appraisal_add_employees_wizard_views.xml',
        'wizard/hr_employee_appraisal_approve_wizard_views.xml',
        'wizard/hr_employee_appraisal_print_send_wizard_views.xml',
        'views/hr_employee_appraisal_line_views.xml',
        'views/hr_employee_appraisal_views.xml',
        'views/hr_employee_appraisal_menu.xml',
        'views/res_config_settings_views.xml',
    ],
    'summary': """
        Employee appraisal management with approval workflow for wage and job position changes.""",
    'installable': True,
    'application': False,
}
