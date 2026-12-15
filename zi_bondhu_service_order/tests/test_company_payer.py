# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.zi_bondhu_app.friend_constants import (
    HELPDESK_STAGE_CANCELLED_XMLID,
    HELPDESK_STAGE_DONE_XMLID,
    HELPDESK_STAGE_PAYMENT_REQUESTED_XMLID,
    HELPDESK_STAGE_REVIEW_XMLID,
)
from odoo.addons.zi_bondhu_app.friend_dashboard_api import (
    _friend_service_income_domain,
)
from odoo.addons.zi_bondhu_app.friend_helpdesk_api import (
    _serialize_friend_ticket_list_item,
)
from odoo.addons.zi_bondhu_app.tests.common import friend_env, unique_login, unique_phone

from ..friend_service_order_api import (
    add_friend_service_order_line,
    confirm_friend_ticket_billing,
    download_friend_service_order_invoice_pdf,
    get_friend_company_service_order,
    get_or_create_friend_service_order,
    mark_friend_service_order_paid_to_technician,
    mark_friend_service_order_paid_via_portal,
)


@tagged("post_install", "-at_install", "zi_bondhu_service_order", "zi_bondhu_company_payer")
class TestCompanyPayerServiceOrder(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.partner = cls.env["res.partner"].create({"name": "Company Payer Customer"})
        cls.fee_product = cls.env["product.product"].create(
            {
                "name": "Company Payer Fee",
                "list_price": 300.0,
                "sale_ok": True,
                "type": "service",
            }
        )
        cls.spare = cls.env["product.product"].create(
            {
                "name": "Company Payer Spare",
                "list_price": 100.0,
                "sale_ok": True,
                "service_ok": True,
                "type": "consu",
            }
        )
        cls.customer_category = cls.env["helpdesk.ticket.category"].create(
            {
                "name": "Company Payer Customer Category",
                "service_fee_applicable": True,
                "service_fee_product_id": cls.fee_product.id,
                "service_fee_paid_by_company": False,
            }
        )
        cls.company_category = cls.env["helpdesk.ticket.category"].create(
            {
                "name": "Company Payer Company Category",
                "service_fee_applicable": True,
                "service_fee_product_id": cls.fee_product.id,
                "service_fee_paid_by_company": True,
            }
        )
        login = unique_login("company.payer.friend")
        cls.friend = cls.env["res.users"].with_context(no_reset_password=True).create(
            {
                "name": "Company Payer Friend",
                "login": login,
                "email": login,
                "password": "company-payer-pass",
                "groups_id": [(6, 0, [cls.env.ref("base.group_portal").id])],
                "share": True,
                "is_technician": True,
                "is_approved": True,
                "phone": unique_phone(),
            }
        )
        cls.done = cls.env.ref(HELPDESK_STAGE_DONE_XMLID)
        cls.cancelled = cls.env.ref(HELPDESK_STAGE_CANCELLED_XMLID)

    def _ticket(self, category, name="Company payer ticket"):
        return self.env["helpdesk.ticket"].create(
            {
                "name": name,
                "description": "<p>%s</p>" % name,
                "partner_id": self.partner.id,
                "category_id": category.id,
                "user_id": self.friend.id,
                "company_id": self.company.id,
            }
        )

    def _customer_order(self, ticket):
        return self.env["friend.service.order"].search(
            [("ticket_id", "=", ticket.id), ("payer_type", "=", "customer")],
            limit=1,
        )

    def _company_order(self, ticket):
        return self.env["friend.service.order"].search(
            [("ticket_id", "=", ticket.id), ("payer_type", "=", "company")],
            limit=1,
        )

    def test_customer_category_puts_fee_on_customer_bill(self):
        ticket = self._ticket(self.customer_category)
        env = friend_env(self.env, user=self.friend)
        result = get_or_create_friend_service_order(env, ticket.id)
        self.assertTrue(any(line["is_service_fee"] for line in result["service_order"]["lines"]))
        ticket.write({"stage_id": self.done.id})
        self.assertFalse(self._company_order(ticket))

    def test_company_category_fee_is_created_confirmed_at_done(self):
        ticket = self._ticket(self.company_category)
        env = friend_env(self.env, user=self.friend)
        result = get_or_create_friend_service_order(env, ticket.id)
        self.assertFalse(any(line["is_service_fee"] for line in result["service_order"]["lines"]))
        add_friend_service_order_line(env, result["service_order"]["id"], self.spare.id)
        with self.assertRaises(UserError):
            add_friend_service_order_line(
                env, result["service_order"]["id"], self.fee_product.id
            )
        before = get_friend_company_service_order(env, [ticket.id])
        self.assertEqual(before["service_orders"], [])
        ticket.write({"stage_id": self.done.id})
        company = self._company_order(ticket)
        self.assertTrue(company)
        self.assertEqual(company.state, "confirmed")
        self.assertEqual(company.technician_id, self.friend)
        self.assertEqual(len(company.line_ids), 1)
        self.assertTrue(company.line_ids.is_service_fee)
        self.assertEqual(company.line_ids.price_unit, 300.0)
        customer = self._customer_order(ticket)
        self.assertEqual(customer.line_ids.filtered(
            lambda line: line.product_id == self.spare
        ).price_unit, 100.0)
        self.assertEqual(ticket.sms_payment_amount, customer.amount_total)
        self.assertEqual(ticket.service_order_customer_total, customer.amount_total)
        self.assertIn("|", ticket.service_order_amount_label)
        action = ticket.action_view_service_orders()
        self.assertEqual(action["view_mode"], "list,form")
        self.assertEqual(action["domain"], [("ticket_id", "=", ticket.id)])
        self.assertNotIn("res_id", action)
        self.assertGreater(company.amount_total, customer.amount_total)
        after = get_friend_company_service_order(env, ticket.id)
        self.assertEqual(len(after["service_orders"]), 1)
        self.assertEqual(after["service_orders"][0]["id"], company.id)
        payload = _serialize_friend_ticket_list_item(ticket)
        self.assertTrue(payload["service_fee_paid_by_company"])
        payers = {row["id"]: row["payer_type"] for row in payload["service_orders"]}
        self.assertEqual(payers[company.id], "company")
        self.assertEqual(payers[customer.id], "customer")

    def test_confirm_after_done_does_not_reopen_ticket(self):
        ticket = self._ticket(self.company_category)
        env = friend_env(self.env, user=self.friend)
        created = get_or_create_friend_service_order(env, ticket.id)
        add_friend_service_order_line(env, created["service_order"]["id"], self.spare.id)
        confirm_friend_ticket_billing(env, ticket.id)
        ticket.write({"stage_id": self.done.id})
        self.assertEqual(ticket.stage_id, self.done)
        confirmed = confirm_friend_ticket_billing(env, ticket.id)
        self.assertEqual(confirmed["service_order"]["payer_type"], "customer")
        self.assertEqual(ticket.stage_id, self.done)
        self.assertEqual(self._company_order(ticket).state, "confirmed")

    def test_cancelled_does_not_create_company_order(self):
        ticket = self._ticket(self.company_category)
        ticket.write({"stage_id": self.cancelled.id})
        self.assertFalse(self._company_order(ticket))

    def test_close_without_confirm_still_posts_company_fee(self):
        ticket = self._ticket(self.company_category)
        ticket.write({"stage_id": self.done.id})
        company = self._company_order(ticket)
        self.assertTrue(company)
        self.assertEqual(company.state, "confirmed")
        self.assertFalse(self._customer_order(ticket))

    def test_existing_customer_fee_blocks_second_company_fee(self):
        ticket = self._ticket(self.customer_category)
        env = friend_env(self.env, user=self.friend)
        get_or_create_friend_service_order(env, ticket.id)
        self.assertTrue(self._customer_order(ticket).line_ids.filtered("is_service_fee"))
        ticket.category_id = self.company_category
        ticket.write({"stage_id": self.done.id})
        self.assertFalse(self._company_order(ticket))

    def test_second_customer_order_rejected_company_order_allowed(self):
        ticket = self._ticket(self.customer_category)
        env = friend_env(self.env, user=self.friend)
        get_or_create_friend_service_order(env, ticket.id)
        with self.assertRaises(ValidationError):
            self.env["friend.service.order"].create(
                {
                    "payer_type": "customer",
                    "ticket_id": ticket.id,
                    "partner_id": self.partner.id,
                    "technician_id": self.friend.id,
                    "company_id": self.company.id,
                }
            )
        company = self.env["friend.service.order"].create(
            {
                "payer_type": "company",
                "ticket_id": ticket.id,
                "partner_id": self.partner.id,
                "technician_id": self.friend.id,
                "company_id": self.company.id,
            }
        )
        with self.assertRaises(UserError):
            company.write(
                {
                    "line_ids": [
                        (
                            0,
                            0,
                            {
                                "product_id": self.spare.id,
                                "quantity": 1.0,
                                "line_type": "paid_spare_part",
                            },
                        )
                    ]
                }
            )

    def test_empty_customer_bill_confirms_when_company_pays_fee(self):
        ticket = self._ticket(self.company_category)
        env = friend_env(self.env, user=self.friend)
        get_or_create_friend_service_order(env, ticket.id)
        result = confirm_friend_ticket_billing(env, ticket.id)
        self.assertEqual(result["service_order"]["state"], "confirmed")
        self.assertEqual(result["service_order"]["amount_total"], 0.0)
        payment = self.env.ref(HELPDESK_STAGE_PAYMENT_REQUESTED_XMLID)
        self.assertEqual(ticket.stage_id, payment)

    def test_friend_cannot_mutate_company_order(self):
        ticket = self._ticket(self.company_category)
        env = friend_env(self.env, user=self.friend)
        ticket.write({"stage_id": self.done.id})
        company = self._company_order(ticket)
        with self.assertRaises(UserError):
            mark_friend_service_order_paid_via_portal(env, company.id, "COMP-REF")
        with self.assertRaises(UserError):
            mark_friend_service_order_paid_to_technician(env, company.id)
        with self.assertRaises(UserError):
            add_friend_service_order_line(env, company.id, self.spare.id)
        pdf = download_friend_service_order_invoice_pdf(env, company.id)
        self.assertTrue(pdf["success"])
        self.assertEqual(pdf["mimetype"], "application/pdf")
        self.assertTrue(pdf["pdf_url"])

    def test_zero_customer_payable_still_sends_payment_sms(self):
        stage = self.env.ref(HELPDESK_STAGE_PAYMENT_REQUESTED_XMLID)
        template = self.env.ref("bquick_helpdesk_sms.sms_template_payment")
        stage.write({"send_sms": True, "sms_template_id": template.id})
        ticket = self._ticket(self.company_category)
        env = friend_env(self.env, user=self.friend)
        get_or_create_friend_service_order(env, ticket.id)
        confirm_friend_ticket_billing(env, ticket.id)
        self.assertEqual(ticket.sms_payment_amount, 0.0)
        self.assertTrue(
            ticket._helpdesk_sms_should_send(
                self.env["helpdesk.ticket.stage"],
                self.env["res.users"],
                {"stage_id": stage.id},
            )
        )

    def test_cancelled_or_review_reverses_company_fee(self):
        review = self.env.ref(HELPDESK_STAGE_REVIEW_XMLID)
        ticket = self._ticket(self.company_category)
        ticket.write({"stage_id": self.done.id})
        company = self._company_order(ticket)
        self.assertEqual(company.state, "confirmed")
        ticket.write({"stage_id": self.cancelled.id})
        self.assertEqual(company.state, "cancelled")
        income = self.env["friend.service.order.line"].sudo().search(
            _friend_service_income_domain(self.friend)
            + [("order_id", "=", company.id)]
        )
        self.assertFalse(income)
        ticket.write({"stage_id": self.done.id})
        self.assertEqual(company.state, "confirmed")
        ticket.write({"stage_id": review.id})
        self.assertEqual(company.state, "cancelled")
        env = friend_env(self.env, user=self.friend)
        listed = get_friend_company_service_order(env, ticket.id)
        self.assertEqual(listed["service_orders"], [])

    def test_create_already_done_posts_company_fee_when_assigned(self):
        ticket = self.env["helpdesk.ticket"].create(
            {
                "name": "Created already done",
                "description": "<p>Created already done</p>",
                "partner_id": self.partner.id,
                "category_id": self.company_category.id,
                "user_id": self.friend.id,
                "company_id": self.company.id,
                "stage_id": self.done.id,
            }
        )
        company = self._company_order(ticket)
        self.assertTrue(company)
        self.assertEqual(company.state, "confirmed")

    def test_done_without_technician_raises(self):
        ticket = self._ticket(self.company_category)
        ticket.user_id = False
        with self.assertRaises(UserError):
            ticket.write({"stage_id": self.done.id})

    def test_invoice_details_include_payer_type(self):
        if "friend.crm.integration" not in self.env:
            self.skipTest("CRM integration is not installed")
        ticket = self._ticket(self.company_category)
        ticket.write({"stage_id": self.done.id})
        company = self._company_order(ticket)
        details = self.env["friend.crm.integration"]._serialize_external_crm_invoice_details(
            company
        )
        import json

        payload = json.loads(details)
        self.assertEqual(payload["payer_type"], "company")
        self.assertEqual(payload["invoice_number"], company.name)
