{
    'name': 'HR Holiday Duration Calculation',
    'author':  'Binary Quest Limited',
    'website': 'https://www.binaryquest.com',
    'license': 'OEEL-1',
    'version': "1.0.2",
    'category': 'Human Resources',
    'summary': 'Simple holiday duration calculation option',
    'description': """
        This module adds an "Include day-off" option to leave types.
        When enabled, duration is calculated as (end_date - start_date + 1) 
        without considering weekends, holidays, or working calendars.
    """,
    'depends': ['hr_holidays'],
    'data': [
        'views/hr_leave_type_views.xml',
    ],
    'installable': True,
    'auto_install': False,
    'post_init_hook': 'post_init_hook',
}