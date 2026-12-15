# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestFriendCrmServiceRequestStageApi(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.crm_group = cls.env.ref(
            "zi_bondhu_crm_integration.group_friend_crm_integration"
        )
        cls.stage_new = cls.env.ref("helpdesk_mgmt.helpdesk_ticket_stage_new")
        cls.stage_awaiting = cls.env.ref(
            "helpdesk_mgmt.helpdesk_ticket_stage_awaiting"
        )
        cls.stage_done = cls.env.ref("helpdesk_mgmt.helpdesk_ticket_stage_done")
        cls.stage_cancelled = cls.env.ref(
            "helpdesk_mgmt.helpdesk_ticket_stage_cancelled"
        )
        cls.stage_review = cls.env.ref(
            "zi_bondhu_app.helpdesk_ticket_stage_review"
        )
        cls.portal_user = cls.env["res.users"].create(
            {
                "name": "Call Center Stage",
                "login": "callcenter.stage@example.com",
                "groups_id": [(6, 0, [cls.crm_group.id])],
            }
        )
        cls.api = cls.env["friend.crm.integration"].with_user(cls.portal_user)
        cls.ticket = cls.env["helpdesk.ticket"].create(
            {
                "name": "Awaiting stage test",
                "description": "<p>/</p>",
                "crm_ticket_number": "SR-AWAIT-001",
                "stage_id": cls.stage_new.id,
            }
        )

    def test_set_service_request_awaiting(self):
        result = self.api.set_service_request_awaiting(
            {"ticket_number": "SR-AWAIT-001"}
        )
        self.assertTrue(result["success"])
        self.assertEqual(self.ticket.stage_id, self.stage_awaiting)
        self.assertEqual(result["ticket_status"], "Awaiting")
        self.assertEqual(result["previous_stage"], "New")
        self.assertEqual(result["stage_id"], self.stage_awaiting.id)

    def test_set_service_request_awaiting_requires_ticket_number(self):
        with self.assertRaises(UserError):
            self.api.set_service_request_awaiting({})

    def test_set_service_request_awaiting_ticket_not_found(self):
        with self.assertRaises(UserError):
            self.api.set_service_request_awaiting(
                {"ticket_number": "SR-DOES-NOT-EXIST"}
            )

    def test_set_service_request_done(self):
        self.ticket.write({"stage_id": self.stage_awaiting.id})
        result = self.api.set_service_request_done(
            {"ticket_number": "SR-AWAIT-001"}
        )
        self.assertTrue(result["success"])
        self.assertEqual(self.ticket.stage_id, self.stage_done)
        self.assertEqual(result["ticket_status"], "Done")
        self.assertEqual(result["previous_stage"], "Awaiting")
        self.assertEqual(result["stage_id"], self.stage_done.id)

    def test_set_service_request_done_requires_ticket_number(self):
        with self.assertRaises(UserError):
            self.api.set_service_request_done({})

    def test_set_service_request_done_ticket_not_found(self):
        with self.assertRaises(UserError):
            self.api.set_service_request_done(
                {"ticket_number": "SR-DOES-NOT-EXIST"}
            )

    def test_set_service_request_cancelled(self):
        self.ticket.write({"stage_id": self.stage_awaiting.id})
        result = self.api.set_service_request_cancelled(
            {
                "ticket_number": "SR-AWAIT-001",
                "cancellation_note": "Customer withdrew the request.",
            }
        )
        self.assertTrue(result["success"])
        self.assertEqual(self.ticket.stage_id, self.stage_cancelled)
        self.assertEqual(result["ticket_status"], "Cancelled")
        self.assertEqual(result["previous_stage"], "Awaiting")
        self.assertEqual(result["stage_id"], self.stage_cancelled.id)
        self.assertEqual(
            result["cancellation_note"], "Customer withdrew the request."
        )
        note_messages = self.ticket.message_ids.filtered(
            lambda m: m.subtype_id == self.env.ref("mail.mt_note")
        )
        self.assertTrue(note_messages)
        self.assertIn(
            "Customer withdrew the request.",
            note_messages[0].body,
        )
        self.assertIn("<strong>CRM cancellation:</strong>", note_messages[0].body)
        self.assertNotIn("&lt;p&gt;", note_messages[0].body)

    def test_set_service_request_cancelled_accepts_note_alias(self):
        self.api.set_service_request_cancelled(
            {
                "ticket_number": "SR-AWAIT-001",
                "note": "Duplicate cancelled via note alias.",
            }
        )
        self.assertEqual(self.ticket.stage_id, self.stage_cancelled)

    def test_set_service_request_cancelled_requires_cancellation_note(self):
        with self.assertRaises(UserError):
            self.api.set_service_request_cancelled(
                {"ticket_number": "SR-AWAIT-001"}
            )

    def test_set_service_request_cancelled_requires_ticket_number(self):
        with self.assertRaises(UserError):
            self.api.set_service_request_cancelled(
                {"cancellation_note": "Missing ticket reference."}
            )

    def test_set_service_request_cancelled_ticket_not_found(self):
        with self.assertRaises(UserError):
            self.api.set_service_request_cancelled(
                {
                    "ticket_number": "SR-DOES-NOT-EXIST",
                    "cancellation_note": "Should fail.",
                }
            )

    def test_set_service_request_review(self):
        self.ticket.write({"stage_id": self.stage_awaiting.id})
        result = self.api.set_service_request_review(
            {
                "ticket_number": "SR-AWAIT-001",
                "message": "Supervisor requested review.",
            }
        )
        self.assertTrue(result["success"])
        self.assertEqual(self.ticket.stage_id, self.stage_review)
        self.assertEqual(result["ticket_status"], "Review")
        self.assertEqual(result["previous_stage"], "Awaiting")
        self.assertEqual(result["stage_id"], self.stage_review.id)
        self.assertEqual(result["message"], "Supervisor requested review.")
        note_messages = self.ticket.message_ids.filtered(
            lambda m: m.subtype_id == self.env.ref("mail.mt_note")
        )
        self.assertTrue(note_messages)
        self.assertIn("Supervisor requested review.", note_messages[0].body)

    def test_set_service_request_review_without_message(self):
        result = self.api.set_service_request_review(
            {"ticket_number": "SR-AWAIT-001"}
        )
        self.assertTrue(result["success"])
        self.assertEqual(self.ticket.stage_id, self.stage_review)
        self.assertNotIn("message", result)

    def test_set_service_request_review_requires_ticket_number(self):
        with self.assertRaises(UserError):
            self.api.set_service_request_review({})
