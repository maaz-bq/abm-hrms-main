# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

{
    "name": "Bquick Helpdesk Extend",
    "summary": "Hardening and extensions for helpdesk tickets",
    "version": "18.0.1.0.0",
    "category": "After-Sales",
    "author": "Binary Quest Limited",
    "website": "https://www.binaryquest.com",
    "license": "LGPL-3",
    "depends": [
        "helpdesk_mgmt",
    ],
    "data": [
        "security/ir.model.access.csv",
        "views/helpdesk_ticket_views.xml",
    ],
    "installable": True,
    "application": False,
}
