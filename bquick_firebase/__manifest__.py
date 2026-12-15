# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

{
    "name": "Bquick Firebase",
    "summary": "Generic Firebase Cloud Messaging (FCM) for Odoo",
    "version": "18.0.1.7.0",
    "category": "Technical",
    "author": "Binary Quest Limited",
    "website": "https://www.binaryquest.com",
    "license": "LGPL-3",
    "depends": ["base"],
    "external_dependencies": {
        "python": ["google-auth", "requests", "cryptography"],
    },
    "data": [
        "security/bquick_firebase_security.xml",
        "security/ir.model.access.csv",
        "views/res_config_settings_views.xml",
        "views/res_users_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "bquick_firebase/static/src/js/settings_legacy_blocks.js",
        ],
    },
    "installable": True,
    "application": False,
}
