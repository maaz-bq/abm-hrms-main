# -*- coding: utf-8 -*-
{
    'name': "Bquick HR Attendance API",
    'summary': "Bquick HR Attendance API",
    'description': """Provides API for Bquick HR App with security group restrictions""",
    'author': "Binary Quest Limited",
    'website': "https://www.binaryquest.com",
    'category': 'Human Resources',
    'version': '18.0.1.0.1',
    'depends': ['hr_attendance', 'bquick_geolocation'],
    'data': [
        'security/hr_attendance_api_security.xml',
        'views/hr_attendance_views.xml',
        'views/hr_work_location_views.xml',
        'views/hr_employee_views.xml',
        'views/res_config_settings_views.xml',
    ],
    'license': 'OEEL-1',
    'installable': True,
    'application': False
}