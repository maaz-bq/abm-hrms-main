{
    'name': 'Holidays Multi Levels Approval — Staged',
    'version': '18.0.1.9.1',
    'author': 'Binary Quest Limited',
    'website': 'https://www.binaryquest.com',
    'category': 'Human Resources',
    'summary': 'Extend multi-level leave approval with HR, Audit, and Head of HR stages.',
    'depends': [
        'hr_staged_approval',
        'hr_holidays_multi_levels_approval',
    ],
    'data': [
        'security/hr_leave_employee_security.xml',
        'security/hr_leave_allocation_security.xml',
        'security/ir.model.access.csv',
        'views/hr_leave_views.xml',
        'views/hr_leave_menu.xml',
        'views/hr_leave_allocation_views.xml',
    ],
    'post_init_hook': 'post_init_hook',
    'license': 'LGPL-3',
    'installable': True,
    'application': False,
    'assets': {
        'web.assets_backend': [
            'hr_holidays_multi_levels_approval_staged/static/src/**/*',
        ],
    },
}
