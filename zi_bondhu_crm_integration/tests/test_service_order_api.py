# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from unittest.mock import patch

from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestFriendCrmServiceOrderApi(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.crm_group = cls.env.ref(
            "zi_bondhu_crm_integration.group_friend_crm_integration"
        )
        cls.portal_user = cls.env["res.users"].create(
            {
                "name": "Call Center Portal SOR",
                "login": "callcenter.scr@example.com",
                "groups_id": [(6, 0, [cls.crm_group.id])],
            }
        )
        cls.api = cls.env["friend.crm.integration"].with_user(cls.portal_user)
        cls.partner = cls.env["res.partner"].create(
            {
                "name": "SOR CRM Customer",
                "mobile": "01700000099",
                "customer_rank": 1,
            }
        )
        cls.product = cls.env["product.product"].create(
            {
                "name": "Test Service Product",
                "list_price": 100.0,
                "type": "service",
                "service_ok": True,
            }
        )
        cls.technician = cls.env["res.users"].create(
            {
                "name": "SOR CRM Tech",
                "login": "scr.crm.tech@example.com",
                "groups_id": [(6, 0, [cls.env.ref("base.group_portal").id])],
                "is_technician": True,
                "is_approved": True,
            }
        )
        cls.ticket = cls.env["helpdesk.ticket"].create(
            {
                "name": "SOR linked ticket",
                "description": "<p>SOR linked ticket</p>",
                "partner_id": cls.partner.id,
                "user_id": cls.technician.id,
                "crm_ticket_number": "SR-SOR-TEST-001",
                "crm_ext_id": "99",
                "crm_ticket_created_at": "2024-06-04 10:00:00",
            }
        )
        cls.charge = cls.env["friend.service.order"].create(
            {
                "payer_type": "customer",
                "ticket_id": cls.ticket.id,
                "partner_id": cls.partner.id,
                "technician_id": cls.technician.id,
                "company_id": cls.env.company.id,
                "line_ids": [
                    (
                        0,
                        0,
                        {
                            "product_id": cls.product.id,
                            "quantity": 2.0,
                            "price_unit": 100.0,
                            "line_type": "paid_spare_part",
                        },
                    )
                ],
            }
        )

    def test_get_service_order_by_id(self):
        result = self.api.get_service_order(
            {"service_order_id": self.charge.id}
        )
        self.assertTrue(result["success"])
        self.assertEqual(result["service_order_id"], self.charge.id)
        self.assertEqual(result["service_order_number"], self.charge.name)
        self.assertEqual(result["state"], "draft")
        self.assertEqual(result["mobile_number"], "01700000099")
        self.assertEqual(result["ticket_numbers"], ["SR-SOR-TEST-001"])
        self.assertEqual(len(result["lines"]), 1)
        self.assertEqual(result["lines"][0]["quantity"], 2.0)
        self.assertEqual(result["lines"][0]["price_unit"], 100.0)

    def test_get_service_order_by_number(self):
        result = self.api.get_service_order(
            {"service_order_number": self.charge.name}
        )
        self.assertTrue(result["success"])
        self.assertEqual(result["service_order_id"], self.charge.id)

    def test_list_service_orders_by_ticket(self):
        result = self.api.list_service_orders_by_ticket(
            {"ticket_number": "SR-SOR-TEST-001"}
        )
        self.assertTrue(result["success"])
        self.assertEqual(result["ticket_id"], self.ticket.id)
        self.assertEqual(result["count"], 1)
        self.assertEqual(
            result["service_orders"][0]["service_order_id"], self.charge.id
        )

    def test_list_service_orders_date_range(self):
        result = self.api.list_service_orders(
            {
                "date_from": "2024-01-01",
                "date_to": "2030-12-31",
            }
        )
        self.assertTrue(result["success"])
        order_ids = [
            item["service_order_id"] for item in result["service_orders"]
        ]
        self.assertIn(self.charge.id, order_ids)

    def test_list_service_orders_filter_by_ticket(self):
        result = self.api.list_service_orders(
            {
                "date_from": "2024-01-01",
                "date_to": "2030-12-31",
                "ticket_number": "SR-SOR-TEST-001",
            }
        )
        self.assertTrue(result["success"])
        self.assertEqual(result["count"], 1)
        self.assertEqual(
            result["service_orders"][0]["service_order_id"], self.charge.id
        )

    @patch(
        "odoo.addons.zi_bondhu_crm_integration.models.friend_crm_outbound.requests.post"
    )
    def test_push_invoice_to_external_crm(self, mock_post):
        import json

        mock_post.return_value.ok = True
        mock_post.return_value.status_code = 200
        icp = self.env["ir.config_parameter"].sudo()
        icp.set_param("friend_app.external_crm_outbound_enabled", "True")
        icp.set_param("friend_app.external_crm_base_url", "https://example.com")
        icp.set_param("friend_app.external_crm_authorization", "test-auth")
        icp.set_param("friend_app.external_crm_sync_send", "True")

        result = (
            self.env["friend.crm.integration"]
            .sudo()
            .push_invoice_to_external_crm(self.charge)
        )
        self.assertTrue(result["success"])
        mock_post.assert_called_once()
        body = json.loads(mock_post.call_args.kwargs["data"])
        self.assertEqual(body["ticket_number"], "SR-SOR-TEST-001")
        details = json.loads(body["details"])
        self.assertEqual(details["invoice_number"], self.charge.name)
