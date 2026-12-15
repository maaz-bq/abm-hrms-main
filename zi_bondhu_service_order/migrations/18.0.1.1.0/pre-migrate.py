# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).


def migrate(cr, version):
    """One service order per ticket: drop twin company SORs and old unique index."""
    if not version:
        return
    cr.execute(
        """
        SELECT 1
        FROM information_schema.tables
        WHERE table_name = 'friend_service_order'
        """
    )
    if not cr.fetchone():
        return
    # Prefer keeping customer SOR when both exist for the same ticket.
    cr.execute(
        """
        DELETE FROM friend_service_order AS company
        WHERE company.payer_type = 'company'
          AND EXISTS (
              SELECT 1
              FROM friend_service_order AS customer
              WHERE customer.ticket_id = company.ticket_id
                AND customer.payer_type = 'customer'
                AND customer.id <> company.id
          )
        """
    )
    # Any remaining company-only rows become the single SOR for that ticket.
    cr.execute(
        """
        UPDATE friend_service_order
        SET payer_type = 'customer'
        WHERE payer_type = 'company'
        """
    )
    cr.execute(
        """
        ALTER TABLE friend_service_order
        DROP CONSTRAINT IF EXISTS friend_service_order_friend_service_order_ticket_payer_unique
        """
    )
