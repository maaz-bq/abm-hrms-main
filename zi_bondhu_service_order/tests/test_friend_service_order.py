# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.zi_bondhu_app.tests.common import friend_env, unique_login, unique_phone

from ..friend_service_order_api import (
    add_friend_service_order_line,
    confirm_friend_ticket_billing,
    download_friend_service_order_invoice_pdf,
    get_or_create_friend_service_order,
    mark_friend_service_order_paid_to_technician,
    mark_friend_service_order_paid_via_portal,
    remove_friend_service_order_line,
)


@tagged("post_install", "-at_install", "zi_bondhu_service_order")
class TestFriendServiceOrder(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.partner = cls.env["res.partner"].create({"name": "SOR Customer"})
        cls.category = cls.env["helpdesk.ticket.category"].search(
            [("service_fee_applicable", "=", True)], limit=1
        )
        if not cls.category:
            product = cls.env["product.product"].create(
                {
                    "name": "SOR Service Order",
                    "list_price": 300.0,
                    "sale_ok": True,
                    "type": "service",
                }
            )
            cls.category = cls.env["helpdesk.ticket.category"].create(
                {
                    "name": "SOR Service",
                    "service_fee_applicable": True,
                    "service_fee_product_id": product.id,
                }
            )
        cls.spare = cls.env["product.product"].create(
            {
                "name": "SOR Spare Part",
                "list_price": 100.0,
                "sale_ok": True,
                "service_ok": True,
                "type": "consu",
            }
        )
        login = unique_login("scr.friend")
        cls.friend = cls.env["res.users"].with_context(no_reset_password=True).create(
            {
                "name": "SOR Friend",
                "login": login,
                "email": login,
                "password": "scr-friend-pass",
                "groups_id": [(6, 0, [cls.env.ref("base.group_portal").id])],
                "share": True,
                "is_technician": True,
                "is_approved": True,
                "phone": unique_phone(),
            }
        )
        cls.ticket = cls.env["helpdesk.ticket"].create(
            {
                "name": "SOR Ticket",
                "description": "<p>SOR Ticket</p>",
                "partner_id": cls.partner.id,
                "category_id": cls.category.id,
                "user_id": cls.friend.id,
                "company_id": cls.company.id,
            }
        )

    def test_get_or_create_customer_auto_service_fee(self):
        env = friend_env(self.env, user=self.friend)
        result = get_or_create_friend_service_order(env, self.ticket.id)
        self.assertTrue(result["success"])
        order = result["service_order"]
        self.assertEqual(order["payer_type"], "customer")
        self.assertEqual(order["state"], "draft")
        self.assertTrue(
            any(line["is_service_fee"] for line in order["lines"])
            or not self.category.service_fee_applicable
        )
        again = get_or_create_friend_service_order(env, self.ticket.id)
        self.assertEqual(again["service_order"]["id"], order["id"])
        self.assertEqual(
            self.env["friend.service.order"].search_count(
                [("ticket_id", "=", self.ticket.id)]
            ),
            1,
        )

    def test_get_or_create_uses_ticket_company_not_friend_company(self):
        """Friend default company may differ from the ticket company."""
        other = self.env["res.company"].create({"name": "SOR Other Co"})
        self.friend.write(
            {
                "company_ids": [(4, other.id), (4, self.company.id)],
                "company_id": other.id,
            }
        )
        env = friend_env(self.env, user=self.friend)
        result = get_or_create_friend_service_order(env, self.ticket.id)
        self.assertTrue(result["success"])
        charge = self.env["friend.service.order"].browse(result["service_order"]["id"])
        self.assertEqual(charge.company_id, self.ticket.company_id)
        self.assertNotEqual(charge.company_id, other)

    def test_one_service_order_per_ticket(self):
        env = friend_env(self.env, user=self.friend)
        get_or_create_friend_service_order(env, self.ticket.id)
        with self.assertRaises(ValidationError):
            self.env["friend.service.order"].create(
                {
                    "payer_type": "customer",
                    "ticket_id": self.ticket.id,
                    "partner_id": self.partner.id,
                    "technician_id": self.friend.id,
                    "company_id": self.company.id,
                }
            )

    def test_confirm_and_portal_flow(self):
        env = friend_env(self.env, user=self.friend)
        get_or_create_friend_service_order(env, self.ticket.id)
        charge = self.env["friend.service.order"].search(
            [("ticket_id", "=", self.ticket.id)],
            limit=1,
        )
        add_friend_service_order_line(env, charge.id, self.spare.id, quantity=2)
        confirmed = confirm_friend_ticket_billing(env, self.ticket.id)
        self.assertEqual(confirmed["service_order"]["state"], "confirmed")
        charge.invalidate_recordset()
        self.assertEqual(charge.state, "confirmed")

        mark_friend_service_order_paid_via_portal(
            env, charge.id, "SSL-REF-UNIQUE-001", payment_date=fields.Date.today()
        )
        charge.invalidate_recordset()
        self.assertEqual(charge.state, "pending_verification")
        self.assertEqual(charge.portal_payment_reference, "SSL-REF-UNIQUE-001")

        charge.action_verify_portal_payment()
        self.assertEqual(charge.state, "paid_to_portal")

        mark_friend_service_order_paid_to_technician(env, charge.id)
        charge.invalidate_recordset()
        self.assertEqual(charge.state, "paid_to_technician")

    def test_portal_reference_unique(self):
        env = friend_env(self.env, user=self.friend)
        get_or_create_friend_service_order(env, self.ticket.id)
        charge = self.env["friend.service.order"].search(
            [("ticket_id", "=", self.ticket.id)], limit=1
        )
        confirm_friend_ticket_billing(env, self.ticket.id)
        mark_friend_service_order_paid_via_portal(env, charge.id, "DUP-REF")

        ticket2 = self.env["helpdesk.ticket"].create(
            {
                "name": "SOR Ticket 2",
                "description": "<p>SOR Ticket 2</p>",
                "partner_id": self.partner.id,
                "category_id": self.category.id,
                "user_id": self.friend.id,
                "company_id": self.company.id,
            }
        )
        get_or_create_friend_service_order(env, ticket2.id)
        charge2 = self.env["friend.service.order"].search(
            [("ticket_id", "=", ticket2.id)], limit=1
        )
        confirm_friend_ticket_billing(env, ticket2.id)
        with self.assertRaises(ValidationError):
            mark_friend_service_order_paid_via_portal(env, charge2.id, "DUP-REF")

    def test_cannot_remove_service_fee_line(self):
        env = friend_env(self.env, user=self.friend)
        get_or_create_friend_service_order(env, self.ticket.id)
        charge = self.env["friend.service.order"].search(
            [("ticket_id", "=", self.ticket.id)], limit=1
        )
        service_line = charge.line_ids.filtered("is_service_fee")[:1]
        if not service_line:
            self.skipTest("No auto service order line for category")
        with self.assertRaises(UserError):
            remove_friend_service_order_line(env, charge.id, service_line.id)

    def test_download_invoice_pdf_action(self):
        env = friend_env(self.env, user=self.friend)
        get_or_create_friend_service_order(env, self.ticket.id)
        charge = self.env["friend.service.order"].search(
            [("ticket_id", "=", self.ticket.id)], limit=1
        )
        action = charge.action_download_invoice_pdf()
        self.assertEqual(action.get("type"), "ir.actions.report")
        report = self.env.ref(
            "zi_bondhu_service_order.action_report_friend_service_order_invoice"
        )
        # Under --test-enable Odoo falls back to HTML unless force_report_rendering;
        # forcing PDF embeds a large font and can hang wkhtmltopdf. Assert QWeb renders.
        content, report_type = report._render_qweb_pdf(
            report.report_name, res_ids=charge.ids
        )
        self.assertIn(report_type, ("pdf", "html"))
        self.assertTrue(content)
        assets = self.env["friend.service.order"].friend_service_order_invoice_assets()
        self.assertTrue(assets.get("logo"))
        self.assertTrue(assets.get("helpline"))

    def test_download_friend_service_order_invoice_pdf_url(self):
        env = friend_env(self.env, user=self.friend)
        get_or_create_friend_service_order(env, self.ticket.id)
        charge = self.env["friend.service.order"].search(
            [("ticket_id", "=", self.ticket.id)], limit=1
        )
        result = download_friend_service_order_invoice_pdf(env, charge.id)
        self.assertTrue(result["success"])
        self.assertEqual(result["service_order_id"], charge.id)
        self.assertEqual(result["mimetype"], "application/pdf")
        self.assertTrue(result["filename"].endswith(".pdf"))
        self.assertIn("/friend/media/service-order/", result["pdf_url"])
        self.assertIn("token=", result["pdf_url"])
        self.assertEqual(
            result["refresh"], "download_friend_service_order_invoice_pdf"
        )
