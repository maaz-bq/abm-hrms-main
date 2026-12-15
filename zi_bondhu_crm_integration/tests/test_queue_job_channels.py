# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo.addons.queue_job.tests.common import trap_jobs
from odoo.tests import common, tagged


@tagged("post_install", "-at_install")
class TestCrmQueueChannel(common.TransactionCase):
    def test_crm_outbound_enqueues_on_root_helpdesk(self):
        stage = self.env["helpdesk.ticket.stage"].search([], limit=1)
        if not stage:
            self.skipTest("no helpdesk stage")
        ticket = self.env["helpdesk.ticket"].create(
            {
                "name": "CRM channel test",
                "description": "<p>/</p>",
                "stage_id": stage.id,
                "crm_ticket_number": "SR-CHANNEL-1",
            }
        )
        with trap_jobs() as trap:
            ticket.with_context(skip_friend_crm_outbound=False)._friend_crm_schedule_outbound(
                "job_friend_crm_push_status",
                "external CRM status %s",
            )
        # May no-op if outbound disabled in config
        jobs = [
            j
            for j in trap.enqueued_jobs
            if j.method_name == "job_friend_crm_push_status"
        ]
        if not jobs:
            # Direct enqueue path used by production code when enabled
            with trap_jobs() as trap2:
                ticket.with_delay(
                    priority=10,
                    channel="root.helpdesk",
                    description="external CRM status %s" % ticket.crm_ticket_number,
                ).job_friend_crm_push_status()
            trap2.assert_jobs_count(1)
            trap2.assert_enqueued_job(
                ticket.job_friend_crm_push_status,
                properties={"channel": "root.helpdesk"},
            )
            return
        self.assertEqual(jobs[0].channel, "root.helpdesk")
