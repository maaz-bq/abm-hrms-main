# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

{
    "name": "Bquick Helpdesk SMS",
    "summary": "Send SMS on helpdesk ticket stage changes using SMS templates",
    "version": "18.0.1.1.6",
    "category": "After-Sales",
    "author": "Binary Quest Limited",
    "website": "https://www.binaryquest.com",
    "license": "LGPL-3",
    "depends": [
        "helpdesk_mgmt",
        "sms",
        "ssl_sms_gateway",
    ],
    "data": [
        "data/sms_template_data.xml",
        "views/helpdesk_ticket_stage_views.xml",
        "views/helpdesk_ticket_views.xml",
    ],
    "installable": True,
    "application": False,
}
