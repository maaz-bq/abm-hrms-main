
{
    "name": "GBS HR Department Sequence",
    'summary': 'This module efficiently manages departmental hierarchies with parent-child relationships and custom sequence ordering',
    'sequence': 99,
    'author':  'Binary Quest Limited',
    'website': 'https://www.binaryquest.com',
    'license': 'OEEL-1',
    'version': "1.0.1",
    "category": "Human Resources",
    "depends": ["hr"],
    "data": [
        "security/ir.model.access.csv",
        "views/hr_department_view.xml",
    ],
    'installable': True,
    'application': True
}
