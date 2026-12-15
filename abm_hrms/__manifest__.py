# -*- coding: utf-8 -*-
{
    'name': "ABM HRMS",

    'summary': "ABM HRMS",

    'description': """
Long description of module's purpose
    """,

    'author': "Binary Quest Limited",
    'website': "https://www.binaryquest.com",

    
    'category': 'Human Resources/Employees',
    'version': '0.4',


    'depends': ['base','hr'],

    'data': [
        'security/ir.model.access.csv',
        'views/division_views.xml',
        'views/district_views.xml',
        'views/district_thana_views.xml',
        'views/postcode_views.xml',
        'views/hr_employee_education_views.xml',
        'views/menus.xml',
        'views/inherited_hr_employee.xml',
        'views/hr_work_location_views.xml',
    ],
    'license': 'LGPL-3',
}

