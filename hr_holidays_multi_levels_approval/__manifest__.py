{
    "name": "Holidays multi levels approval",
    "version": "1.0.1",
    'author': 'Binary Quest Limited',
    'website': 'https://www.binaryquest.com',
    'category': 'Human Resources',
    'summary': 'This module enables multi-level, configurable approval for employee leave requests.',

    'images': ['static/description/banner.jpg'],
    'depends': [
        'hr_holidays',
        'hr_holidays_settings',
        'hr_operating_unit',
    ],
    'data': [
        'security/ir.model.access.csv',
        'security/hr_employee_security.xml',
        # 'security/hr_holidays_security.xml',
        'views/employee.xml',
        'views/holidays.xml',
        'views/res_config_settings_views.xml',
        ],
    'demo': [],
    'qweb': [],
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}

