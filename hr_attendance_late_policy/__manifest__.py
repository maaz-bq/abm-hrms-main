{
    'name': 'Late Attendance Policy',
    'version': "1.0.1",
    'license': 'LGPL-3',
    'category': 'Attendances',
    'sequence': 101,
    'summary': 'Customized settings for HR Attendance',
    'author': 'Binary Quest Limited',
    'website': 'www.binaryquest.com',
    'depends': [
        'hr_attendance',
        'operating_unit'
    ],
    'data': [
        'security/ir.model.access.csv',
        'views/late_attendance_policy_form.xml'
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
}
