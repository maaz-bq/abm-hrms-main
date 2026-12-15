# -*- coding: utf-8 -*-
{
    'name': "Bquick Database Backup",
    'version': '1.0.0',
    'summary': """Generate automatic backup of databases and store to local, s3 or remote server""",
    'description': """This module has been developed for creating database 
    backups automatically and store it to the different locations.""",
    'author': "Binary Quest Limited",
    'website': "https://www.binaryquest.com",
    'company': 'Binary Quest Limited',
    'maintainer': 'Binary Quest Limited',
    'category': 'Tools',
    'depends': ['base', 'mail'],
    'external_dependencies': {
        'python': ['boto3', 'botocore', 'paramiko', 'requests'],
    },
    'data': [
        'security/ir.model.access.csv',
        'data/ir_cron_data.xml',
        'views/db_backup_configure_views.xml'
    ],
    'license': 'LGPL-3',
    'images': ['static/description/banner.jpg'],
    'installable': True,
    'auto_install': False,
    'application': False,
}
