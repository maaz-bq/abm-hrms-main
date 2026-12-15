{
    'name': 'HR Employee Joining and Exit Report',
    'summary': 'Generates Employee Joining and Exit Reports in XLSX format',
    'author': 'Binary Quest Limited',
    'website': 'www.binaryquest.com',
    'license': 'LGPL-3',
    'category': 'Human Resources',
    'version': "1.0.0",
    'depends': [
        'hr',
        'bquick_employee_seniority',
        'report_xlsx',
    ],
    'data': [
        'security/ir.model.access.csv',
        'wizard/employee_joining_exit_wizard_view.xml',
        'reports/employee_joining_xlsx.xml',
        'reports/employee_exit_xlsx.xml',
    ],
    'description': 'Generates Employee Joining and Exit Reports in XLSX format',
    'installable': True,
    'application': False,
}
