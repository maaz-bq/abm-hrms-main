# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)

_TEMPLATE_BODY = """Ticket: {{ object.number }}
Assigned Technician: {{ object.user_id.name or 'N/A' }}
Assigned Technician Contact: {{ object.user_id.partner_id.mobile or object.user_id.partner_id.phone or 'N/A' }}"""


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    template = env.ref(
        "bquick_helpdesk_sms.sms_template_assigned_technician",
        raise_if_not_found=False,
    )
    if not template:
        _logger.warning(
            "bquick_helpdesk_sms migration: Assigned Technician template not found"
        )
        return
    template.write({"body": _TEMPLATE_BODY})
