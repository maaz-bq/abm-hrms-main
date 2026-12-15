# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

{
    "name": "HR Operating Unit",
    'summary': 'This module enables assigning employees to multiple operating units, improving HR management in multi-unit organizations.',
    "version": "1.0.1",
    'author':  'Binary Quest Limited',
    'website': 'https://www.binaryquest.com',
    "license": "OEEL-1",
    # "images": ['static/description/hr_operating_unit_ss2.png'],

    "category": "Human Resources",
    "depends": ["hr", "operating_unit"],
    "data": [
        "security/security.xml",
        "views/hr_employee.xml",
    ],
    "installable": True,
}
