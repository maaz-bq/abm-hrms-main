# -*- coding: utf-8 -*-
{
    'name': "HR Employee Tour",

    'description': """
            This module manages Employee's Tours
    """,

    'author': "Binary Quest Limited",
    'website': 'https://www.binaryquest.com',
    'license': 'LGPL-3',
    'category': 'Human Resources',
    'version': '18.0.1.0.0',
    'depends': [
        'hr_manual_attendance',
        'hr_attendance_utility',
        # holidays_approvers is referenced by the officer record rule
        'hr_holidays_multi_levels_approval',
        'hr_staged_approval',
    ],
    'data': [
        'security/ir.model.access.csv',
        'security/ir_rule.xml',
        'data/system_parameters.xml',
        'views/hr_employee_tour.xml',
    ],
    'auto_install': False,
    'application': False,
    'installable': True,
}
