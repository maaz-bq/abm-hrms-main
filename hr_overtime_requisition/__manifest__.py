{
    'name': 'HR OverTime Requisition',
    'summary': 'This module enables overtime request submission with approval tracking and history.',
    'author':  'Binary Quest Limited',
    'website': 'https://www.binaryquest.com',
    'category': 'HR Attendance',
    'version': '18.0.1.0.7',
    'license': 'OEEL-1',
    'depends': [
        'hr_attendance',
        'hr_holidays_multi_levels_approval',
        # default_operating_unit_id / operating_unit_ids are referenced by the
        # officer record rule
        'hr_operating_unit',
        ],
    'data': [
        'security/ir.model.access.csv',
        'security/ir_rule.xml',
        'views/hr_overtime_requisition_view.xml'
    ],
    'installable': True,
    'application': True,
}
