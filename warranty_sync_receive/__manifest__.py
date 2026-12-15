# -*- coding: utf-8 -*-
{
    'name': 'Warranty Sync Receive',
    'version': '18.0.1.0.0',
    'category': 'Services',
    'summary': 'Receive warranty events from ERP via S2S Peer',
    'description': """
HTTP endpoint POST /warranty/sync authenticated by bquick_s2s_peer. Delegates
to zi.warranty.service on the HRMS warranty host module.
    """,
    'author': 'Binary Quest Limited',
    'license': 'LGPL-3',
    'depends': ['bquick_s2s_peer', 'warranty_service'],
    'data': [
        'data/warranty_sync_receive_data.xml',
    ],
    'installable': True,
    'application': False,
}
