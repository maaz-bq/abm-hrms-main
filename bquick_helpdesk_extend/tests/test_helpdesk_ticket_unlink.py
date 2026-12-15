# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo.exceptions import UserError
from odoo.tests import common, tagged


@tagged("post_install", "-at_install")
class TestHelpdeskTicketUnlink(common.TransactionCase):
    def test_unlink_raises_for_admin(self):
        ticket = self.env["helpdesk.ticket"].create(
            {"name": "Protected ticket", "description": "Cannot delete"}
        )
        with self.assertRaises(UserError):
            ticket.unlink()
        self.assertTrue(ticket.exists())

    def test_unlink_raises_for_sudo(self):
        ticket = self.env["helpdesk.ticket"].create(
            {"name": "Protected sudo ticket", "description": "Cannot delete"}
        )
        with self.assertRaises(UserError):
            ticket.sudo().unlink()
        self.assertTrue(ticket.exists())
