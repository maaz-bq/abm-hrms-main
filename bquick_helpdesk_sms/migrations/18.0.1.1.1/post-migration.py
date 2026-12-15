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


def _normalize_body(raw):
    if isinstance(raw, memoryview):
        raw = raw.tobytes()
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8")
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except json.JSONDecodeError:
            return {"en_US": raw}
    if isinstance(raw, dict):
        return raw
    return {"en_US": PAYMENT_BODY}


def migrate(cr, version):
    """Force payment SMS body onto sms_payment_amount (noupdate template)."""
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
        # Fallback: any template still referencing the retired field.
        cr.execute(
            """
            SELECT id, body
              FROM sms_template
             WHERE body::text LIKE '%%sms_payment_sale_total%%'
            """
        )
        rows = cr.fetchall()
    else:
        rows = [row]

    for template_id, body in rows:
        body = _normalize_body(body)
        updated = {}
        for lang, text in body.items():
            if not isinstance(text, str):
                text = PAYMENT_BODY
            elif "sms_payment_sale_total" in text or "sms_payment_amount" not in text:
                text = PAYMENT_BODY
            updated[lang] = text
        if not updated:
            updated = {"en_US": PAYMENT_BODY}
        cr.execute(
            "UPDATE sms_template SET body = %s::jsonb WHERE id = %s",
            (json.dumps(updated), template_id),
        )
        _logger.info(
            "bquick_helpdesk_sms: payment SMS template %s now uses sms_payment_amount",
            template_id,
        )
