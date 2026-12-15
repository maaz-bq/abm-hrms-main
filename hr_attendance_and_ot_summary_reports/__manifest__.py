{
    'name': 'Attendance and OT Summary Reports',
    'author': 'Binary Quest Limited',
    'website': 'https://www.binaryquest.com',
    'category': 'Attendances',
    'version': "1.0.0",
    'license': 'LGPL-3',
    'data': [
        'report/hr_attendance_statistic_report_view.xml',
        'report/hr_attendance_xlsx_action.xml',
    ],
    'depends': [
        'hr_attendance_and_ot_summary',
        'report_xlsx',
    ],
    'description': 'Attendance Details Reports (PDF and XLSX) extracted from hr_attendance_and_ot_summary',
    'installable': True,
    'auto_install': False,
}