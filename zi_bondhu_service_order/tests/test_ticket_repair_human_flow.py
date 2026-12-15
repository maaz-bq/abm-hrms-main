# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

"""Human-scenario tests for the repair / bill / close branches.

Covers TICKET_NOTIFICATION_FLOW.md steps 6–9 on the Friend service-order APIs:
add parts, refuse empty submit, confirm bill, payment link, close, invoice.
"""

from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.zi_bondhu_app.friend_helpdesk_api import (
    assign_friend_ticket_to_me,
    close_friend_ticket,
    list_friend_helpdesk_tickets_done,
    set_friend_ticket_payment_requested,
    update_friend_ticket_is_product_broken,
    update_friend_ticket_is_without_barcode,
    update_friend_ticket_product_serial_number,
)
from odoo.addons.zi_bondhu_app.tests.common import friend_env, unique_login

from ..friend_service_order_api import (
    add_friend_service_order_line,
    confirm_friend_ticket_billing,
    download_friend_service_order_invoice_pdf,
    get_or_create_friend_service_order,
    remove_friend_service_order_line,
)


@tagged(
    "post_install",
    "-at_install",
    "zi_bondhu_service_order",
    "ticket_notification_flow",
)
class TestTicketRepairHumanFlow(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        ticket_model = type(cls.env["helpdesk.ticket"])
        cls._side_effect_patches = [
            patch.object(ticket_model, "_schedule_fcm_stage_push", lambda self: None),
            patch.object(ticket_model, "_send_helpdesk_stage_sms", lambda self: None),
        ]
        for sms_patch in cls._side_effect_patches:
            sms_patch.start()
            cls.addClassCleanup(sms_patch.stop)

        country = cls.env.ref("base.bd") or cls.env.company.country_id
        cls.division = cls.env["division"].create(
            {"name": "Repair Flow Division", "country_id": country.id}
        )
        cls.district = cls.env["district"].create(
            {
                "name": "Repair Flow District",
                "division_id": cls.division.id,
                "country_id": country.id,
            }
        )
        cls.upazila = cls.env["district.thana"].create(
            {
                "name": "Repair Flow Upazila",
                "district_id": cls.district.id,
                "division_id": cls.division.id,
                "country_id": country.id,
            }
        )
        cls.stage_awaiting = cls.env.ref(
            "helpdesk_mgmt.helpdesk_ticket_stage_awaiting"
        )
        cls.stage_assigned = cls.env.ref(
            "zi_bondhu_app.helpdesk_ticket_stage_assigned"
        )
        cls.stage_payment = cls.env.ref(
            "zi_bondhu_app.helpdesk_ticket_stage_payment_requested"
        )
        cls.stage_done = cls.env.ref("helpdesk_mgmt.helpdesk_ticket_stage_done")
        cls.env["helpdesk.ticket.category"].sync_friend_standard_categories()
        cls.service_category = cls.env.ref(
            "zi_bondhu_app.helpdesk_ticket_category_service"
        )
        cls.no_fee_category = cls.env.ref(
            "zi_bondhu_app.helpdesk_ticket_category_reinstallation"
        )
        cls.partner = cls.env["res.partner"].create(
            {
                "name": "Repair Customer",
                "street": "House-9, Road-4, Dhanmondi, Dhaka.",
                "mobile": "01811113333",
            }
        )
        portal = cls.env.ref("base.group_portal")
        helpdesk = cls.env.ref("zi_bondhu_app.group_friend_helpdesk_technician")
        login = unique_login("repair.human")
        cls.technician = (
            cls.env["res.users"]
            .with_context(no_reset_password=True)
            .create(
                {
                    "name": "Repair Technician",
                    "login": login,
                    "email": login,
                    "password": "repair-human-pass",
                    "groups_id": [(6, 0, [portal.id, helpdesk.id])],
                    "share": True,
                    "lang": "en_US",
                    "is_technician": True,
                    "is_approved": True,
                    "division_id": cls.division.id,
                    "district_id": cls.district.id,
                    "upazila_id": cls.upazila.id,
                    "firebase_device_token": "repair-human-fcm",
                }
            )
        )
        cls.spare = cls.env["product.product"].create(
            {
                "name": "RO Membrane",
                "list_price": 800.0,
                "sale_ok": True,
                "service_ok": True,
                "type": "consu",
            }
        )
        cls.spare_two = cls.env["product.product"].create(
            {
                "name": "Sediment Filter",
                "list_price": 200.0,
                "sale_ok": True,
                "service_ok": True,
                "type": "consu",
            }
        )
        service_product = cls.service_category.service_fee_product_id
        if service_product:
            service_product.sudo().write({"list_price": 500.0})

    def _env(self):
        return friend_env(self.env, user=self.technician)

    def _create_ticket(self, name, category):
        return self.env["helpdesk.ticket"].with_context(
            skip_friend_crm_outbound=True
        ).create(
            {
                "name": name,
                "description": "<p>Repair visit</p>",
                "stage_id": self.stage_awaiting.id,
                "partner_id": self.partner.id,
                "category_id": category.id,
                "division_id": self.division.id,
                "district_id": self.district.id,
                "upazila_id": self.upazila.id,
                "contact_person_number": "01811113333",
                "user_id": False,
            }
        )

    def _accept_and_warranty(self, ticket, serial=None, without_barcode=False):
        env = self._env()
        assign_friend_ticket_to_me(env, ticket.id)
        if serial:
            update_friend_ticket_product_serial_number(env, ticket.id, serial)
        if without_barcode:
            update_friend_ticket_is_without_barcode(env, ticket.id, True)
        return env

    def test_submit_bill_blocked_when_line_list_is_empty(self):
        """Repair path: Submit for verification is blocked with no products."""
        ticket = self._create_ticket("Empty bill ticket", self.no_fee_category)
        env = self._accept_and_warranty(ticket, serial="SN-EMPTY-1")
        update_friend_ticket_is_product_broken(env, ticket.id, True)
        created = get_or_create_friend_service_order(env, ticket.id)
        charge = self.env["friend.service.order"].browse(
            created["service_order"]["id"]
        )
        charge.line_ids.unlink()
        charge.invalidate_recordset()
        self.assertFalse(charge.line_ids)
        with self.assertRaises(UserError):
            confirm_friend_ticket_billing(env, ticket.id)

    def test_repair_add_parts_submit_bill_payment_and_close(self):
        """Repair/Parts → add products → submit bill → payment link → close."""
        ticket = self._create_ticket("Repair parts ticket", self.no_fee_category)
        env = self._accept_and_warranty(ticket, serial="SN-PARTS-1")
        update_friend_ticket_is_product_broken(env, ticket.id, True)

        created = get_or_create_friend_service_order(env, ticket.id)
        order_id = created["service_order"]["id"]
        self.assertEqual(created["service_order"]["state"], "draft")

        added = add_friend_service_order_line(
            env, order_id, self.spare.id, quantity=2
        )
        self.assertTrue(added["success"])
        self.assertEqual(added["line"]["quantity"], 2.0)
        add_friend_service_order_line(env, order_id, self.spare_two.id, quantity=1)
        charge = self.env["friend.service.order"].browse(order_id)
        self.assertGreater(charge.amount_total, 0)

        confirmed = confirm_friend_ticket_billing(env, ticket.id)
        self.assertEqual(confirmed["service_order"]["state"], "confirmed")
        ticket.invalidate_recordset()
        self.assertEqual(ticket.stage_id, self.stage_payment)

        payment = set_friend_ticket_payment_requested(env, ticket.id)
        self.assertEqual(payment["action"], "already_payment_requested")
        self.assertEqual(payment["stage_id"], self.stage_payment.id)

        closed = close_friend_ticket(env, ticket.id)
        self.assertEqual(closed["action"], "closed")
        ticket.invalidate_recordset()
        self.assertEqual(ticket.stage_id, self.stage_done)

        invoice = download_friend_service_order_invoice_pdf(env, order_id)
        self.assertTrue(invoice["success"])
        self.assertEqual(invoice["mimetype"], "application/pdf")
        self.assertIn("/friend/media/service-order/", invoice["pdf_url"])

        done = list_friend_helpdesk_tickets_done(env)
        self.assertIn(ticket.id, [row["id"] for row in done["tickets"]])

    def test_repair_can_remove_a_part_before_submit(self):
        ticket = self._create_ticket("Remove part ticket", self.no_fee_category)
        env = self._accept_and_warranty(ticket, serial="SN-REMOVE-1")
        update_friend_ticket_is_product_broken(env, ticket.id, True)
        created = get_or_create_friend_service_order(env, ticket.id)
        order_id = created["service_order"]["id"]
        add_friend_service_order_line(env, order_id, self.spare.id, quantity=1)
        added = add_friend_service_order_line(
            env, order_id, self.spare_two.id, quantity=1
        )
        line_id = added["line"]["id"]
        removed = remove_friend_service_order_line(env, order_id, line_id)
        self.assertEqual(removed["removed_line_id"], line_id)
        product_ids = [line["product_id"] for line in removed["lines"]]
        self.assertIn(self.spare.id, product_ids)
        self.assertNotIn(self.spare_two.id, product_ids)

    def test_out_of_warranty_service_bills_service_charge_then_close(self):
        """Out of warranty Service: visit charge bill → payment stage → close."""
        ticket = self._create_ticket(
            "Out of warranty service", self.service_category
        )
        env = self._accept_and_warranty(ticket, without_barcode=True)
        update_friend_ticket_is_product_broken(env, ticket.id, False)

        created = get_or_create_friend_service_order(env, ticket.id)
        order = created["service_order"]
        self.assertTrue(
            any(line["is_service_fee"] for line in order["lines"]),
            "Out-of-warranty service must auto-add the visit charge line.",
        )
        self.assertGreater(order["amount_total"], 0)

        confirmed = confirm_friend_ticket_billing(env, ticket.id)
        self.assertEqual(confirmed["service_order"]["state"], "confirmed")
        ticket.invalidate_recordset()
        self.assertEqual(ticket.stage_id, self.stage_payment)
        self.assertGreater(
            confirmed["service_order"]["amount_total"], 0
        )

        closed = close_friend_ticket(env, ticket.id)
        self.assertEqual(closed["action"], "closed")

        invoice = download_friend_service_order_invoice_pdf(env, order["id"])
        self.assertTrue(invoice["pdf_url"])

    def test_cannot_add_parts_after_bill_is_submitted(self):
        ticket = self._create_ticket("Locked lines ticket", self.no_fee_category)
        env = self._accept_and_warranty(ticket, serial="SN-LOCK-1")
        update_friend_ticket_is_product_broken(env, ticket.id, True)
        created = get_or_create_friend_service_order(env, ticket.id)
        order_id = created["service_order"]["id"]
        add_friend_service_order_line(env, order_id, self.spare.id, quantity=1)
        confirm_friend_ticket_billing(env, ticket.id)
        with self.assertRaises(UserError):
            add_friend_service_order_line(
                env, order_id, self.spare_two.id, quantity=1
            )
