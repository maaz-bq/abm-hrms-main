# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    """Flag the Payment Requested stage and switch payment SMS on for tickets."""
    cr.execute(
        "SELECT 1 FROM helpdesk_ticket_stage "
        "WHERE is_payment_requested_stage AND active LIMIT 1"
    )
    if not cr.fetchone():
        cr.execute(
            """
            UPDATE helpdesk_ticket_stage AS s
               SET is_payment_requested_stage = TRUE
              FROM ir_model_data AS d
             WHERE d.model = 'helpdesk.ticket.stage'
               AND d.module = 'zi_bondhu_app'
               AND d.name = 'helpdesk_ticket_stage_payment_requested'
               AND d.res_id = s.id
            RETURNING s.id
            """
        )
        _logger.info(
            "bquick_helpdesk_sms: is_payment_requested_stage set on stages %s",
            [row[0] for row in cr.fetchall()],
        )

    cr.execute(
        "UPDATE helpdesk_ticket SET send_payment_sms = TRUE "
        "WHERE send_payment_sms IS NULL"
    )
