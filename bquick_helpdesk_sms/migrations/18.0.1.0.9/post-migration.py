# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)

_PAYMENT_TEMPLATE_BODY = """Dear Customer,
Your service invoice has been generated successfully by ZI Bondhu.
Ticket No: {{ object.sms_payment_ticket_number }}
Invoice No: {{ object.sms_payment_invoice_number }}
Total Payable Amount: {{ object.sms_payment_sale_total or 0.0 }}
Payment Link: {{ object.sms_payment_link }}

Thank you for choosing ZI Bondhu.
Hotline: 09644800800"""


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    template = env.ref(
        "bquick_helpdesk_sms.sms_template_payment",
        raise_if_not_found=False,
    )
    if not template:
        _logger.warning(
            "bquick_helpdesk_sms migration: Payment SMS template not found"
        )
        return
    template.write({"body": _PAYMENT_TEMPLATE_BODY})
