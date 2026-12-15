{
    'name': 'Employee Seniority',
    'summary': 'Keep Track of Length of Employment',
    'version': "1.0.1",
    'category': 'Human Resources',
    'author':  'Binary Quest Limited',
    'website': 'www.odoo.com.bd',
    'license': 'LGPL-3',
    'depends': [
        'hr',
        'hr_contract',
    ],
    "excludes": ["hr_employee_seniority"],
    "external_dependencies": {
        'python': ['dateutil'],
    },
    'data': [
        'views/employee_views.xml',
    ],
    'installable': True,
}
