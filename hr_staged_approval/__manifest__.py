{
    'name': 'HR Staged Group Approval',
    'version': '18.0.1.3.1',
    'author': 'Binary Quest Limited',
    'website': 'https://www.binaryquest.com',
    'category': 'Human Resources',
    'summary': 'Shared HR / Audit / Head of HR approval groups and workflow mixin.',
    'depends': [
        'hr',
        'mail',
    ],
    'data': [
        'security/hr_staged_approval_security.xml',
        'security/ir.model.access.csv',
        'wizard/hr_staged_approval_bypass_wizard_views.xml',
        'views/hr_employee_views.xml',
    ],
    'post_init_hook': 'post_init_hook',
    'license': 'LGPL-3',
    'installable': True,
    'application': False,
}
