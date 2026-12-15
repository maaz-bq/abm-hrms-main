# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from unittest.mock import patch

from odoo.addons.queue_job.tests.common import trap_jobs
from odoo.tests import common, tagged


@tagged("post_install", "-at_install")
class TestHelpdeskFcmQueueChannel(common.TransactionCase):
    def test_root_helpdesk_channel_exists(self):
        channel = self.env["queue.job.channel"].search(
            [("complete_name", "=", "root.helpdesk")], limit=1
        )
        self.assertTrue(channel, "root.helpdesk channel missing after upgrade")

    def test_fcm_schedule_enqueues_on_root_helpdesk(self):
        stage = self.env.ref(
            "helpdesk_mgmt.helpdesk_ticket_stage_awaiting", raise_if_not_found=False
        )
        if not stage:
            self.skipTest("awaiting stage missing")

        icp = self.env["ir.config_parameter"].sudo()
        icp.set_param("helpdesk_fcm.enabled", "True")
        icp.set_param("helpdesk_fcm.sync_send", "False")

        ticket = self.env["helpdesk.ticket"].create(
            {
                "name": "FCM channel test",
                "description": "<p>/</p>",
                "stage_id": stage.id,
            }
        )
        with patch.object(
            type(self.env["bquick.firebase.service"]),
            "is_enabled",
            return_value=True,
        ):
            with trap_jobs() as trap:
                ticket._schedule_fcm_stage_push()
        jobs = [
            j
            for j in trap.enqueued_jobs
            if j.method_name == "job_send_fcm_awaiting_push"
        ]
        self.assertEqual(len(jobs), 1, "expected one FCM queue job")
        self.assertEqual(jobs[0].channel, "root.helpdesk")
