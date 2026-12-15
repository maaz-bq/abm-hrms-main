# Copyright 2015 2011,2013 Michael Telahun Makonnen <mmakonnen@gmail.com>
# Copyright 2020 InitOS Gmbh
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

{
    "name": "HR Holidays Public",
    "version": "1.1.3",
    "license": "AGPL-3",
    "category": "Human Resources",
    'author':  'Binary Quest Limited',
    'website': 'https://www.binaryquest.com',
    "summary": "This module automatically exclude public holidays from employee leave days.",

    "depends": ["hr_holidays"],
    "data": [
        "data/data.xml",
        "security/ir.model.access.csv",
        "views/hr_holidays_public_view.xml",
        "views/hr_leave_type.xml",
        "wizards/holidays_public_next_year_wizard.xml",
    ],
    "installable": True,
}
