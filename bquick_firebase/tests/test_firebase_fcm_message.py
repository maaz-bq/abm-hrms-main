# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo.tests import common, tagged


@tagged("post_install", "-at_install")
class TestFirebaseFcmMessage(common.TransactionCase):
    def test_data_only_message_omits_notification_block(self):
        firebase = self.env["bquick.firebase.service"]
        message = firebase._build_fcm_v1_message(
            "device-token-abc",
            title="HT00061",
            body="Installation\nDhaka",
            data={
                "event": "helpdesk.ticket.stage_notify",
                "ticket_id": "42",
                "number": "HT00061",
            },
            data_only=True,
        )
        payload = message["message"]
        self.assertNotIn("notification", payload)
        self.assertEqual(payload["android"], {"priority": "high"})
        self.assertEqual(payload["data"]["ticket_id"], "42")
        self.assertEqual(payload["data"]["title"], "HT00061")
        self.assertEqual(payload["data"]["body"], "Installation\nDhaka")

    def test_notification_message_includes_notification_block(self):
        firebase = self.env["bquick.firebase.service"]
        message = firebase._build_fcm_v1_message(
            "device-token-abc",
            title="HT00061",
            body="Installation",
            data={"ticket_id": "42"},
            data_only=False,
        )
        payload = message["message"]
        self.assertEqual(
            payload["notification"],
            {"title": "HT00061", "body": "Installation"},
        )
        self.assertNotIn("android", payload)
        self.assertEqual(payload["data"]["ticket_id"], "42")
