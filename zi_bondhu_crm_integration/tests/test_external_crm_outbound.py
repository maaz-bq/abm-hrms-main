# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import json
from unittest.mock import patch

import requests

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
    EXTERNAL_CRM_PATH_UPDATE_INVOICE,
    EXTERNAL_CRM_PATH_UPDATE_STATUS,
    EXTERNAL_CRM_PATH_UPDATE_TECHNICIAN,
    EXTERNAL_CRM_STATUS_ASSIGNED,
    EXTERNAL_CRM_STATUS_IN_PROGRESS,
    EXTERNAL_CRM_STATUS_PENDING,
)


@tagged("post_install", "-at_install")
class TestExternalCrmOutbound(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.icp = cls.env["ir.config_parameter"].sudo()
        cls.icp.set_param("friend_app.external_crm_outbound_enabled", "True")
        cls.icp.set_param("friend_app.external_crm_base_url", "https://example.com")
        cls.icp.set_param("friend_app.external_crm_authorization", "test-auth")
        cls.icp.set_param("friend_app.external_crm_sync_send", "True")

        cls.partner = cls.env["res.partner"].create(
            {"name": "Outbound Customer", "mobile": "01711112222"}
        )
        cls.technician = cls.env["res.users"].create(
            {
                "name": "Outbound Technician",
                "login": "outbound.tech@example.com",
                "groups_id": [(6, 0, [cls.env.ref("base.group_portal").id])],
                "is_technician": True,
                "is_approved": True,
            }
        )
        cls.awaiting = cls.env.ref("helpdesk_mgmt.helpdesk_ticket_stage_awaiting")
        cls.assigned = cls.env.ref("zi_bondhu_app.helpdesk_ticket_stage_assigned")
        cls.in_progress = cls.env.ref(
            "helpdesk_mgmt.helpdesk_ticket_stage_in_progress"
        )
        cls.ticket = cls.env["helpdesk.ticket"].create(
            {
                "name": "Outbound ticket",
                "description": "<p>Outbound test ticket</p>",
                "partner_id": cls.partner.id,
                "crm_ticket_number": "SR-OUT-001",
                "crm_ext_id": "1001",
            }
        )
        cls.product = cls.env["product.product"].create(
            {"name": "Repair Service", "type": "service", "list_price": 100.0}
        )

    def _mock_post_ok(self, mock_post):
        mock_post.return_value.ok = True
        mock_post.return_value.status_code = 200
        mock_post.return_value.text = json.dumps(
            {
                "success": True,
                "message": "Service status updated successfully",
            }
        )

    def _external_crm_messages(self, record):
        return record.message_ids.filtered(
            lambda message: message.body and "External CRM" in message.body
        )

    def _last_crm_call(self, mock_post):
        calls = crm_outbound_post_calls(mock_post)
        self.assertTrue(calls)
        return calls[-1]

    @patch(
        "odoo.addons.zi_bondhu_crm_integration.models.friend_crm_outbound.requests.post"
    )
    def test_push_status_in_progress_maps_to_external_crm(self, mock_post):
        self._mock_post_ok(mock_post)
        self.ticket.write({"stage_id": self.in_progress.id})
        assert_crm_outbound_call_count(self, mock_post, 1)
        body = json.loads(crm_outbound_post_calls(mock_post)[0].kwargs["data"])
        self.assertEqual(body["status"], EXTERNAL_CRM_STATUS_IN_PROGRESS)

    @patch(
        "odoo.addons.zi_bondhu_crm_integration.models.friend_crm_outbound.requests.post"
    )
    def test_push_status_awaiting_maps_to_pending(self, mock_post):
        self._mock_post_ok(mock_post)
        self.ticket.write({"stage_id": self.awaiting.id})
        body = json.loads(self._last_crm_call(mock_post).kwargs["data"])
        self.assertEqual(body["status"], EXTERNAL_CRM_STATUS_PENDING)

    @patch(
        "odoo.addons.zi_bondhu_crm_integration.models.friend_crm_outbound.requests.post"
    )
    def test_push_status_assigned_stage_maps_to_assigned(self, mock_post):
        self._mock_post_ok(mock_post)
        self.ticket.write({"stage_id": self.assigned.id})
        body = json.loads(self._last_crm_call(mock_post).kwargs["data"])
        self.assertEqual(body["status"], EXTERNAL_CRM_STATUS_ASSIGNED)

    @patch(
        "odoo.addons.zi_bondhu_crm_integration.models.friend_crm_outbound.requests.post"
    )
    def test_push_status_on_stage_change(self, mock_post):
        self._mock_post_ok(mock_post)
        self.ticket.write({"stage_id": self.in_progress.id})
        assert_crm_outbound_call_count(self, mock_post, 1)
        call = self._last_crm_call(mock_post)
        url = call.args[0]
        self.assertTrue(url.endswith(EXTERNAL_CRM_PATH_UPDATE_STATUS))
        body = json.loads(call.kwargs["data"])
        self.assertEqual(body["ticket_number"], "SR-OUT-001")
        self.assertEqual(call.kwargs["headers"]["Authorization"], "test-auth")
        messages = self._external_crm_messages(self.ticket)
        self.assertTrue(messages)
        self.assertIn("Success", messages[0].body)
        self.assertIn("Service status updated successfully", messages[0].body)

    @patch(
        "odoo.addons.zi_bondhu_crm_integration.models.friend_crm_outbound.requests.post"
    )
    def test_push_status_logs_error_chatter(self, mock_post):
        mock_post.return_value.ok = False
        mock_post.return_value.status_code = 422
        mock_post.return_value.text = json.dumps(
            {
                "success": False,
                "message": "Validation failed",
                "errors": {
                    "ticket_number": ["The selected ticket number is invalid."]
                },
            }
        )
        self.ticket.write({"stage_id": self.in_progress.id})
        messages = self._external_crm_messages(self.ticket)
        self.assertTrue(messages)
        self.assertIn("Failed", messages[0].body)
        self.assertIn("Validation failed", messages[0].body)
        self.assertIn("The selected ticket number is invalid.", messages[0].body)

    @patch(
        "odoo.addons.zi_bondhu_crm_integration.models.friend_crm_outbound.requests.post"
    )
    def test_unmapped_stage_does_not_push(self, mock_post):
        self._mock_post_ok(mock_post)
        new_stage = self.env.ref("helpdesk_mgmt.helpdesk_ticket_stage_new")
        self.ticket.write({"stage_id": new_stage.id})
        assert_no_crm_outbound(self, mock_post)

    @patch(
        "odoo.addons.zi_bondhu_crm_integration.models.friend_crm_outbound.requests.post"
    )
    def test_push_technician_on_assignment(self, mock_post):
        self._mock_post_ok(mock_post)
        self.ticket.write({"user_id": self.technician.id})
        assert_crm_outbound_call_count(self, mock_post, 1)
        call = self._last_crm_call(mock_post)
        url = call.args[0]
        self.assertTrue(url.endswith(EXTERNAL_CRM_PATH_UPDATE_TECHNICIAN))
        body = json.loads(call.kwargs["data"])
        self.assertEqual(body["technician_id"], str(self.technician.id))

    @patch(
        "odoo.addons.zi_bondhu_crm_integration.models.friend_crm_outbound.requests.post"
    )
    def test_push_technician_unassign_sends_null(self, mock_post):
        self._mock_post_ok(mock_post)
        self.ticket.write({"user_id": self.technician.id})
        mock_post.reset_mock()
        self.ticket.write({"user_id": False})
        assert_crm_outbound_call_count(self, mock_post, 1)
        call = self._last_crm_call(mock_post)
        url = call.args[0]
        self.assertTrue(url.endswith(EXTERNAL_CRM_PATH_UPDATE_TECHNICIAN))
        body = json.loads(call.kwargs["data"])
        self.assertIsNone(body["technician_id"])

    @patch(
        "odoo.addons.zi_bondhu_crm_integration.models.friend_crm_outbound.requests.post"
    )
    def test_push_barcode_on_serial_change(self, mock_post):
        self._mock_post_ok(mock_post)
        self.ticket.write({"product_serial_number": "8901234567890"})
        assert_crm_outbound_call_count(self, mock_post, 1)
        call = self._last_crm_call(mock_post)
        url = call.args[0]
        self.assertTrue(url.endswith(EXTERNAL_CRM_PATH_UPDATE_BARCODE))
        body = json.loads(call.kwargs["data"])
        barcode_info = json.loads(body["product_barcode_info"])
        self.assertEqual(barcode_info["barcode"], "8901234567890")

    @patch(
        "odoo.addons.zi_bondhu_crm_integration.models.friend_crm_outbound.requests.post"
    )
    def test_push_invoice_on_service_order_create(self, mock_post):
        self._mock_post_ok(mock_post)
        charge = self.env["friend.service.order"].create(
            {
                "payer_type": "customer",
                "ticket_id": self.ticket.id,
                "partner_id": self.partner.id,
                "technician_id": self.technician.id,
                "company_id": self.env.company.id,
                "line_ids": [
                    (
                        0,
                        0,
                        {
                            "product_id": self.product.id,
                            "quantity": 1.0,
                            "price_unit": 100.0,
                            "line_type": "paid_spare_part",
                        },
                    )
                ],
            }
        )
        assert_crm_outbound_call_count(self, mock_post, 1)
        call = self._last_crm_call(mock_post)
        url = call.args[0]
        self.assertTrue(url.endswith(EXTERNAL_CRM_PATH_UPDATE_INVOICE))
        body = json.loads(call.kwargs["data"])
        details = json.loads(body["details"])
        self.assertEqual(details["invoice_number"], charge.name)
        self.assertEqual(details["payer_type"], "customer")
        self.assertIn("Repair Service", details["invoice_items"])
        ticket_messages = self._external_crm_messages(self.ticket)
        charge_messages = self._external_crm_messages(charge)
        self.assertTrue(ticket_messages)
        self.assertTrue(charge_messages)
        self.assertIn("Success", ticket_messages[0].body)
        self.assertIn("Success", charge_messages[0].body)

    @patch(
        "odoo.addons.zi_bondhu_crm_integration.models.friend_crm_outbound.requests.post"
    )
    def test_inbound_assign_skips_outbound(self, mock_post):
        self._mock_post_ok(mock_post)
        crm_group = self.env.ref(
            "zi_bondhu_crm_integration.group_friend_crm_integration"
        )
        crm_user = self.env["res.users"].create(
            {
                "name": "CRM Skip User",
                "login": "crm.skip@example.com",
                "groups_id": [(6, 0, [crm_group.id])],
            }
        )
        api = self.env["friend.crm.integration"].with_user(crm_user)
        api.assign_service_request_technician(
            {
                "ticket_number": "SR-OUT-001",
                "technician_id": self.technician.id,
            }
        )
        assert_no_crm_outbound(self, mock_post)

    @patch(
        "odoo.addons.zi_bondhu_crm_integration.models.friend_crm_outbound.requests.post"
    )
    def test_chatter_connection_error_is_user_friendly(self, mock_post):
        mock_post.side_effect = requests.exceptions.SSLError(
            "[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed"
        )
        self.ticket.write({"product_serial_number": "8901234567890"})
        messages = self._external_crm_messages(self.ticket)
        self.assertTrue(messages)
        body = messages[0].body
        self.assertIn("Failed", body)
        self.assertIn("SSL certificate verification failed", body)
        self.assertNotIn("HTTPSConnectionPool", body)
        self.assertNotIn("greendot.ihelpbd.com", body)

    @patch(
        "odoo.addons.zi_bondhu_crm_integration.models.friend_crm_outbound.requests.post"
    )
    def test_outbound_without_crm_ext_id_when_ticket_number_set(self, mock_post):
        self._mock_post_ok(mock_post)
        ticket = self.env["helpdesk.ticket"].create(
            {
                "name": "No CRM ext id",
                "description": "<p>No ext id ticket</p>",
                "partner_id": self.partner.id,
                "crm_ticket_number": "SR-NO-EXT",
            }
        )
        ticket.write({"stage_id": self.in_progress.id})
        assert_crm_outbound_call_count(self, mock_post, 1)
        body = json.loads(self._last_crm_call(mock_post).kwargs["data"])
        self.assertEqual(body["ticket_number"], "SR-NO-EXT")

    @patch(
        "odoo.addons.zi_bondhu_crm_integration.models.friend_crm_outbound.requests.post"
    )
    def test_skip_outbound_without_crm_ticket_number(self, mock_post):
        self._mock_post_ok(mock_post)
        ticket = self.env["helpdesk.ticket"].create(
            {
                "name": "No CRM ticket number",
                "description": "<p>No ticket number</p>",
                "partner_id": self.partner.id,
                "crm_ext_id": "1001",
            }
        )
        ticket.write({"stage_id": self.in_progress.id})
        assert_no_crm_outbound(self, mock_post)
        self.assertFalse(self._external_crm_messages(ticket))
