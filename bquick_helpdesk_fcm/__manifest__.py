# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

{
    "name": "Bquick Helpdesk FCM Push",
    "summary": "Push notifications when helpdesk tickets reach configured stages",
    "version": "18.0.1.2.3",
    "category": "After-Sales",
    "author": "Binary Quest Limited",
    "website": "https://www.binaryquest.com",
    "license": "LGPL-3",
    "depends": [
        "helpdesk_mgmt",
        "bquick_firebase",
        "queue_job",
    ],
    "data": [
        "data/queue_job_channel_data.xml",
        "views/res_config_settings_views.xml",
    ],
    "installable": True,
    "application": False,
}
