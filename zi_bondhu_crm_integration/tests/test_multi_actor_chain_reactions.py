# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import json
from unittest.mock import patch

from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.zi_bondhu_crm_integration.tests.common import (
    assert_crm_outbound_call_count,
    assert_crm_outbound_paths,
    assert_no_crm_outbound,
    crm_outbound_post_calls,
)
from odoo.addons.zi_bondhu_app.friend_constants import (
    EXTERNAL_CRM_PATH_UPDATE_BARCODE,
    EXTERNAL_CRM_PATH_UPDATE_STATUS,
    EXTERNAL_CRM_PATH_UPDATE_TECHNICIAN,
    EXTERNAL_CRM_STATUS_COMPLETED,
    EXTERNAL_CRM_STATUS_IN_PROGRESS,
)
from odoo.addons.zi_bondhu_app.friend_helpdesk_api import (
    close_friend_ticket,
    update_friend_ticket_product_serial_number,
)


@tagged("post_install", "-at_install")
class TestMultiActorChainReactions(TransactionCase):
    """Simulate ZI Bondhu, CRM inbound, and internal Odoo actor interactions."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.icp = cls.env["ir.config_parameter"].sudo()
        cls.icp.set_param("friend_app.external_crm_outbound_enabled", "True")
        cls.icp.set_param("friend_app.external_crm_base_url", "https://example.com")
        cls.icp.set_param("friend_app.external_crm_authorization", "test-auth")
        cls.icp.set_param("friend_app.external_crm_sync_send", "True")

        cls.crm_group = cls.env.ref(
            "zi_bondhu_crm_integration.group_friend_crm_integration"
        )
        cls.helpdesk_group = cls.env.ref(
            "zi_bondhu_app.group_friend_helpdesk_technician"
        )
        cls.crm_user_a = cls.env["res.users"].create(
            {
                "name": "CRM Actor A",
                "login": "crm.actor.a@example.com",
                "groups_id": [(6, 0, [cls.crm_group.id])],
            }
        )
        cls.crm_user_b = cls.env["res.users"].create(
            {
                "name": "CRM Actor B",
                "login": "crm.actor.b@example.com",
                "groups_id": [(6, 0, [cls.crm_group.id])],
            }
        )
        cls.technician = cls.env["res.users"].create(
            {
                "name": "Field Technician",
                "login": "field.tech@example.com",
                "password": "field-tech-pass",
                "groups_id": [
                    (
                        6,
                        0,
                        [
                            cls.env.ref("base.group_portal").id,
                            cls.helpdesk_group.id,
                        ],
                    )
                ],
                "is_technician": True,
                "is_approved": True,
            }
        )
        cls.partner = cls.env["res.partner"].create(
            {"name": "Chain Customer", "mobile": "01790001111"}
        )
        cls.awaiting = cls.env.ref("helpdesk_mgmt.helpdesk_ticket_stage_awaiting")
        cls.assigned = cls.env.ref("zi_bondhu_app.helpdesk_ticket_stage_assigned")
        cls.in_progress = cls.env.ref(
            "helpdesk_mgmt.helpdesk_ticket_stage_in_progress"
        )
        cls.done = cls.env.ref("helpdesk_mgmt.helpdesk_ticket_stage_done")

    def _crm_api(self, user):
        return self.env["friend.crm.integration"].with_user(user)

    def _mock_post_ok(self, mock_post):
        mock_post.return_value.ok = True
        mock_post.return_value.status_code = 200
        mock_post.return_value.text = json.dumps({"success": True, "message": "ok"})

    def _outbound_paths(self, mock_post):
        return [
            call.args[0].split("/")[-1] for call in crm_outbound_post_calls(mock_post)
        ]

    def _create_crm_ticket(self, ticket_number="SR-CHAIN-001", crm_user=None):
        crm_user = crm_user or self.crm_user_a
        result = self._crm_api(crm_user).create_service_request(
            {
                "id": 9001,
                "ticket_number": ticket_number,
                "mobile_number": "01790001111",
                "problem_details": "Chain reaction test",
                "ticket_status": self.awaiting.id,
            }
        )
        return self.env["helpdesk.ticket"].browse(result["ticket_id"])

    @patch(
        "odoo.addons.zi_bondhu_crm_integration.models.friend_crm_outbound.requests.post"
    )
    def test_crm_inbound_create_and_update_skips_outbound_loop(self, mock_post):
        self._mock_post_ok(mock_post)
        ticket = self._create_crm_ticket()
        assert_no_crm_outbound(self, mock_post)
        self._crm_api(self.crm_user_a).create_service_request(
            {
                "ticket_number": "SR-CHAIN-001",
                "mobile_number": "01790001111",
                "problem_details": "Updated from CRM",
                "ticket_status": self.assigned.id,
            }
        )
        assert_no_crm_outbound(self, mock_post)
        self.assertEqual(ticket.stage_id, self.assigned)

    @patch(
        "odoo.addons.zi_bondhu_crm_integration.models.friend_crm_outbound.requests.post"
    )
    def test_crm_assign_skips_outbound_but_sets_assigned_stage(self, mock_post):
        self._mock_post_ok(mock_post)
        ticket = self._create_crm_ticket()
        ticket.write({"user_id": False, "stage_id": self.awaiting.id})
        self._crm_api(self.crm_user_a).assign_service_request_technician(
            {
                "ticket_number": "SR-CHAIN-001",
                "technician_id": self.technician.id,
            }
        )
        assert_no_crm_outbound(self, mock_post)
        self.assertEqual(ticket.user_id, self.technician)
        self.assertEqual(ticket.stage_id, self.assigned)

    @patch(
        "odoo.addons.zi_bondhu_crm_integration.models.friend_crm_outbound.requests.post"
    )
    def test_crm_set_awaiting_skips_outbound(self, mock_post):
        self._mock_post_ok(mock_post)
        ticket = self._create_crm_ticket()
        ticket.write({"user_id": self.technician.id, "stage_id": self.assigned.id})
        mock_post.reset_mock()
        self._crm_api(self.crm_user_a).set_service_request_awaiting(
            {"ticket_number": "SR-CHAIN-001"}
        )
        assert_no_crm_outbound(self, mock_post)
        self.assertEqual(ticket.stage_id, self.awaiting)

    @patch(
        "odoo.addons.zi_bondhu_crm_integration.models.friend_crm_outbound.requests.post"
    )
    def test_internal_assign_pushes_technician_only_not_status(self, mock_post):
        """Stage auto-changes via user_id hook but status outbound needs stage_id in vals."""
        self._mock_post_ok(mock_post)
        ticket = self._create_crm_ticket()
        ticket.with_user(self.env.ref("base.user_admin")).write(
            {"user_id": self.technician.id}
        )
        self.assertEqual(ticket.stage_id, self.assigned)
        assert_crm_outbound_call_count(self, mock_post, 1)
        assert_crm_outbound_paths(self, mock_post, ["update-technician"])

    @patch(
        "odoo.addons.zi_bondhu_crm_integration.models.friend_crm_outbound.requests.post"
    )
    def test_internal_unassign_pushes_technician_null_only_not_status(self, mock_post):
        self._mock_post_ok(mock_post)
        ticket = self._create_crm_ticket()
        admin = self.env.ref("base.user_admin")
        ticket.with_user(admin).write({"user_id": self.technician.id})
        mock_post.reset_mock()
        ticket.with_user(admin).write({"user_id": False})
        self.assertEqual(ticket.stage_id, self.awaiting)
        assert_crm_outbound_call_count(self, mock_post, 1)
        body = json.loads(crm_outbound_post_calls(mock_post)[0].kwargs["data"])
        self.assertIsNone(body["technician_id"])
        assert_crm_outbound_paths(self, mock_post, ["update-technician"])

    @patch(
        "odoo.addons.zi_bondhu_crm_integration.models.friend_crm_outbound.requests.post"
    )
    def test_friend_serial_pushes_barcode_and_status(self, mock_post):
        self._mock_post_ok(mock_post)
        ticket = self._create_crm_ticket()
        ticket.write({"user_id": self.technician.id})
        mock_post.reset_mock()
        env = self.env(user=self.technician)
        update_friend_ticket_product_serial_number(env, ticket.id, "SN-CHAIN-999")
        self.assertEqual(ticket.stage_id, self.in_progress)
        assert_crm_outbound_call_count(self, mock_post, 2)
        paths = self._outbound_paths(mock_post)
        self.assertIn("update-barcode", paths)
        self.assertIn("update-status", paths)
        status_body = json.loads(
            crm_outbound_post_calls(mock_post)[paths.index("update-status")].kwargs[
                "data"
            ]
        )
        self.assertEqual(status_body["status"], EXTERNAL_CRM_STATUS_IN_PROGRESS)

    @patch(
        "odoo.addons.zi_bondhu_crm_integration.models.friend_crm_outbound.requests.post"
    )
    def test_friend_close_pushes_status_completed(self, mock_post):
        self._mock_post_ok(mock_post)
        ticket = self._create_crm_ticket()
        ticket.write({"user_id": self.technician.id, "stage_id": self.in_progress.id})
        mock_post.reset_mock()
        env = self.env(user=self.technician)
        close_friend_ticket(env, ticket.id)
        self.assertEqual(ticket.stage_id, self.done)
        assert_crm_outbound_call_count(self, mock_post, 1)
        body = json.loads(crm_outbound_post_calls(mock_post)[0].kwargs["data"])
        self.assertEqual(body["status"], EXTERNAL_CRM_STATUS_COMPLETED)

    @patch(
        "odoo.addons.zi_bondhu_crm_integration.models.friend_crm_outbound.requests.post"
    )
    def test_crm_inbound_update_can_regress_stage_without_outbound(self, mock_post):
        """Friend moves ticket forward; CRM sync can move it back silently."""
        self._mock_post_ok(mock_post)
        ticket = self._create_crm_ticket()
        ticket.write({"user_id": self.technician.id, "stage_id": self.in_progress.id})
        mock_post.reset_mock()
        self._crm_api(self.crm_user_a).create_service_request(
            {
                "ticket_number": "SR-CHAIN-001",
                "mobile_number": "01790001111",
                "problem_details": "CRM thinks still awaiting",
                "ticket_status": self.awaiting.id,
            }
        )
        assert_no_crm_outbound(self, mock_post)
        self.assertEqual(ticket.stage_id, self.awaiting)

    def test_different_crm_portal_users_create_duplicate_ticket_numbers(self):
        first = self._crm_api(self.crm_user_a).create_service_request(
            {
                "ticket_number": "SR-DUP-001",
                "mobile_number": "01790002222",
                "problem_details": "From CRM user A",
            }
        )
        second = self._crm_api(self.crm_user_b).create_service_request(
            {
                "ticket_number": "SR-DUP-001",
                "mobile_number": "01790002222",
                "problem_details": "From CRM user B",
            }
        )
        self.assertEqual(first["action"], "created")
        self.assertEqual(second["action"], "created")
        self.assertNotEqual(first["ticket_id"], second["ticket_id"])
