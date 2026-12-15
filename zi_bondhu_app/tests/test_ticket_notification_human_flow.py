# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

"""Human-scenario tests for the Zi Bondhu ticket notification → close flow.

Maps to TICKET_NOTIFICATION_FLOW.md (technician lifecycle on the server APIs
the Android app calls). Client-only steps (dialer, tray buttons, locale) are
out of scope; each case still walks the same order a technician would.
"""

from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import common, tagged

from odoo.addons.zi_bondhu_app.friend_dashboard_api import get_friend_dashboard
from odoo.addons.zi_bondhu_app.friend_helpdesk_api import (
    assign_friend_ticket_to_me,
    close_friend_ticket,
    list_friend_helpdesk_tickets,
    list_friend_helpdesk_tickets_done,
    update_friend_ticket_is_product_broken,
    update_friend_ticket_is_without_barcode,
    update_friend_ticket_product_serial_number,
)
from odoo.addons.zi_bondhu_app.tests.common import friend_env, unique_login


@tagged("post_install", "-at_install", "zi_bondhu_app", "ticket_notification_flow")
class TestTicketNotificationHumanFlow(common.TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Creating tickets on the Awaiting/notify stage can enqueue FCM/SMS.
        # Payload tests call prepare_* directly; skip live delivery here.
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
            {"name": "Human Flow Division", "country_id": country.id}
        )
        cls.district = cls.env["district"].create(
            {
                "name": "Human Flow District",
                "division_id": cls.division.id,
                "country_id": country.id,
            }
        )
        cls.upazila = cls.env["district.thana"].create(
            {
                "name": "Human Flow Upazila",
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
        cls.stage_in_progress = cls.env.ref(
            "helpdesk_mgmt.helpdesk_ticket_stage_in_progress"
        )
        cls.stage_done = cls.env.ref("helpdesk_mgmt.helpdesk_ticket_stage_done")
        cls.env["helpdesk.ticket.category"].sync_friend_standard_categories()
        cls.category = cls.env.ref("zi_bondhu_app.helpdesk_ticket_category_service")
        cls.partner = cls.env["res.partner"].create(
            {
                "name": "Rahim Customer",
                "street": "House-14, Avenue-6, Block-H, Sector-17, Uttara, Dhaka 1230.",
                "mobile": "01711112222",
                "phone": "01711112222",
            }
        )
        portal = cls.env.ref("base.group_portal")
        helpdesk = cls.env.ref("zi_bondhu_app.group_friend_helpdesk_technician")
        cls.technician = cls._create_friend(
            "Karim Technician",
            unique_login("human.karim"),
            groups=[portal.id, helpdesk.id],
            token="human-karim-fcm",
        )
        cls.other_technician = cls._create_friend(
            "Tanvir Technician",
            unique_login("human.tanvir"),
            groups=[portal.id, helpdesk.id],
            token="human-tanvir-fcm",
        )

    @classmethod
    def _create_friend(cls, name, login, groups, token):
        return cls.env["res.users"].with_context(no_reset_password=True).create(
            {
                "name": name,
                "login": login,
                "email": login,
                "password": "human-flow-pass",
                "groups_id": [(6, 0, groups)],
                "share": True,
                "lang": "en_US",
                "is_technician": True,
                "is_approved": True,
                "division_id": cls.division.id,
                "district_id": cls.district.id,
                "upazila_id": cls.upazila.id,
                "firebase_device_token": token,
            }
        )

    def _create_awaiting_ticket(self, name="Human flow ticket", **extra):
        vals = {
            "name": name,
            "description": "<p>Filter not working</p>",
            "stage_id": self.stage_awaiting.id,
            "partner_id": self.partner.id,
            "category_id": self.category.id,
            "division_id": self.division.id,
            "district_id": self.district.id,
            "upazila_id": self.upazila.id,
            "contact_person_number": "01711112222",
            "user_id": False,
        }
        vals.update(extra)
        return (
            self.env["helpdesk.ticket"]
            .with_context(skip_friend_crm_outbound=True)
            .create(vals)
        )

    def _env(self, user):
        return friend_env(self.env, user=user)

    def _listed_ids(self, user):
        result = list_friend_helpdesk_tickets(self._env(user))
        return [row["id"] for row in result["tickets"]]

    def _listed_row(self, user, ticket_id):
        result = list_friend_helpdesk_tickets(self._env(user))
        return next(row for row in result["tickets"] if row["id"] == ticket_id)

    def test_step1_notification_payload_is_an_assignment(self):
        """Push counts as assignment when data contains ticket_id (Odoo id)."""
        ticket_vals = {}
        if "crm_ticket_number" in self.env["helpdesk.ticket"]._fields:
            ticket_vals["crm_ticket_number"] = "SR-HUMAN-0001"
        ticket = self._create_awaiting_ticket(**ticket_vals)

        fcm = self.env["helpdesk.fcm.service"]
        recipients = fcm.get_ticket_recipient_users(ticket)
        self.assertIn(self.technician, recipients)
        self.assertIn(self.other_technician, recipients)

        message = fcm.prepare_ticket_stage_notification(ticket)
        data = message["data"]
        self.assertEqual(data["ticket_id"], str(ticket.id))
        self.assertEqual(data.get("ticketId", data["ticket_id"]), str(ticket.id))
        self.assertEqual(data["number"], ticket.number)
        self.assertEqual(data["category"], self.category.name)
        self.assertIn("House-14", message["body"])
        self.assertTrue(ticket.unattended)
        self.assertEqual(ticket.stage_id, self.stage_awaiting)

        with patch.object(
            type(self.env["bquick.firebase.service"]),
            "send_notifications_to_users",
            return_value={"sent": 2, "failed": 0},
        ) as send_mock:
            fcm._send_ticket_stage_fcm(recipients, message)
        send_mock.assert_called_once()
        self.assertTrue(send_mock.call_args.kwargs.get("data_only"))
        self.assertEqual(
            send_mock.call_args.kwargs["data"]["ticket_id"], str(ticket.id)
        )

    def test_step1_inbox_shows_unassigned_ticket_to_local_technicians(self):
        ticket = self._create_awaiting_ticket()
        self.assertIn(ticket.id, self._listed_ids(self.technician))
        self.assertIn(ticket.id, self._listed_ids(self.other_technician))
        row = self._listed_row(self.technician, ticket.id)
        self.assertFalse(row["user_id"])
        self.assertEqual(row["stage_id"], self.stage_awaiting.id)
        self.assertEqual(row["contact_person_number"], "01711112222")
        self.assertEqual(row["customer_name"], "Rahim Customer")
        self.assertIn("House-14", row["full_address"] or "")

    def test_step2_reject_leaves_ticket_in_the_pool(self):
        """Reject from the tray is client-side while unattended: ticket stays open."""
        ticket = self._create_awaiting_ticket()
        self.assertFalse(ticket.user_id)
        self.assertEqual(ticket.stage_id, self.stage_awaiting)

        other_env = self._env(self.other_technician)
        claimed = assign_friend_ticket_to_me(other_env, ticket.id)
        self.assertEqual(claimed["action"], "assigned")
        ticket.invalidate_recordset()
        self.assertEqual(ticket.user_id, self.other_technician)
        self.assertEqual(ticket.stage_id, self.stage_assigned)
        self.assertNotIn(ticket.id, self._listed_ids(self.technician))

    def test_step2_accept_assigns_and_blocks_the_other_technician(self):
        ticket = self._create_awaiting_ticket()
        env = self._env(self.technician)
        result = assign_friend_ticket_to_me(env, ticket.id)
        self.assertTrue(result["success"])
        self.assertEqual(result["action"], "assigned")
        self.assertEqual(result["user_id"], self.technician.id)
        self.assertEqual(result["stage_id"], self.stage_assigned.id)
        ticket.invalidate_recordset()
        self.assertEqual(ticket.user_id, self.technician)
        self.assertFalse(ticket.unattended)

        with self.assertRaises(UserError):
            assign_friend_ticket_to_me(self._env(self.other_technician), ticket.id)

        self.assertIn(ticket.id, self._listed_ids(self.technician))
        self.assertNotIn(ticket.id, self._listed_ids(self.other_technician))

    def test_step3_accepted_ticket_exposes_customer_number_for_call(self):
        ticket = self._create_awaiting_ticket()
        assign_friend_ticket_to_me(self._env(self.technician), ticket.id)
        row = self._listed_row(self.technician, ticket.id)
        self.assertEqual(row["contact_person_number"], "01711112222")
        self.assertTrue(row["user_id"])

    def test_step4_scan_barcode_starts_service(self):
        ticket = self._create_awaiting_ticket()
        env = self._env(self.technician)
        assign_friend_ticket_to_me(env, ticket.id)
        result = update_friend_ticket_product_serial_number(
            env, ticket.id, "SN-WATER-001"
        )
        self.assertEqual(result["product_serial_number"], "SN-WATER-001")
        self.assertFalse(result["is_without_barcode"])
        self.assertEqual(result["stage_id"], self.stage_in_progress.id)
        ticket.invalidate_recordset()
        self.assertEqual(ticket.product_serial_number, "SN-WATER-001")
        self.assertEqual(ticket.stage_id, self.stage_in_progress)

    def test_step4_product_has_no_barcode_is_out_of_warranty(self):
        ticket = self._create_awaiting_ticket()
        env = self._env(self.technician)
        assign_friend_ticket_to_me(env, ticket.id)
        result = update_friend_ticket_is_without_barcode(env, ticket.id, True)
        self.assertTrue(result["is_without_barcode"])
        self.assertEqual(result["stage_id"], self.stage_in_progress.id)
        ticket.invalidate_recordset()
        self.assertTrue(ticket.is_without_barcode)
        self.assertEqual(ticket.stage_id, self.stage_in_progress)

    def test_step5_service_option_is_not_broken(self):
        ticket = self._create_awaiting_ticket()
        env = self._env(self.technician)
        assign_friend_ticket_to_me(env, ticket.id)
        update_friend_ticket_is_without_barcode(env, ticket.id, True)
        result = update_friend_ticket_is_product_broken(env, ticket.id, False)
        self.assertFalse(result["is_product_broken"])
        ticket.invalidate_recordset()
        self.assertFalse(ticket.is_product_broken)

    def test_step5_repair_option_is_broken(self):
        ticket = self._create_awaiting_ticket()
        env = self._env(self.technician)
        assign_friend_ticket_to_me(env, ticket.id)
        update_friend_ticket_product_serial_number(env, ticket.id, "SN-REPAIR-1")
        result = update_friend_ticket_is_product_broken(env, ticket.id, True)
        self.assertTrue(result["is_product_broken"])
        ticket.invalidate_recordset()
        self.assertTrue(ticket.is_product_broken)

    def test_shortest_path_accept_warranty_service_close(self):
        """Accept → no barcode → Service → Close ticket (doc shortest path)."""
        ticket = self._create_awaiting_ticket(name="Shortest path ticket")
        env = self._env(self.technician)

        before = get_friend_dashboard(env)
        before_count = before["today_ticket_closings"]["count"]

        assign_friend_ticket_to_me(env, ticket.id)
        update_friend_ticket_is_without_barcode(env, ticket.id, True)
        update_friend_ticket_is_product_broken(env, ticket.id, False)
        closed = close_friend_ticket(env, ticket.id)

        self.assertEqual(closed["action"], "closed")
        self.assertTrue(closed["closed"])
        self.assertEqual(closed["stage_id"], self.stage_done.id)
        ticket.invalidate_recordset()
        self.assertEqual(ticket.stage_id, self.stage_done)
        self.assertTrue(ticket.closed_date)

        self.assertNotIn(ticket.id, self._listed_ids(self.technician))
        done = list_friend_helpdesk_tickets_done(env)
        self.assertIn(ticket.id, [row["id"] for row in done["tickets"]])

        after = get_friend_dashboard(env)
        self.assertEqual(
            after["today_ticket_closings"]["count"], before_count + 1
        )

        already = close_friend_ticket(env, ticket.id)
        self.assertEqual(already["action"], "already_closed")

    def test_close_is_blocked_for_a_technician_who_does_not_own_the_ticket(self):
        ticket = self._create_awaiting_ticket()
        assign_friend_ticket_to_me(self._env(self.technician), ticket.id)
        with self.assertRaises(UserError):
            close_friend_ticket(self._env(self.other_technician), ticket.id)

    def test_warranty_and_close_are_blocked_before_accept(self):
        ticket = self._create_awaiting_ticket()
        env = self._env(self.technician)
        with self.assertRaises(UserError):
            update_friend_ticket_is_without_barcode(env, ticket.id, True)
        with self.assertRaises(UserError):
            close_friend_ticket(env, ticket.id)
        self.assertFalse(ticket.user_id)
        self.assertEqual(ticket.stage_id, self.stage_awaiting)
