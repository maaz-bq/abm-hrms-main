# -*- coding: utf-8 -*-
##############################################################################
#
#    OpenERP, Open Source Management Solution
#    Copyright (C) 2004-2010 Tiny SPRL (<http://tiny.be>).
#
#    This program is free software: you can redistribute it and/or modify
#    it under the terms of the GNU Affero General Public License as
#    published by the Free Software Foundation, either version 3 of the
#    License, or (at your option) any later version.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU Affero General Public License for more details.
#
#    You should have received a copy of the GNU Affero General Public License
#    along with this program.  If not, see <http://www.gnu.org/licenses/>.
#
##############################################################################

{
    'name' : 'HR Employee Family',
    'version': '16.0.2',
    'license': 'LGPL-3',
    'sequence': 4,
    'summary': 'Adds detailed family information section to employee profiles.',
    'author': 'Binary Quest Limited',
    'company': 'Binary Quest Limited',
    'live_test_url': 'https://showcase.binaryquest.com',
    'website': "https://www.binaryquest.com",
    'category': 'Human Resources',
    'depends' : ['hr',],
    'data' : [
        'security/ir.model.access.csv',
        # 'views/hr_children.xml',
        # 'views/hr_employee_view.xml',
    ],
    'application': False,
    'installable': True,
}

# vim:expandtab:smartindent:tabstop=4:softtabstop=4:shiftwidth=4:
