# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo.tests import common, tagged


@tagged("post_install", "-at_install")
class TestHelpdeskFcmRecipients(common.TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.helpdesk_group = cls.env.ref(
            "zi_bondhu_app.group_friend_helpdesk_technician"
        )
        portal_group = cls.env.ref("base.group_portal")
        country = cls.env.ref("base.bd") or cls.env.ref("base.main_company").country_id
        cls.division = cls.env["division"].create(
            {"name": "FCM Test Division", "country_id": country.id}
        )
        cls.district_a = cls.env["district"].create(
            {
                "name": "FCM District A",
                "division_id": cls.division.id,
                "country_id": country.id,
            }
        )
        cls.district_b = cls.env["district"].create(
            {
                "name": "FCM District B",
                "division_id": cls.division.id,
                "country_id": country.id,
            }
        )
        cls.upazila_a1 = cls.env["district.thana"].create(
            {
                "name": "FCM Upazila A1",
                "district_id": cls.district_a.id,
                "division_id": cls.division.id,
                "country_id": country.id,
            }
        )
        cls.upazila_a2 = cls.env["district.thana"].create(
            {
                "name": "FCM Upazila A2",
                "district_id": cls.district_a.id,
                "division_id": cls.division.id,
                "country_id": country.id,
            }
        )
        cls.upazila_b1 = cls.env["district.thana"].create(
            {
                "name": "FCM Upazila B1",
                "district_id": cls.district_b.id,
                "division_id": cls.division.id,
                "country_id": country.id,
            }
        )
        cls.upazila_a3 = cls.env["district.thana"].create(
            {
                "name": "FCM Upazila A3 Empty",
                "district_id": cls.district_a.id,
                "division_id": cls.division.id,
                "country_id": country.id,
            }
        )
        cls.technician_upazila = cls.env["res.users"].create(
            {
                "name": "FCM Upazila Technician",
                "login": "fcm.upazila.technician@example.com",
                "password": "fcm-upazila-pass",
                "groups_id": [(6, 0, [portal_group.id, cls.helpdesk_group.id])],
                "is_technician": True,
                "is_approved": True,
                "firebase_device_token": "fcm-token-upazila",
                "division_id": cls.division.id,
                "district_id": cls.district_a.id,
                "upazila_id": cls.upazila_a1.id,
            }
        )
        cls.plumber_district = cls.env["res.users"].create(
            {
                "name": "FCM District Plumber",
                "login": "fcm.district.plumber@example.com",
                "password": "fcm-district-pass",
                "groups_id": [(6, 0, [portal_group.id, cls.helpdesk_group.id])],
                "is_plumber": True,
                "is_approved": True,
                "firebase_device_token": "fcm-token-district",
                "division_id": cls.division.id,
                "district_id": cls.district_a.id,
                "upazila_id": cls.upazila_a2.id,
            }
        )
        cls.technician_other_district = cls.env["res.users"].create(
            {
                "name": "FCM Other District Technician",
                "login": "fcm.other.district@example.com",
                "password": "fcm-other-pass",
                "groups_id": [(6, 0, [portal_group.id, cls.helpdesk_group.id])],
                "is_technician": True,
                "is_approved": True,
                "firebase_device_token": "fcm-token-other",
                "division_id": cls.division.id,
                "district_id": cls.district_b.id,
                "upazila_id": cls.upazila_b1.id,
            }
        )
        cls.pending_technician = cls.env["res.users"].create(
            {
                "name": "FCM Pending Technician",
                "login": "fcm.pending.technician@example.com",
                "password": "fcm-pending-pass",
                "groups_id": [(6, 0, [portal_group.id, cls.helpdesk_group.id])],
                "is_technician": True,
                "is_approved": False,
                "firebase_device_token": "fcm-token-pending",
                "district_id": cls.district_a.id,
                "upazila_id": cls.upazila_a1.id,
            }
        )
        cls.team = cls.env["helpdesk.ticket.team"].create(
            {
                "name": "FCM Test Team",
                "alias_name": "fcm-test-team",
            }
        )
        cls.fcm_service = cls.env["helpdesk.fcm.service"]

    def _create_ticket(self, **extra):
        vals = {
            "name": "FCM recipient test",
            "description": "<p>Test</p>",
            "team_id": self.team.id,
        }
        vals.update(extra)
        return self.env["helpdesk.ticket"].create(vals)

    def test_prefers_upazila_match_over_district(self):
        ticket = self._create_ticket(
            district_id=self.district_a.id,
            upazila_id=self.upazila_a1.id,
        )
        recipients = self.fcm_service.get_ticket_recipient_users(ticket)
        self.assertEqual(recipients, self.technician_upazila)
        self.assertNotIn(self.plumber_district, recipients)

    def test_falls_back_to_district_when_no_upazila_match(self):
        ticket = self._create_ticket(
            district_id=self.district_a.id,
            upazila_id=self.upazila_a3.id,
        )
        recipients = self.fcm_service.get_ticket_recipient_users(ticket)
        self.assertIn(self.plumber_district, recipients)
        self.assertIn(self.technician_upazila, recipients)
        self.assertNotIn(self.technician_other_district, recipients)

    def test_skips_other_district_users(self):
        ticket = self._create_ticket(
            district_id=self.district_b.id,
            upazila_id=self.upazila_b1.id,
        )
        recipients = self.fcm_service.get_ticket_recipient_users(ticket)
        self.assertEqual(recipients, self.technician_other_district)

    def test_posts_note_when_no_recipients(self):
        ticket = self._create_ticket(
            district_id=self.district_b.id,
            upazila_id=self.upazila_b1.id,
        )
        self.technician_other_district.write({"firebase_device_token": False})
        before = len(ticket.message_ids)
        recipients = self.fcm_service.get_ticket_recipient_users(ticket)
        self.assertFalse(recipients)
        self.assertGreater(len(ticket.message_ids), before)
        self.assertIn(
            "Firebase push skipped",
            ticket.message_ids[0].body,
        )

    def test_unapproved_users_are_never_recipients(self):
        ticket = self._create_ticket(
            district_id=self.district_a.id,
            upazila_id=self.upazila_a1.id,
        )
        self.technician_upazila.write({"firebase_device_token": False})
        recipients = self.fcm_service.get_ticket_recipient_users(ticket)
        self.assertNotIn(self.pending_technician, recipients)
