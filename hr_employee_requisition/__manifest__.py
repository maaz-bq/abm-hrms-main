{
    'name': 'Employee / Manpower Requisition',
    'version': "1.0.0",

    'author': 'Binary Quest Limited',
    'website': 'https://www.binaryquest.com',
    'license': 'LGPL-3',
    'category': 'Human Resources',
    'summary': 'This module enables detailed employee requisitions for streamlined recruitment.',
    'description': """""",
    'sequence': 4,
    'depends': [
                'hr_skills',
                "hr_recruitment",
                ],
    'data': [
        'security/ir.model.access.csv',
        'data/sequence.xml',
        'views/employee_requisition_views.xml',
        'views/employee_requisition_line_views.xml',
             ],
    'auto_install': False,
    'application': False,
    'installable': True,
}
