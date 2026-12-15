{
    'name': 'Attendance Settings',
    'version': "1.0.1",
    'license': 'LGPL-3',
    'category': 'Attendances',
    'sequence': 101,
    'summary': 'Customized settings for HR Attendance',
    'description': """
HR Attendance Settings
==========================

This application enables you to change the configurable part
You can manage:
---------------
* Attendance Summary
* Attendance Role
* Attendance Officer group (visible under Attendances; implied by Administrator)
    """,
    'author': 'Binary Quest Limited',
    'website': 'https://www.binaryquest.com',
    'depends': [
        'base',
        'base_setup',
        'hr_attendance',
    ],
    'data': [
        'security/hr_attendance_groups.xml',
        'data/settings_data.xml',
        # 'security/ir.model.access.csv',
        # 'views/hr_attendance_settings_views.xml',
        'views/inherit_res_config_settings_views.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
}
