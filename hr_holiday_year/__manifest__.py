{
    'name': 'HR Holiday Year',
    'summary': """This module organizes and tracks leave using defined holiday year ranges.""",
    'category': 'Human Resources',
    'version': "1.0.0",
    'license': 'OEEL-1',
    'author':  'Binary Quest Limited',
    'website': 'https://www.binaryquest.com',
    'depends': [
        'hr_holidays',
        'date_range',
    ],
    'data': [
        'views/hr_holidays_view.xml',
        'views/date_range_view.xml',
        'data/server_actions.xml',
    ],
    'installable': True,
    'application': False,
}
