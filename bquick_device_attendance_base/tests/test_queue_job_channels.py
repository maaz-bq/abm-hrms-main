# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from unittest.mock import patch

from odoo.addons.queue_job.tests.common import trap_jobs
from odoo.tests import common, tagged


@tagged("post_install", "-at_install")
class TestAttendanceQueueChannel(common.TransactionCase):
    def test_root_attendance_channel_exists(self):
        channel = self.env["queue.job.channel"].search(
            [("complete_name", "=", "root.attendance")], limit=1
        )
        self.assertTrue(channel, "root.attendance channel missing after upgrade")

    def test_map_attendance_enqueues_on_root_attendance(self):
        wizard = self.env["attendance.wizard"].create({})
        with trap_jobs() as trap:
            wizard.with_delay(
                channel="root.attendance",
                description="Map employees to attendance",
            ).cron_map_employees_to_attendance()
        trap.assert_jobs_count(1)
        trap.assert_enqueued_job(
            wizard.cron_map_employees_to_attendance,
            properties={"channel": "root.attendance"},
        )

    def test_cron_download_enqueues_map_on_root_attendance(self):
        wizard_model = self.env["attendance.wizard"]
        empty_devices = self.env["attendance.device"]
        with patch.object(
            type(empty_devices),
            "search",
            return_value=empty_devices,
        ), patch(
            "odoo.addons.bquick_device_attendance_base.wizard.attendance_wizard.time.sleep"
        ), trap_jobs() as trap:
            wizard_model.cron_download_device_attendance()
        jobs = [
            j
            for j in trap.enqueued_jobs
            if j.method_name == "cron_map_employees_to_attendance"
        ]
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].channel, "root.attendance")
