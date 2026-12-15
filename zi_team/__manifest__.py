# -*- coding: utf-8 -*-
{
    'name': 'ZI Team',
    'version': '18.0.1.7.0',
    'category': 'Human Resources',
    'summary': 'HRMS identity: ERP mapping on session login + backends list for Team S2S auth',
    'description': """
Unified Team app (v4) — HRMS side.

* Manual ael/wbl/gdl res.users.id on HRMS res.users
* allow_sales / track_location on res.users (ZI Team tab); returned on login
* Configurable public base URL per company ERP
* /web/session/authenticate (session_info) returns ael/wbl/gdl_user_id, allow_sales,
  track_location, and erp_backends
* JSON-RPC `/api/v4/erp/backends` can refresh the same list (email + employee access_token)
  and the same allow_sales / track_location flags
* ERP auth is long-lived S2S token on each Odoo 13 (zi_team_bridge)
* Does not proxy Team sales/visit APIs. The app calls Odoo 13 directly.
    """,
    'author': 'Binary Quest Limited',
    'license': 'LGPL-3',
    'depends': ['hr'],
    'data': [
        'security/ir.model.access.csv',
        'data/hrms_erp_backend_data.xml',
        'views/hrms_erp_backend_views.xml',
        'views/res_users_views.xml',
        'views/hrms_erp_token_mint_log_views.xml',
    ],
    'installable': True,
    'application': False,
}
