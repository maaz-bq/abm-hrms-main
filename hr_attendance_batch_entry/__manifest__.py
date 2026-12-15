{
    'name': 'HR Attendance Batch Entry',
    'version': '1.0.0',
    'category': 'HR/Attendance',
    'summary': 'Batch entry of attendance for multiple employees with roster support',
    'author': 'Binary Quest Limited',
    'website': 'https://www.binaryquest.com',
    'license': 'OEEL-1',
    'depends': [
        'mail',
        'hr',
        'hr_attendance',
        'operating_unit',
        'hr_attendance_utility',
    ],
    'data': [
        'security/ir.model.access.csv',
        'data/ir_sequence.xml',
        'views/hr_attendance_batch_entry_views.xml',
    ],
    'installable': True,
    'application': False,
}