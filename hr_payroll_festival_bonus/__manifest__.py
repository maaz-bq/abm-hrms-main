{
    'name': 'HR Payroll Festival Bonus',
    'summary': 'Configurable festival bonus with rules based on length of service',
    'author': 'Odoo Bangladesh',
    'website': 'www.odoo.com.bd',
    'category': 'HR Payroll',
    'version': "2.0.0",
    'license': 'OEEL-1',
    'depends': [
        'hr_payroll_community',
        'bquick_employee_seniority',
    ],
    'data': [
        'security/ir.model.access.csv',
        'data/data.xml',
        'views/hr_festival_type_views.xml',
        'views/inherited_hr_payslip.xml',
    ],
    'installable': True,
    'application': False,
}