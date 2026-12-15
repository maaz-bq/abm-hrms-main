{
    "name": "SSL SMS Gateway",
    "version": "18.0.1.0.6",
    "category": "Tools",
    "summary": "SSL Wireless Push SMS Connectivity API v3 integration for Odoo 18",
    "description": """
        Integrates SSL Wireless Push SMS Gateway (API v3.0.0) with Odoo 18's
        native SMS stack (SmsApiBase / sms.sms queue).

        Programmatic send: env['ssl.sms.config'].send_ssl_sms(mobile, message)
    """,
    "author": "Binary Quest Limited",
    "company": "Binary Quest Limited",
    "maintainer": "Binary Quest Limited",
    "website": "https://binaryquest.com/",
    "depends": ["sms", "phone_validation"],
    "external_dependencies": {
        "python": ["requests"],
    },
    "data": [
        "security/ir.model.access.csv",
        "views/ssl_sms_config_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
    "license": "LGPL-3",
}
