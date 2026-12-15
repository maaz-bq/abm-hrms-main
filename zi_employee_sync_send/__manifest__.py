# -*- coding: utf-8 -*-
{
    'name': 'ZI Employee Sync Send',
    'version': '18.0.1.0.10',
    'category': 'Human Resources',
    'summary': 'Send missing employees from HRMS to company ERP',
    'description': """
HRMS side of employee sync. Sends employees, including archived ones, to a
company ERP through S2S Peer. An archived HRMS employee is created archived
on the ERP when that Employee ID is not already there. Job Location and
Private Address are updated on an existing ERP employee when they are set
on HRMS.
Pair with zi_employee_sync_receive on the ERP.

Routing uses S2S Instance on res.company. The token and the request body are
not logged. Failed creates can be downloaded as an XLSX from
Employees → Configuration → Sync employees to company ERP.
    """,
    'author': 'Binary Quest Limited',
    'website': 'https://www.binaryquest.com',
    'license': 'LGPL-3',
    'depends': ['abm_hrms', 'bquick_s2s_peer', 'hr'],
    'external_dependencies': {
        'python': ['xlsxwriter'],
    },
    'data': [
        'security/ir.model.access.csv',
        'data/zi_employee_sync_send_cron.xml',
        'views/zi_employee_sync_send_wizard_views.xml',
    ],
    'installable': True,
    'application': False,
}
