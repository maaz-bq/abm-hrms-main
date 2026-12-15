# -*- coding: utf-8 -*-
{
    'name': 'Overtime Requisition — Staged Approval',
    'version': '18.0.1.0.2',
    'author': 'Binary Quest Limited',
    'website': 'https://www.binaryquest.com',
    'category': 'Human Resources',
    'summary': 'Supervisor chain + HR / Audit / Head of HR approval for overtime (same as Manual Attendance).',
    'depends': [
        'hr_staged_approval',
        'hr_overtime_requisition',
    ],
    'data': [
        'security/hr_ot_requisition_security.xml',
        'views/hr_overtime_requisition_views.xml',
    ],
    'license': 'LGPL-3',
    'installable': True,
    'application': False,
}
