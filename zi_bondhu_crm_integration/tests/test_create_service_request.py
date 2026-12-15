# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestFriendCrmIntegration(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.crm_group = cls.env.ref(
            "zi_bondhu_crm_integration.group_friend_crm_integration"
        )
        cls.stage = cls.env["helpdesk.ticket.stage"].search([], limit=1)
        cls.category = cls.env["helpdesk.ticket.category"].search([], limit=1)
        cls.country = cls.env.ref("base.bd") or cls.env.ref("base.main_company").country_id
        cls.division = cls.env["division"].create(
            {"name": "CRM Location Division", "country_id": cls.country.id}
        )
        cls.district = cls.env["district"].create(
            {
                "name": "CRM Location District",
                "division_id": cls.division.id,
                "country_id": cls.country.id,
            }
        )
        cls.thana = cls.env["district.thana"].create(
            {
                "name": "CRM Location Thana",
                "district_id": cls.district.id,
                "division_id": cls.division.id,
                "country_id": cls.country.id,
            }
        )
        cls.portal_user = cls.env["res.users"].create(
            {
                "name": "Call Center Portal",
                "login": "callcenter.portal@example.com",
                "groups_id": [(6, 0, [cls.crm_group.id])],
            }
        )
        cls.api = cls.env["friend.crm.integration"].with_user(cls.portal_user)
        cls.env.company.helpdesk_mgmt_ticket_auto_assign = True

    def _base_payload(self, **extra):
        payload = {
            "ticket_number": "SR-TEST-LOC-001",
            "mobile_number": "01700000099",
            "problem_details": "Location id test",
            "ticket_status": self.stage.id,
        }
        payload.update(extra)
        return payload

    def test_create_service_request_rejects_done_stage(self):
        done = self.env.ref("helpdesk_mgmt.helpdesk_ticket_stage_done")
        with self.assertRaises(UserError):
            self.api.create_service_request(
                self._base_payload(
                    ticket_number="SR-TEST-DONE-CREATE",
                    ticket_status=done.id,
                )
            )
        self.assertFalse(
            self.env["helpdesk.ticket"].search(
                [("crm_ticket_number", "=", "SR-TEST-DONE-CREATE")]
            )
        )

    def test_create_service_request_creates_ticket_and_partner(self):
        payload = {
            "id": 1,
            "ticket_number": "SR-TEST-001",
            "customer_name": "Jane Customer",
            "mobile_number": "01700000001",
            "full_address": "House 1, Test Road",
            "problem_details": "Unit test problem",
            "customer_remarks": "Please hurry",
            "priority_level": "high",
            "ticket_status": self.stage.id,
            "service_type": self.category.id,
            "service_status": "pending",
            "status_from_crm": "pending",
            "customer_type": "new",
            "default_service_lead_time": 24,
            "created_at": "2024-06-04 10:00:00",
            "division": "__no_match_division__",
            "district": "__no_match_district__",
            "upozila": "__no_match_upazila__",
            "product_type": "Laptop",
            "model_name": "HP Pavilion",
            "product_serial_number": "SN123456",
        }
        result = self.api.create_service_request(payload)
        self.assertTrue(result["success"])
        self.assertEqual(result["action"], "created")

        ticket = self.env["helpdesk.ticket"].browse(result["ticket_id"])
        self.assertFalse(ticket.user_id)
        self.assertEqual(ticket.crm_ext_id, "1")
        self.assertEqual(ticket.crm_ticket_number, "SR-TEST-001")
        self.assertEqual(ticket.partner_id.mobile, "01700000001")
        self.assertEqual(ticket.partner_id.street, "House 1, Test Road")
        self.assertEqual(ticket.crm_division_name, "__no_match_division__")
        self.assertEqual(ticket.default_service_lead_time, 24)
        self.assertEqual(ticket.crm_status, "pending")
        self.assertEqual(ticket.crm_service_status, "pending")
        self.assertEqual(ticket.customer_type, "new")
        self.assertEqual(ticket.product_type, "Laptop")
        self.assertEqual(ticket.model_name, "HP Pavilion")
        self.assertEqual(ticket.product_serial_number, "SN123456")

    def test_create_service_request_updates_existing_ticket(self):
        payload = {
            "ticket_number": "SR-TEST-002",
            "mobile_number": "01700000002",
            "problem_details": "First version",
            "ticket_status": self.stage.id,
        }
        first = self.api.create_service_request(payload)
        payload["problem_details"] = "Updated version"
        second = self.api.create_service_request(payload)
        self.assertEqual(second["action"], "updated")
        self.assertEqual(first["ticket_id"], second["ticket_id"])
        ticket = self.env["helpdesk.ticket"].browse(second["ticket_id"])
        self.assertEqual(ticket.name, "Updated version")

    def test_create_service_request_accepts_location_ids(self):
        payload = self._base_payload(
            ticket_number="SR-TEST-LOC-IDS",
            mobile_number="01700000098",
            division_id=self.division.id,
            district_id=self.district.id,
            upazila_id=self.thana.id,
        )
        result = self.api.create_service_request(payload)
        ticket = self.env["helpdesk.ticket"].browse(result["ticket_id"])
        self.assertEqual(ticket.division_id, self.division)
        self.assertEqual(ticket.district_id, self.district)
        self.assertEqual(ticket.upazila_id, self.thana)
        self.assertFalse(ticket.crm_division_name)
        self.assertFalse(ticket.crm_district_name)
        self.assertFalse(ticket.crm_upazila_name)
        self.assertEqual(ticket.partner_id.division_id, self.division)
        self.assertEqual(ticket.partner_id.district_id, self.district)
        self.assertEqual(ticket.partner_id.upazila_id, self.thana)

    def test_create_service_request_accepts_upazila_id_only(self):
        payload = self._base_payload(
            ticket_number="SR-TEST-LOC-UPAZILA",
            mobile_number="01700000097",
            upazila_id=self.thana.id,
        )
        result = self.api.create_service_request(payload)
        ticket = self.env["helpdesk.ticket"].browse(result["ticket_id"])
        self.assertEqual(ticket.upazila_id, self.thana)
        self.assertEqual(ticket.district_id, self.district)
        self.assertEqual(ticket.division_id, self.division)
        self.assertEqual(ticket.partner_id.upazila_id, self.thana)
        self.assertEqual(ticket.partner_id.district_id, self.district)
        self.assertEqual(ticket.partner_id.division_id, self.division)

    def test_create_service_request_rejects_invalid_location_id(self):
        with self.assertRaises(UserError):
            self.api.create_service_request(
                self._base_payload(
                    ticket_number="SR-TEST-LOC-BAD",
                    mobile_number="01700000096",
                    division_id=999999,
                )
            )

    def test_create_service_request_rejects_mismatched_location_ids(self):
        other_division = self.env["division"].create(
            {"name": "Other CRM Division", "country_id": self.country.id}
        )
        with self.assertRaises(UserError):
            self.api.create_service_request(
                self._base_payload(
                    ticket_number="SR-TEST-LOC-MISMATCH",
                    mobile_number="01700000095",
                    division_id=other_division.id,
                    district_id=self.district.id,
                )
            )

    def test_get_service_request_returns_location_ids(self):
        payload = self._base_payload(
            ticket_number="SR-TEST-LOC-GET",
            mobile_number="01700000094",
            upazila_id=self.thana.id,
        )
        self.api.create_service_request(payload)
        result = self.api.get_service_request({"ticket_number": "SR-TEST-LOC-GET"})
        self.assertEqual(result["division_id"], self.division.id)
        self.assertEqual(result["district_id"], self.district.id)
        self.assertEqual(result["upazila_id"], self.thana.id)
        self.assertEqual(result["division"], "CRM Location Division")

    def test_get_service_request_returns_category_and_technician_note(self):
        note = "<p>Replaced valve; customer confirmed.</p>"
        payload = {
            "ticket_number": "SR-TEST-CAT-NOTE",
            "mobile_number": "01700000093",
            "problem_details": "Category and note test",
            "ticket_status": self.stage.id,
            "service_type": self.category.id,
        }
        result = self.api.create_service_request(payload)
        ticket = self.env["helpdesk.ticket"].browse(result["ticket_id"])
        ticket.write({"technician_note": note})

        result = self.api.get_service_request({"ticket_number": "SR-TEST-CAT-NOTE"})
        self.assertEqual(result["category_id"], self.category.id)
        self.assertEqual(result["service_type"], self.category.name)
        self.assertEqual(result["technician_note"], note)

    def test_list_service_requests_returns_category_and_technician_note(self):
        note = "<p>List API technician note.</p>"
        created_at = "2024-06-04 10:00:00"
        payload = {
            "ticket_number": "SR-TEST-LIST-CAT",
            "mobile_number": "01700000092",
            "problem_details": "List category test",
            "ticket_status": self.stage.id,
            "service_type": self.category.id,
            "created_at": created_at,
        }
        result = self.api.create_service_request(payload)
        ticket = self.env["helpdesk.ticket"].browse(result["ticket_id"])
        ticket.write({"technician_note": note})

        listed = self.api.list_service_requests(
            {
                "date_from": "2024-06-04",
                "date_to": "2024-06-04",
            }
        )
        row = next(
            item
            for item in listed["tickets"]
            if item["ticket_number"] == "SR-TEST-LIST-CAT"
        )
        self.assertEqual(row["category_id"], self.category.id)
        self.assertEqual(row["service_type"], self.category.name)
        self.assertEqual(row["technician_note"], note)
