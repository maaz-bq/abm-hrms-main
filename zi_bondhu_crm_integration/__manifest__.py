# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

{
    "name": "Zi Bondhu CRM Integration",
    "summary": "Call center CRM integration APIs for helpdesk tickets",
    "version": "18.0.1.37.7",
    "category": "Technical",
    "author": "Binary Quest Limited",
    "website": "https://www.binaryquest.com",
    "license": "LGPL-3",
    "depends": [
        "abm_hrms",
        "zi_bondhu_app",
        "zi_bondhu_service_order",
        "helpdesk_mgmt",
        "queue_job",
    ],
    "data": [
        "security/friend_crm_security.xml",
        "security/ir.model.access.csv",
        "views/helpdesk_ticket_views.xml",
        "views/res_partner_views.xml",
    ],
    "installable": True,
    "application": False,
    "external_dependencies": {"python": ["requests"]},
}
