# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tests import common, tagged

from odoo.addons.zi_bondhu_app.friend_dashboard_api import get_friend_dashboard


@tagged("post_install", "-at_install")
class TestFriendDashboardApi(common.TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if "friend.service.order" not in cls.env:
            # Dashboard income requires zi_bondhu_service_order.
            return
        cls.partner = cls.env["res.partner"].create({"name": "Dashboard Customer"})
        cls.service_product = cls.env.ref(
            "zi_bondhu_app.product_template_technician_service_charge"
        ).product_variant_id
        cls.service_product.write({"list_price": 250.0})
        cls.technician = cls.env["res.users"].create(
            {
                "name": "Dashboard Technician",
                "login": "dashboard.technician@example.com",
                "password": "dashboard-tech-pass",
                "groups_id": [(6, 0, [cls.env.ref("base.group_portal").id])],
                "is_technician": True,
                "is_approved": True,
            }
        )
        cls.stage_assigned = cls.env.ref(
            "zi_bondhu_app.helpdesk_ticket_stage_assigned"
        )
        cls.stage_done = cls.env.ref("helpdesk_mgmt.helpdesk_ticket_stage_done")
        cls.env["helpdesk.ticket.category"].sync_friend_standard_categories()
        cls.service_category = cls.env.ref(
            "zi_bondhu_app.helpdesk_ticket_category_service"
        )

    def _skip_without_scr(self):
        if "friend.service.order" not in self.env:
            self.skipTest("zi_bondhu_service_order is not installed")

    def _create_confirmed_charge(self, price, ticket=None, payer_type="customer"):
        self._skip_without_scr()
        if ticket is None:
            ticket = self._create_ticket("Open for charge")
        Charge = self.env["friend.service.order"].sudo()
        charge = Charge.get_or_create_customer_for_ticket(
            ticket, technician=self.technician
        )
        if charge.payer_type != payer_type:
            charge.write({"payer_type": payer_type})
        service_line = charge.line_ids.filtered("is_service_fee")
        if service_line:
            service_line.write({"price_unit": price})
        else:
            charge.write(
                {
                    "line_ids": [
                        (
                            0,
                            0,
                            {
                                "product_id": self.service_product.id,
                                "quantity": 1.0,
                                "price_unit": price,
                                "line_type": "service_fee",
                                "is_service_fee": True,
                            },
                        )
                    ]
                }
            )
        charge.action_confirm()
        return charge

    def _create_ticket(self, name, close=False, closed_days_ago=0):
        self._skip_without_scr()
        ticket = self.env["helpdesk.ticket"].create(
            {
                "name": name,
                "description": "<p>/</p>",
                "user_id": self.technician.id,
                "stage_id": self.stage_assigned.id,
                "category_id": self.service_category.id,
                "partner_id": self.partner.id,
            }
        )
        if close:
            ticket.write({"stage_id": self.stage_done.id})
            if closed_days_ago:
                ticket.sudo().write(
                    {
                        "closed_date": fields.Datetime.now()
                        - timedelta(days=closed_days_ago)
                    }
                )
        return ticket

    def test_dashboard_returns_service_income_and_today_closings(self):
        self._skip_without_scr()
        ticket_today = self._create_ticket("Closed today", close=True)
        self._create_confirmed_charge(
            250.0, ticket=ticket_today, payer_type="company"
        )
        # Second charge on same ticket not allowed (unique ticket+payer); use new ticket.
        ticket_today_2 = self._create_ticket("Closed today 2", close=True)
        self._create_confirmed_charge(
            150.0, ticket=ticket_today_2, payer_type="company"
        )
        # Draft charge must not count.
        open_ticket = self._create_ticket("Still open")
        self.env["friend.service.order"].sudo().get_or_create_customer_for_ticket(
            open_ticket, technician=self.technician
        )

        self._create_ticket("Closed yesterday", close=True, closed_days_ago=1)

        env = self.env(user=self.technician)
        result = get_friend_dashboard(env)
        self.assertTrue(result["success"])
        self.assertEqual(result["service_income"]["total_service_income"], 400.0)
        self.assertEqual(result["today_service_income"]["total_service_income"], 400.0)
        self.assertEqual(result["today_ticket_closings"]["count"], 2)
        self.assertNotIn("tickets", result["today_ticket_closings"])

    def test_today_service_income_uses_ticket_closed_date(self):
        self._skip_without_scr()
        ticket_today = self._create_ticket("Income today", close=True)
        ticket_yesterday = self._create_ticket(
            "Income yesterday", close=True, closed_days_ago=1
        )
        self._create_confirmed_charge(
            300.0, ticket=ticket_today, payer_type="company"
        )
        self._create_confirmed_charge(200.0, ticket=ticket_yesterday)
        # Confirmed charge with no closed ticket must not count for today.
        self._create_confirmed_charge(100.0)

        env = self.env(user=self.technician)
        result = get_friend_dashboard(env)
        self.assertEqual(result["service_income"]["total_service_income"], 300.0)
        self.assertEqual(result["today_service_income"]["total_service_income"], 300.0)

    def test_service_income_across_company_context(self):
        """Company-paid income counts when ticket/SOR company differs from user company."""
        self._skip_without_scr()
        company_b = self.env["res.company"].create({"name": "Dashboard Other Co"})
        self.technician.write(
            {
                "company_id": self.env.company.id,
                "company_ids": [Command.set([self.env.company.id])],
            }
        )
        ticket = self.env["helpdesk.ticket"].create(
            {
                "name": "Cross-company closed",
                "description": "<p>/</p>",
                "user_id": self.technician.id,
                "stage_id": self.stage_assigned.id,
                "category_id": self.service_category.id,
                "partner_id": self.partner.id,
                "company_id": company_b.id,
            }
        )
        ticket.write({"stage_id": self.stage_done.id})
        self._create_confirmed_charge(475.0, ticket=ticket, payer_type="company")

        env = self.env(user=self.technician)
        result = get_friend_dashboard(env)
        self.assertEqual(result["service_income"]["total_service_income"], 475.0)
        self.assertEqual(result["today_service_income"]["total_service_income"], 475.0)
        self.assertEqual(result["today_ticket_closings"]["count"], 1)

    def test_service_income_excludes_customer_payer(self):
        self._skip_without_scr()
        ticket_today = self._create_ticket("Customer payer today", close=True)
        self._create_confirmed_charge(500.0, ticket=ticket_today, payer_type="customer")

        env = self.env(user=self.technician)
        result = get_friend_dashboard(env)
        self.assertEqual(result["service_income"]["total_service_income"], 0.0)
        self.assertEqual(result["today_service_income"]["total_service_income"], 0.0)

    def test_dashboard_returns_zero_income_when_no_confirmed_charges(self):
        self._skip_without_scr()
        env = self.env(user=self.technician)
        result = get_friend_dashboard(env)
        self.assertEqual(result["service_income"]["total_service_income"], 0.0)
        self.assertEqual(result["today_service_income"]["total_service_income"], 0.0)

    def test_dashboard_rejects_non_friend_user(self):
        internal = self.env.ref("base.user_admin")
        with self.assertRaises(UserError):
            get_friend_dashboard(self.env(user=internal))
