# -*- coding: utf-8 -*-
{
    'name': 'ZI Salary Journal Send',
    'version': '18.0.1.6.28',
    'category': 'Human Resources/Payroll',
    'summary': 'Send salary journal slices from HRMS to company ERP',
    'description': """
HRMS side of salary journal. Builds draft salary journal vouchers on the
company ERP from computed payslips through S2S Peer.

Flow: Prepare Accrual package → Finance approve → Payroll Send once.

Pair with zi_salary_journal_receive on the company ERP.
    """,
    'author': 'Binary Quest Limited',
    'website': 'https://www.binaryquest.com',
    'license': 'LGPL-3',
    'depends': [
        'bquick_s2s_peer',
        'hr_payroll_community',
        'queue_job',
        'zi_employee_sync_send',
        'bus',
    ],
    'data': [
        'security/sj_security.xml',
        'security/ir.model.access.csv',
        'data/queue_job_channel_data.xml',
        'views/account_map_views.xml',
        'views/layout_config_views.xml',
        'views/bank_map_views.xml',
        'views/load_defaults_views.xml',
        'views/package_views.xml',
        'views/send_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'zi_salary_journal_send/static/src/salary_journal_notification.js',
        ],
    },
    'installable': True,
    'application': False,
}
