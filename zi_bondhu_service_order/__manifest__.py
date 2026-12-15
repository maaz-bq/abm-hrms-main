# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

{
    "name": "ZI Bondhu Service Order",
    "summary": "Service orders for field billing (customer and company payers)",
    "version": "18.0.1.2.1",
    "category": "Services",
    "author": "Binary Quest Limited",
    "website": "https://www.binaryquest.com",
    "license": "LGPL-3",
    "depends": [
        "account",
        "mail",
        "product",
        "web",
        "helpdesk_mgmt",
        "bquick_helpdesk_sms",
        "zi_bondhu_app",
    ],
    "data": [
        "security/service_order_security.xml",
        "security/ir.model.access.csv",
        "data/service_order_sequence.xml",
        "reports/friend_service_order_invoice_report.xml",
        "views/friend_service_order_views.xml",
        "views/helpdesk_ticket_views.xml",
        "views/service_order_menus.xml",
    ],
    "installable": True,
    "application": False,
}
