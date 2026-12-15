# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import uuid

from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestFriendCrmTechnicianApi(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.crm_group = cls.env.ref(
            "zi_bondhu_crm_integration.group_friend_crm_integration"
        )
        cls.stage = cls.env["helpdesk.ticket.stage"].search([], limit=1)
        cls.portal_user = cls.env["res.users"].create(
            {
                "name": "Call Center Technicians",
                "login": "callcenter.technicians@example.com",
                "groups_id": [(6, 0, [cls.crm_group.id])],
            }
        )
        cls.technician = cls.env["res.users"].create(
            {
                "name": "Listed Technician",
                "login": "listed.technician@example.com",
                "groups_id": [(6, 0, [cls.env.ref("base.group_portal").id])],
                "is_technician": True,
                "is_approved": True,
                "friend_phone": "01722223333",
            }
        )
        cls.unapproved = cls.env["res.users"].create(
            {
                "name": "Pending Technician",
                "login": "pending.technician@example.com",
                "groups_id": [(6, 0, [cls.env.ref("base.group_portal").id])],
                "is_technician": True,
                "is_approved": False,
                "friend_phone": "01722224444",
            }
        )
        cls.api = cls.env["friend.crm.integration"].with_user(cls.portal_user)

    def setUp(self):
        super().setUp()
        self.crm_ticket_number = f"SR-TECH-{uuid.uuid4().hex[:12]}"
        self.ticket = self.env["helpdesk.ticket"].create(
            {
                "name": "Assign me",
                "description": "<p>/</p>",
                "crm_ticket_number": self.crm_ticket_number,
                "stage_id": self.stage.id,
                "user_id": False,
            }
        )

    def test_list_technicians_includes_approved_only(self):
        result = self.api.list_technicians({})
        user_ids = [row["user_id"] for row in result["technicians"]]
        self.assertIn(self.technician.id, user_ids)
        self.assertNotIn(self.unapproved.id, user_ids)

    def test_list_technicians_search(self):
        result = self.api.list_technicians({"search": "Listed Technician"})
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["technicians"][0]["user_id"], self.technician.id)

    def test_assign_service_request_technician(self):
        result = self.api.assign_service_request_technician(
            {
                "ticket_number": self.crm_ticket_number,
                "technician_id": self.technician.id,
            }
        )
        self.assertTrue(result["success"])
        self.assertEqual(self.ticket.user_id, self.technician)

    def test_assign_service_request_technician_rejects_unapproved(self):
        with self.assertRaises(UserError):
            self.api.assign_service_request_technician(
                {
                    "ticket_number": self.crm_ticket_number,
                    "technician_id": self.unapproved.id,
                }
            )

    def test_remove_service_request_technician(self):
        awaiting = self.env.ref("helpdesk_mgmt.helpdesk_ticket_stage_awaiting")
        assigned = self.env.ref("zi_bondhu_app.helpdesk_ticket_stage_assigned")
        self.api.assign_service_request_technician(
            {
                "ticket_number": self.crm_ticket_number,
                "technician_id": self.technician.id,
            }
        )
        self.assertEqual(self.ticket.user_id, self.technician)
        self.assertEqual(self.ticket.stage_id, assigned)

        result = self.api.remove_service_request_technician(
            {
                "ticket_number": self.crm_ticket_number,
                "removal_note": "Customer requested reschedule.",
            }
        )
        self.assertTrue(result["success"])
        self.assertFalse(self.ticket.user_id)
        self.assertEqual(self.ticket.stage_id, awaiting)
        self.assertEqual(
            result["previous_technician_id"], self.technician.id
        )
        self.assertEqual(result["removal_note"], "Customer requested reschedule.")
        messages = self.ticket.message_ids.filtered(
            lambda message: message.message_type == "comment"
        )
        self.assertTrue(
            any(
                "CRM technician removal" in (message.body or "")
                for message in messages
            )
        )

    def test_remove_service_request_technician_requires_note(self):
        self.api.assign_service_request_technician(
            {
                "ticket_number": self.crm_ticket_number,
                "technician_id": self.technician.id,
            }
        )
        with self.assertRaises(UserError):
            self.api.remove_service_request_technician(
                {"ticket_number": "SR-TECH-001"}
            )

    def test_remove_service_request_technician_requires_assignee(self):
        with self.assertRaises(UserError):
            self.api.remove_service_request_technician(
                {
                    "ticket_number": self.crm_ticket_number,
                    "removal_note": "No one assigned.",
                }
            )
