# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from unittest.mock import patch

from odoo.tests import tagged
from odoo.tests.common import HttpCase

from odoo.addons.zi_bondhu_app.tests.common import friend_env, unique_login, unique_phone

from ..friend_service_order_api import (
    download_friend_service_order_invoice_pdf,
    get_or_create_friend_service_order,
)

FAKE_PDF = b"%PDF-1.4\n%fake service order invoice\n"


@tagged("post_install", "-at_install", "zi_bondhu_service_order")
class TestFriendServiceOrderInvoicePdfHttp(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({"name": "SOR PDF Customer"})
        cls.category = cls.env["helpdesk.ticket.category"].search(
            [("service_fee_applicable", "=", True)], limit=1
        )
        if not cls.category:
            product = cls.env["product.product"].create(
                {
                    "name": "SOR PDF Service Order",
                    "list_price": 300.0,
                    "sale_ok": True,
                    "type": "service",
                }
            )
            cls.category = cls.env["helpdesk.ticket.category"].create(
                {
                    "name": "SOR PDF Service",
                    "service_fee_applicable": True,
                    "service_fee_product_id": product.id,
                }
            )
        login = unique_login("sor.pdf.friend")
        cls.friend = cls.env["res.users"].with_context(no_reset_password=True).create(
            {
                "name": "SOR PDF Friend",
                "login": login,
                "email": login,
                "password": "sor-pdf-friend-pass",
                "groups_id": [(6, 0, [cls.env.ref("base.group_portal").id])],
                "share": True,
                "is_technician": True,
                "is_approved": True,
                "phone": unique_phone(),
            }
        )
        cls.ticket = cls.env["helpdesk.ticket"].create(
            {
                "name": "SOR PDF Ticket",
                "description": "<p>SOR PDF Ticket</p>",
                "partner_id": cls.partner.id,
                "category_id": cls.category.id,
                "user_id": cls.friend.id,
                "company_id": cls.env.company.id,
            }
        )

    def test_invoice_pdf_media_url_returns_pdf(self):
        env = friend_env(self.env, user=self.friend)
        get_or_create_friend_service_order(env, self.ticket.id)
        order = self.env["friend.service.order"].search(
            [("ticket_id", "=", self.ticket.id)], limit=1
        )
        result = download_friend_service_order_invoice_pdf(env, order.id)
        # Avoid real wkhtmltopdf under --test-enable (embedded font can hang).
        with patch(
            "odoo.addons.zi_bondhu_app.models.ir_actions_report.IrActionsReport._render_qweb_pdf",
            return_value=(FAKE_PDF, "pdf"),
        ):
            response = self.url_open(result["pdf_url"])
        self.assertEqual(response.status_code, 200, response.text[:200])
        self.assertEqual(response.headers.get("Content-Type"), "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))
