# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from unittest.mock import patch

from odoo.tests import common, tagged


@tagged("post_install", "-at_install")
class TestHelpdeskFcmAwaitingNotification(common.TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        country = cls.env.ref("base.bd") or cls.env.ref("base.main_company").country_id
        cls.division = cls.env["division"].create(
            {"name": "Notify Division", "country_id": country.id}
        )
        cls.district = cls.env["district"].create(
            {
                "name": "Notify District",
                "division_id": cls.division.id,
                "country_id": country.id,
            }
        )
        cls.upazila = cls.env["district.thana"].create(
            {
                "name": "Notify Upazila",
                "district_id": cls.district.id,
                "division_id": cls.division.id,
                "country_id": country.id,
            }
        )
        cls.category = cls.env["helpdesk.ticket.category"].create(
            {"name": "Installation"}
        )
        cls.partner = cls.env["res.partner"].create(
            {
                "name": "Notify Customer",
                "street": "House-14, Avenue-6, Block-H, Sector-17, Uttara, Dhaka 1230.",
            }
        )
        cls.stage_awaiting = cls.env.ref(
            "helpdesk_mgmt.helpdesk_ticket_stage_awaiting"
        )
        cls.stage_assigned = cls.env.ref(
            "zi_bondhu_app.helpdesk_ticket_stage_assigned"
        )
        cls.fcm_service = cls.env["helpdesk.fcm.service"]

    def _create_ticket(self, **vals):
        defaults = {
            "name": "Notify ticket",
            "description": "<p>/</p>",
            "stage_id": self.stage_awaiting.id,
            "partner_id": self.partner.id,
            "category_id": self.category.id,
            "division_id": self.division.id,
            "district_id": self.district.id,
            "upazila_id": self.upazila.id,
        }
        defaults.update(vals)
        return self.env["helpdesk.ticket"].create(defaults)

    def test_awaiting_notification_uses_crm_number_category_and_street(self):
        ticket_vals = {
            "stage_id": self.stage_awaiting.id,
        }
        if "crm_ticket_number" in self.env["helpdesk.ticket"]._fields:
            ticket_vals["crm_ticket_number"] = "SR-202605040220"
        ticket = self._create_ticket(**ticket_vals)

        message = self.fcm_service.prepare_ticket_stage_notification(ticket)
        expected_title = (
            "SR-202605040220"
            if "crm_ticket_number" in ticket._fields
            else ticket.number
        )
        self.assertEqual(message["title"], expected_title)
        self.assertEqual(
            message["body"],
            "Installation\nHouse-14, Avenue-6, Block-H, Sector-17, Uttara, Dhaka 1230.",
        )
        self.assertEqual(message["data"]["category"], "Installation")
        self.assertEqual(message["data"]["ticket_id"], str(ticket.id))
        self.assertEqual(message["data"]["number"], ticket.number)
        self.assertEqual(message["data"]["title"], message["title"])
        self.assertEqual(message["data"]["body"], message["body"])

    def test_awaiting_notification_falls_back_category_and_location(self):
        partner = self.env["res.partner"].create({"name": "No Address Customer"})
        ticket = self._create_ticket(
            partner_id=partner.id,
            category_id=False,
        )
        message = self.fcm_service.prepare_ticket_stage_notification(ticket)
        self.assertEqual(message["title"], ticket.number)
        self.assertEqual(
            message["body"],
            "Service Request\nNotify Upazila, Notify District, Notify Division",
        )

    def test_non_awaiting_keeps_default_template(self):
        ticket = self._create_ticket(stage_id=self.stage_assigned.id)
        message = self.fcm_service.prepare_ticket_stage_notification(ticket)
        self.assertEqual(message["title"], ticket.name)
        self.assertIn("moved to stage", message["body"])
        self.assertEqual(message["data"]["ticket_id"], str(ticket.id))
        self.assertEqual(message["data"]["title"], message["title"])
        self.assertEqual(message["data"]["body"], message["body"])

    def test_stage_fcm_uses_data_only_delivery(self):
        ticket = self._create_ticket()
        recipients = self.env["res.users"].browse([self.env.user.id])
        message = self.fcm_service.prepare_ticket_stage_notification(ticket)
        with patch.object(
            type(self.env["bquick.firebase.service"]),
            "send_notifications_to_users",
            return_value={"sent": 1, "failed": 0},
        ) as send_mock:
            self.fcm_service._send_ticket_stage_fcm(recipients, message)
        send_mock.assert_called_once()
        self.assertTrue(send_mock.call_args.kwargs.get("data_only"))

    def test_awaiting_notification_reads_category_across_companies(self):
        """Queue jobs often run as a user without the ticket's company."""
        other_company = self.env["res.company"].create({"name": "Water Birds Test Co"})
        category = self.env["helpdesk.ticket.category"].create(
            {
                "name": "Cross-Company Service",
                "company_id": other_company.id,
            }
        )
        ticket = self._create_ticket(
            category_id=category.id,
            company_id=other_company.id,
        )
        restricted = self.env["res.users"].create(
            {
                "name": "FCM Job User",
                "login": "fcm_job_cross_company@test",
                "company_id": self.env.company.id,
                "company_ids": [(6, 0, [self.env.company.id])],
                "groups_id": [(6, 0, [self.env.ref("base.group_user").id])],
            }
        )
        # Ticket must be readable in the job (sudo browse by id, as queue does).
        ticket_as_job = (
            self.env["helpdesk.ticket"]
            .with_user(restricted)
            .sudo()
            .browse(ticket.id)
        )
        message = (
            self.fcm_service.with_user(restricted)
            .prepare_ticket_stage_notification(ticket_as_job)
        )
        self.assertIn("Cross-Company Service", message["body"])
        self.assertEqual(message["data"]["category"], "Cross-Company Service")
