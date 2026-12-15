# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestHelpdeskTicketCategoryDelete(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.stage = cls.env["helpdesk.ticket.stage"].search([], limit=1)
        cls.category = cls.env["helpdesk.ticket.category"].create(
            {"name": "Protected Category"}
        )
        cls.unused_category = cls.env["helpdesk.ticket.category"].create(
            {"name": "Unused Category"}
        )

    def test_category_cannot_be_deleted_when_used_on_ticket(self):
        self.env["helpdesk.ticket"].create(
            {
                "name": "Category delete test",
                "description": "<p>/</p>",
                "stage_id": self.stage.id,
                "category_id": self.category.id,
            }
        )
        with self.assertRaises(UserError):
            self.category.unlink()

    def test_unused_category_can_be_deleted(self):
        self.unused_category.unlink()
        self.assertFalse(self.unused_category.exists())


@tagged("post_install", "-at_install")
class TestHelpdeskTicketCategoryServiceOrder(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["helpdesk.ticket.category"].sync_friend_standard_categories()
        cls.service_product = cls.env.ref(
            "zi_bondhu_app.product_template_technician_service_charge"
        ).product_variant_id

    def test_sync_creates_standard_categories(self):
        service = self.env.ref("zi_bondhu_app.helpdesk_ticket_category_service")
        reinstall = self.env.ref(
            "zi_bondhu_app.helpdesk_ticket_category_reinstallation"
        )
        maintenance = self.env.ref(
            "zi_bondhu_app.helpdesk_ticket_category_maintenance"
        )
        self.assertTrue(service.service_fee_applicable)
        self.assertFalse(reinstall.service_fee_applicable)
        self.assertTrue(maintenance.service_fee_applicable)
        self.assertEqual(service.sequence, 10)
        self.assertEqual(reinstall.sequence, 15)
        self.assertEqual(maintenance.sequence, 20)
        self.assertEqual(service.service_fee_product_id, self.service_product)
        self.assertFalse(reinstall.service_fee_product_id)

    def test_service_charge_product_required_when_applicable(self):
        with self.assertRaises(ValidationError):
            self.env["helpdesk.ticket.category"].create(
                {
                    "name": "Charge Without Product",
                    "service_fee_applicable": True,
                }
            )

    def test_service_charge_product_does_not_require_service_ok(self):
        charge_product = self.env["product.product"].create(
            {
                "name": "System Only Service Order",
                "type": "service",
                "service_ok": False,
                "sale_ok": True,
                "list_price": 50.0,
            }
        )
        category = self.env["helpdesk.ticket.category"].create(
            {
                "name": "System Charge Category",
                "service_fee_applicable": True,
                "service_fee_product_id": charge_product.id,
            }
        )
        self.assertEqual(category.service_fee_product_id, charge_product)
        self.assertFalse(charge_product.service_ok)

    def test_category_has_chatter_and_tracking(self):
        category_model = self.env["helpdesk.ticket.category"]
        self.assertIn("mail.thread", category_model._inherit)
        for fname in (
            "name",
            "sequence",
            "active",
            "parent_id",
            "company_id",
            "show_in_portal",
            "service_fee_applicable",
            "service_fee_product_id",
        ):
            self.assertTrue(
                category_model._fields[fname].tracking,
                f"{fname} should be tracked",
            )
        category = self.env["helpdesk.ticket.category"].create(
            {"name": "Tracking Category"}
        )
        message_count = len(category.message_ids)
        category.write({"sequence": category.sequence + 1})
        self.assertGreater(len(category.message_ids), message_count)

    def test_action_view_tickets(self):
        stage = self.env["helpdesk.ticket.stage"].search([], limit=1)
        category = self.env["helpdesk.ticket.category"].create(
            {"name": "Ticket Count Category"}
        )
        self.env["helpdesk.ticket"].create(
            {
                "name": "Category ticket",
                "description": "<p>/</p>",
                "stage_id": stage.id,
                "category_id": category.id,
            }
        )
        category.invalidate_recordset(["ticket_count"])
        self.assertEqual(category.ticket_count, 1)
        action = category.action_view_tickets()
        self.assertEqual(action["domain"], [("category_id", "=", category.id)])

    def test_sync_does_not_overwrite_existing_category(self):
        service = self.env.ref("zi_bondhu_app.helpdesk_ticket_category_service")
        service.write(
            {
                "name": "Custom Service Name",
                "sequence": 99,
                "service_fee_applicable": False,
            }
        )
        self.env["helpdesk.ticket.category"].sync_friend_standard_categories()
        service.invalidate_recordset()
        self.assertEqual(service.name, "Custom Service Name")
        self.assertEqual(service.sequence, 99)
        self.assertFalse(service.service_fee_applicable)
