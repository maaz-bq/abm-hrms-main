# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import json
import logging

_logger = logging.getLogger(__name__)

PAYMENT_BODY = """Dear Customer,
Your service invoice has been generated successfully by ZI Bondhu.
Ticket No: {{ object.sms_payment_ticket_number }}
Invoice No: {{ object.sms_payment_invoice_number }}
Total Payable Amount: {{ object.sms_payment_amount or 0.0 }}
Payment Link: {{ object.sms_payment_link }}

Thank you for choosing ZI Bondhu.
Hotline: 09644800800"""


def migrate(cr, version):
    """Refresh noupdate payment SMS template after field rename."""
    cr.execute(
        """
        SELECT t.id, t.body
          FROM sms_template AS t
          JOIN ir_model_data AS d ON d.res_id = t.id
         WHERE d.module = 'bquick_helpdesk_sms'
           AND d.name = 'sms_template_payment'
         LIMIT 1
        """
    )
    row = cr.fetchone()
    if not row:
        _logger.info("bquick_helpdesk_sms: payment SMS template not found; skip")
        return
    template_id, body = row
    if isinstance(body, str):
        body = json.loads(body)
    if not isinstance(body, dict):
        body = {"en_US": PAYMENT_BODY}
    else:
        # Keep existing language keys, update all values to the new body.
        if body:
            body = {lang: PAYMENT_BODY for lang in body}
        else:
            body = {"en_US": PAYMENT_BODY}
    cr.execute(
        "UPDATE sms_template SET body = %s::jsonb WHERE id = %s",
        (json.dumps(body), template_id),
    )
    _logger.info(
        "bquick_helpdesk_sms: updated payment SMS template for sms_payment_amount"
    )
