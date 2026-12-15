# -*- coding: utf-8 -*-
{
    'name': 'Warranty Service (HRMS)',
    'version': '18.0.1.0.0',
    'category': 'Services',
    'summary': 'Cross-company warranty registry on HRMS',
    'description': """
Hosts zi.warranty.record — one row per product serial. Applies delivery and
return events from company ERPs (WBL / AEL / GDL). Bondhu activation is a
later extension on top of these records.
    """,
    'author': 'Binary Quest Limited',
    'license': 'LGPL-3',
    'depends': ['base', 'mail'],
    'data': [
        'security/warranty_security.xml',
        'security/ir.model.access.csv',
        'views/zi_warranty_record_views.xml',
    ],
    'installable': True,
    'application': False,
}
