# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import common, tagged

from odoo.addons.zi_bondhu_app.friend_helpdesk_api import (
    list_friend_helpdesk_tickets,
    list_friend_helpdesk_tickets_done,
)
from odoo.addons.zi_bondhu_app.tests.common import friend_env


@tagged("post_install", "-at_install")
class TestFriendHelpdeskTicketListApi(common.TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        country = cls.env.ref("base.bd") or cls.env.ref("base.main_company").country_id
        cls.division = cls.env["division"].create(
            {"name": "Ticket List Division", "country_id": country.id}
        )
        cls.district = cls.env["district"].create(
            {
                "name": "Ticket List District",
                "division_id": cls.division.id,
                "country_id": country.id,
            }
        )
        cls.upazila = cls.env["district.thana"].create(
            {
                "name": "Ticket List Upazila",
                "district_id": cls.district.id,
                "division_id": cls.division.id,
                "country_id": country.id,
            }
        )
        cls.other_upazila = cls.env["district.thana"].create(
            {
                "name": "Other Ticket List Upazila",
                "district_id": cls.district.id,
                "division_id": cls.division.id,
                "country_id": country.id,
            }
        )
        cls.empty_upazila = cls.env["district.thana"].create(
            {
                "name": "Empty Ticket List Upazila",
                "district_id": cls.district.id,
                "division_id": cls.division.id,
                "country_id": country.id,
            }
        )
        cls.technician = cls.env["res.users"].create(
            {
                "name": "Ticket List Technician",
                "login": "ticket.list.technician@example.com",
                "password": "ticket-list-pass",
                "groups_id": [(6, 0, [cls.env.ref("base.group_portal").id])],
                "is_technician": True,
                "is_approved": True,
                "division_id": cls.division.id,
                "district_id": cls.district.id,
                "upazila_id": cls.upazila.id,
                "firebase_device_token": "ticket-list-token",
            }
        )
        cls.other_technician = cls.env["res.users"].create(
            {
                "name": "Other Ticket List Technician",
                "login": "other.ticket.list.technician@example.com",
                "password": "other-ticket-list-pass",
                "groups_id": [(6, 0, [cls.env.ref("base.group_portal").id])],
                "is_technician": True,
                "is_approved": True,
                "division_id": cls.division.id,
                "district_id": cls.district.id,
                "upazila_id": cls.other_upazila.id,
                "firebase_device_token": "other-ticket-list-token",
            }
        )
        cls.stage_new = cls.env.ref("helpdesk_mgmt.helpdesk_ticket_stage_new")
        cls.stage_assigned = cls.env.ref(
            "zi_bondhu_app.helpdesk_ticket_stage_assigned"
        )
        cls.stage_done = cls.env.ref("helpdesk_mgmt.helpdesk_ticket_stage_done")
        cls.stage_cancelled = cls.env.ref(
            "helpdesk_mgmt.helpdesk_ticket_stage_cancelled"
        )

    def _create_ticket(self, **extra):
        vals = {
            "name": "Ticket list test",
            "description": "<p>Ticket list test</p>",
            "division_id": self.division.id,
            "district_id": self.district.id,
            "upazila_id": self.upazila.id,
        }
        vals.update(extra)
        return self.env["helpdesk.ticket"].create(vals)

    def test_list_location_matches_fcm_recipient_rules(self):
        fcm_service = self.env["helpdesk.fcm.service"]
        ticket_upazila = self._create_ticket(
            name="Unassigned in technician upazila",
            user_id=False,
            stage_id=self.stage_assigned.id,
            upazila_id=self.upazila.id,
        )
        ticket_district_fallback = self._create_ticket(
            name="Unassigned empty upazila district fallback",
            user_id=False,
            stage_id=self.stage_assigned.id,
            district_id=self.district.id,
            upazila_id=self.empty_upazila.id,
        )
        ticket_other_upazila = self._create_ticket(
            name="Unassigned other upazila with local recipient",
            user_id=False,
            stage_id=self.stage_assigned.id,
            upazila_id=self.other_upazila.id,
        )

        env = self.env(user=self.technician)
        ticket_ids = [row["id"] for row in list_friend_helpdesk_tickets(env)["tickets"]]
        self.assertIn(ticket_upazila.id, ticket_ids)
        self.assertIn(ticket_district_fallback.id, ticket_ids)
        self.assertNotIn(ticket_other_upazila.id, ticket_ids)
        self.assertTrue(
            fcm_service.user_is_unassigned_ticket_location_match(
                self.technician, ticket_upazila
            )
        )
        self.assertTrue(
            fcm_service.user_is_unassigned_ticket_location_match(
                self.technician, ticket_district_fallback
            )
        )
        self.assertFalse(
            fcm_service.user_is_unassigned_ticket_location_match(
                self.technician, ticket_other_upazila
            )
        )

    def test_list_active_excludes_terminal_stages(self):
        assigned = self._create_ticket(
            name="Assigned visible",
            user_id=self.technician.id,
            stage_id=self.stage_assigned.id,
        )
        self._create_ticket(
            name="New hidden",
            stage_id=self.stage_new.id,
        )
        self._create_ticket(
            name="Done hidden",
            user_id=self.technician.id,
            stage_id=self.stage_done.id,
        )
        self._create_ticket(
            name="Cancelled hidden",
            user_id=self.technician.id,
            stage_id=self.stage_cancelled.id,
        )

        env = self.env(user=self.technician)
        result = list_friend_helpdesk_tickets(env)
        ticket_ids = [row["id"] for row in result["tickets"]]
        self.assertIn(assigned.id, ticket_ids)
        self.assertEqual(len([row for row in result["tickets"] if row["id"] == assigned.id]), 1)
        self.assertFalse(result["limit"])
        self.assertEqual(result["offset"], 0)

    def test_list_active_includes_unassigned_upazila_tickets(self):
        visible = self._create_ticket(
            name="Unassigned in upazila",
            user_id=False,
            stage_id=self.stage_assigned.id,
        )
        hidden = self._create_ticket(
            name="Unassigned other upazila",
            user_id=False,
            upazila_id=self.other_upazila.id,
            stage_id=self.stage_assigned.id,
        )

        env = self.env(user=self.technician)
        ticket_ids = [row["id"] for row in list_friend_helpdesk_tickets(env)["tickets"]]
        self.assertIn(visible.id, ticket_ids)
        self.assertNotIn(hidden.id, ticket_ids)

    def test_list_done_only_returns_done_tickets(self):
        done_ticket = self._create_ticket(
            name="Done visible",
            user_id=self.technician.id,
            stage_id=self.stage_done.id,
        )
        self._create_ticket(
            name="Assigned hidden",
            user_id=self.technician.id,
            stage_id=self.stage_assigned.id,
        )

        env = self.env(user=self.technician)
        result = list_friend_helpdesk_tickets_done(env)
        ticket_ids = [row["id"] for row in result["tickets"]]
        self.assertEqual(ticket_ids, [done_ticket.id])
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["tickets"][0]["stage_name"], self.stage_done.name)

    def test_list_returns_customer_full_address(self):
        partner = self.env["res.partner"].create(
            {
                "name": "Address Test Customer",
                "street": "House 12, Road 5, Block B",
            }
        )
        self.assertEqual(partner.customer_rank, 0)
        ticket = self._create_ticket(
            name="Address test ticket",
            partner_id=partner.id,
            user_id=self.technician.id,
            stage_id=self.stage_assigned.id,
        )

        env = self.env(user=self.technician)
        active = list_friend_helpdesk_tickets(env)
        row = next(item for item in active["tickets"] if item["id"] == ticket.id)
        self.assertEqual(row["full_address"], "House 12, Road 5, Block B")
        self.assertEqual(row["partner_id"], partner.id)
        self.assertEqual(row["partner_name"], "Address Test Customer")
        self.assertEqual(row["customer_name"], "Address Test Customer")

        ticket.write({"stage_id": self.stage_done.id})
        done = list_friend_helpdesk_tickets_done(env)
        done_row = next(item for item in done["tickets"] if item["id"] == ticket.id)
        self.assertEqual(done_row["full_address"], "House 12, Road 5, Block B")
        self.assertEqual(done_row["partner_id"], partner.id)
        self.assertEqual(done_row["partner_name"], "Address Test Customer")

    def test_list_returns_product_fields(self):
        product = self.env["product.product"].create(
            {
                "name": "List API Product",
                "type": "service",
                "service_ok": True,
            }
        )
        ticket = self._create_ticket(
            name="Product fields test",
            user_id=self.technician.id,
            stage_id=self.stage_assigned.id,
            product_id=product.id,
            product_type="Laptop",
            model_name="HP Pavilion",
            product_serial_number="SN-LIST-001",
            contact_person_number="01700001111",
            is_product_broken=True,
            is_without_barcode=True,
        )

        env = self.env(user=self.technician)
        row = next(
            item
            for item in list_friend_helpdesk_tickets(env)["tickets"]
            if item["id"] == ticket.id
        )
        self.assertEqual(row["product_id"], product.id)
        self.assertEqual(row["product_name"], product.display_name)
        self.assertEqual(row["product_type"], "Laptop")
        self.assertEqual(row["model_name"], "HP Pavilion")
        self.assertEqual(row["product_serial_number"], "SN-LIST-001")
        self.assertEqual(row["contact_person_number"], "01700001111")
        self.assertTrue(row["is_product_broken"])
        self.assertTrue(row["is_without_barcode"])

    def test_list_returns_category_id_and_translated_name(self):
        category = self.env["helpdesk.ticket.category"].create(
            {"name": "Repair Service"}
        )
        ticket = self._create_ticket(
            name="Category list test",
            user_id=self.technician.id,
            stage_id=self.stage_assigned.id,
            category_id=category.id,
        )

        env = self.env(user=self.technician)
        row = next(
            item
            for item in list_friend_helpdesk_tickets(env)["tickets"]
            if item["id"] == ticket.id
        )
        self.assertEqual(row["category_id"], category.id)
        self.assertEqual(row["service_type"], "Repair Service")

        ticket.write({"stage_id": self.stage_done.id})
        done_row = next(
            item
            for item in list_friend_helpdesk_tickets_done(env)["tickets"]
            if item["id"] == ticket.id
        )
        self.assertEqual(done_row["category_id"], category.id)
        self.assertEqual(done_row["service_type"], "Repair Service")

    def test_list_done_excludes_other_technician_tickets(self):
        self._create_ticket(
            name="Done other technician",
            user_id=self.other_technician.id,
            stage_id=self.stage_done.id,
        )

        env = self.env(user=self.technician)
        self.assertFalse(list_friend_helpdesk_tickets_done(env)["tickets"])

    def test_list_returns_all_without_limit(self):
        created = []
        for index in range(3):
            created.append(
                self._create_ticket(
                    name=f"All visible {index}",
                    user_id=self.technician.id,
                    stage_id=self.stage_assigned.id,
                )
            )

        env = self.env(user=self.technician)
        result = list_friend_helpdesk_tickets(env)
        returned_ids = {row["id"] for row in result["tickets"]}
        for ticket in created:
            self.assertIn(ticket.id, returned_ids)
        self.assertFalse(result["limit"])
        self.assertEqual(result["count"], 3)
        self.assertEqual(len(result["tickets"]), 3)

    def test_list_pagination(self):
        for index in range(3):
            self._create_ticket(
                name=f"Assigned {index}",
                user_id=self.technician.id,
                stage_id=self.stage_assigned.id,
            )

        env = self.env(user=self.technician)
        page = list_friend_helpdesk_tickets(env, limit=2, offset=1)
        self.assertEqual(page["count"], 3)
        self.assertEqual(len(page["tickets"]), 2)
        self.assertEqual(page["limit"], 2)
        self.assertEqual(page["offset"], 1)

    def test_list_across_company_context(self):
        """Tickets stay visible when allowed companies exclude ticket company."""
        company_b = self.env["res.company"].create({"name": "Ticket List Other Co"})
        self.technician.write(
            {
                "company_id": self.env.company.id,
                "company_ids": [Command.set([self.env.company.id])],
            }
        )
        ticket = self._create_ticket(
            name="Other company assigned",
            user_id=self.technician.id,
            stage_id=self.stage_assigned.id,
            company_id=company_b.id,
        )
        env = friend_env(
            self.env,
            user=self.technician,
            allowed_company_ids=[self.env.company.id],
        )
        self.assertFalse(
            env["helpdesk.ticket"].search([("id", "=", ticket.id)])
        )
        result = list_friend_helpdesk_tickets(env)
        ticket_ids = {row["id"] for row in result["tickets"]}
        self.assertIn(ticket.id, ticket_ids)

    def test_list_accepts_lang(self):
        category = self.env["helpdesk.ticket.category"].create(
            {"name": "Repair Service"}
        )
        self._create_ticket(
            name="Lang list test",
            user_id=self.technician.id,
            stage_id=self.stage_assigned.id,
            category_id=category.id,
        )
        env = self.env(user=self.technician)
        result = list_friend_helpdesk_tickets(env, lang="en_US")
        self.assertEqual(result["lang"], "en_US")
        self.assertTrue(result["tickets"])

    def test_list_translates_product_stage_and_category_names(self):
        bn_lang = self.env["res.lang"].with_context(active_test=False).search(
            [("code", "=", "bn_IN")], limit=1
        )
        if not bn_lang:
            bn_lang = self.env["res.lang"].create(
                {
                    "name": "Bengali (India)",
                    "code": "bn_IN",
                    "iso_code": "bn_IN",
                    "url_code": "bn",
                }
            )
        elif not bn_lang.active:
            bn_lang.active = True

        product = self.env["product.product"].create(
            {
                "name": "Flush Valve EN",
                "type": "consu",
                "sale_ok": True,
            }
        )
        product.with_context(lang="bn_IN").write({"name": "ফ্লাশ ভালভ"})
        category = self.env["helpdesk.ticket.category"].create(
            {"name": "Service EN"}
        )
        category.with_context(lang="bn_IN").write({"name": "সার্ভিস"})
        self.stage_assigned.update_field_translations(
            "name",
            {"bn_IN": "নির্ধারিত"},
        )
        ticket = self._create_ticket(
            name="Bangla fields test",
            user_id=self.technician.id,
            stage_id=self.stage_assigned.id,
            product_id=product.id,
            category_id=category.id,
        )

        env = self.env(user=self.technician)
        row = next(
            item
            for item in list_friend_helpdesk_tickets(env, lang="bn_IN")["tickets"]
            if item["id"] == ticket.id
        )
        self.assertEqual(row["product_name"], "ফ্লাশ ভালভ")
        self.assertEqual(row["service_type"], "সার্ভিস")
        self.assertEqual(row["stage_name"], "নির্ধারিত")
        self.assertNotEqual(
            row["product_name"],
            product.with_context(lang="en_US").display_name,
        )

    def test_list_orders_by_create_date_desc(self):
        older = self._create_ticket(
            name="Older ticket",
            user_id=self.technician.id,
            stage_id=self.stage_assigned.id,
        )
        newer = self._create_ticket(
            name="Newer ticket",
            user_id=self.technician.id,
            stage_id=self.stage_assigned.id,
        )
        self.env.cr.execute(
            """
            UPDATE helpdesk_ticket
               SET create_date = %s
             WHERE id = %s
            """,
            ("2026-01-01 10:00:00", older.id),
        )
        self.env.cr.execute(
            """
            UPDATE helpdesk_ticket
               SET create_date = %s
             WHERE id = %s
            """,
            ("2026-02-01 10:00:00", newer.id),
        )

        env = self.env(user=self.technician)
        ticket_ids = [row["id"] for row in list_friend_helpdesk_tickets(env)["tickets"]]
        self.assertEqual(ticket_ids.index(newer.id), 0)
        self.assertLess(ticket_ids.index(newer.id), ticket_ids.index(older.id))

    def test_list_rejects_non_friend_user(self):
        internal = self.env.ref("base.user_admin")
        with self.assertRaises(UserError):
            list_friend_helpdesk_tickets(self.env(user=internal))
