# -*- coding: utf-8 -*-
##############################################################################
#
#    OpenERP, Open Source Management Solution
#    Copyright (C) 2015 Binary Quest Limited (<https://www.binaryquest.com>).
#
#    For Module Support : info@binaryquest.com
#
##############################################################################

{
    'name': 'Attendance Dashboard Advanced | Employee Attendance Calendar',
    'version': '1.0.1',
    'sequence': 1,
    'category': 'Generic Modules/Human Resources',
    'description':
        """
        Employee Attendance Monthly Dashboard Odoo App, designed to revolutionize your attendance management. This intuitive app provides a comprehensive attendance dashboard where you can see employees with their job designations and day-wise attendance on one screen. The app displays check-in and check-out times along with the total hours worked each day. If an employee is on leave, it is clearly shown. For weekends, the app manages days off based on the employee’s work schedule, and global holidays are also accounted for. If an employee does not have leave, weekend, attendance, or a holiday marked, they are displayed as absent for that day.

The app features a flexible calendar that allows you to switch between months and years effortlessly. On the left side of the screen, you’ll find a summary of monthly attendance, making attendance summary management straightforward. A unique feature is the ability to click on any holiday, leave, or attendance record to view detailed information. Filters for company, employee, month, and year make it easy to customize the data displayed to suit your needs.

Additionally, the app provides a leave summary for the current month, which can be adjusted using the provided filters. This summary includes the employee’s name, leave dates, and the reason for leave. A view button allows you to see detailed information about specific leave records. The Employee Attendance Monthly Dashboard Odoo App ensures efficient and straightforward attendance management, enhancing your organization’s productivity.

        Attendance Dashboard Attendance Management Attendance Monthly Summary Attendance Report Attendance onscreen Leave Summary Employee Leave Screen Advanced Dashboard Monthwise Employee Attendance Report Excel PDF

    """,
    'summary': 'Attendance Dashboard Employee Attendance Calendar Attendance Management Attendance Monthly Summary Attendance Report Attendance onscreen Leave Summary Employee Leave Screen Advanced Dashboard Monthwise Employee Attendance Report Excel PDF All in One Dashboard All in One Advanced Dashboard Advance Dashboard Odoo HRMS Dashboard All in One hrms Dashboard',
    'depends': ['hr_attendance_and_ot_summary', 'hr_holidays'],
    'data': [
        'security/security.xml',
        'views/attendance_calendar_view.xml',
        'views/menu.xml',
    ],
    'assets': {
        'web.assets_backend': [
            # CSS files
            'bquick_attendance_dashboard/static/src/css/dashboard_new.css',
            'bquick_attendance_dashboard/static/src/css/daily_dashboard.css',
            # External libraries (CDN)
            'https://cdnjs.cloudflare.com/ajax/libs/html2pdf.js/0.10.1/html2pdf.bundle.min.js',
            'https://cdnjs.cloudflare.com/ajax/libs/xlsx/0.18.5/xlsx.full.min.js',
            'https://cdnjs.cloudflare.com/ajax/libs/moment.js/2.29.4/moment.min.js',
            'https://cdnjs.cloudflare.com/ajax/libs/jspdf/2.5.1/jspdf.umd.min.js',
            'https://cdnjs.cloudflare.com/ajax/libs/jspdf-autotable/3.5.31/jspdf.plugin.autotable.min.js',
            # JavaScript files
            'bquick_attendance_dashboard/static/src/js/attendanceDashboard.js',
            'bquick_attendance_dashboard/static/src/js/daily_dashboard.js',
            # XML templates (QWeb)
            'bquick_attendance_dashboard/static/src/xml/attendance_dashboard.xml',
            'bquick_attendance_dashboard/static/src/xml/daily_dashboard.xml',
        ],
    },
    'demo': [],
    'test': [],
    'images': ['images/main_screenshot.gif'],
    'installable': True,
    'application': True,
    'auto_install': False,

    # author and support Details
    'author': 'Binary Quest Limited',
    'website': 'https://www.binaryquest.com/',
    'maintainer': 'Binary Quest Limited',
    'support': 'erp@binaryquest.com',
    'license': 'OEEL-1'
}

# vim:expandtab:smartindent:tabstop=4:softtabstop=4:shiftwidth=4:
