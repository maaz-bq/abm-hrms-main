{
    'name': 'HR Attendance',
    'version': "1.0.2",
    'author':  'Binary Quest Limited',
    'website': 'https://www.binaryquest.com',
    'license': 'LGPL-3',
    'category': 'Human Resources',
    'summary': 'This module handles request of HR Attendance',
    'description': "Complete HR Attendance Program",
    'depends': [
        'hr_attendance',
        'hr_operating_unit',
        ],
    'data': [
        'views/hr_attendance_view.xml',
        'views/hr_emp_map_to_device.xml',
    ],
    'installable': True,
    'application': False,
}
