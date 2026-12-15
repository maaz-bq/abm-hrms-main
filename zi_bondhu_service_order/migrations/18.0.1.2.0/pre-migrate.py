# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).


def migrate(cr, version):
    """Allow one customer order and one company order on the same ticket."""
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
    cr.execute(
        """
        ALTER TABLE friend_service_order
        DROP CONSTRAINT IF EXISTS friend_service_order_friend_service_order_ticket_unique
        """
    )
