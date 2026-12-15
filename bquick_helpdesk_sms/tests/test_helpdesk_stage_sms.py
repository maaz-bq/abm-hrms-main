# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestHelpdeskStageSms(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        friend_app = cls.env["ir.module.module"].search(
            [("name", "=", "zi_bondhu_app")], limit=1
        )
        if friend_app.state != "installed":
            cls.skipTest("zi_bondhu_app is required for indirect stage SMS tests")
        cls.env = cls.env(
            context=dict(cls.env.context, default_description="SMS test ticket")
        )

        cls.partner = cls.env["res.partner"].create(
            {
                "name": "SMS Contact",
                "mobile": "01711112222",
            }
        )
        cls.technician = cls.env["res.users"].create(
            {
                "name": "SMS Technician",
                "login": "sms.technician@example.com",
                "password": "sms-tech-pass",
                "groups_id": [(6, 0, [cls.env.ref("base.group_portal").id])],
                "is_technician": True,
                "is_approved": True,
            }
        )
        cls.stage_awaiting = cls.env.ref(
            "helpdesk_mgmt.helpdesk_ticket_stage_awaiting"
        )
        cls.stage_assigned = cls.env.ref(
            "zi_bondhu_app.helpdesk_ticket_stage_assigned"
        )
        cls.sms_template = cls.env["sms.template"].create(
            {
                "name": "Assigned Stage SMS Test",
                "model_id": cls.env.ref("helpdesk_mgmt.model_helpdesk_ticket").id,
                "body": "Ticket {{ object.number }} assigned.",
            }
        )
        cls.stage_assigned.write(
            {
                "send_sms": True,
                "sms_template_id": cls.sms_template.id,
                "send_sms_contact": True,
            }
        )
        cls.stage_payment = cls.env.ref(
            "zi_bondhu_app.helpdesk_ticket_stage_payment_requested"
        )
        cls.stage_payment.write(
            {
                "send_sms": True,
                "sms_template_id": cls.sms_template.id,
                "send_sms_contact": True,
                "send_sms_assigned_user": False,
                "is_payment_requested_stage": True,
            }
        )

    def _sms_message_count(self, ticket):
        return self.env["mail.message"].search_count(
            [
                ("model", "=", "helpdesk.ticket"),
                ("res_id", "=", ticket.id),
                ("message_type", "=", "sms"),
            ]
        )

    def test_sms_on_indirect_stage_change_via_user_id(self):
        ticket = self.env["helpdesk.ticket"].create(
            {
                "name": "Indirect stage SMS",
                "partner_id": self.partner.id,
                "stage_id": self.stage_awaiting.id,
            }
        )
        before = self._sms_message_count(ticket)
        ticket.sudo().with_context(
            mail_auto_subscribe_no_notify=True,
            skip_friend_crm_outbound=True,
        ).write({"user_id": self.technician.id})
        self.assertEqual(ticket.stage_id, self.stage_assigned)
        self.assertGreater(self._sms_message_count(ticket), before)

    def test_sms_on_explicit_stage_change(self):
        ticket = self.env["helpdesk.ticket"].create(
            {
                "name": "Explicit stage SMS",
                "partner_id": self.partner.id,
                "stage_id": self.stage_awaiting.id,
            }
        )
        before = self._sms_message_count(ticket)
        ticket.sudo().with_context(
            mail_auto_subscribe_no_notify=True,
            skip_friend_crm_outbound=True,
        ).write({"stage_id": self.stage_assigned.id})
        self.assertGreater(self._sms_message_count(ticket), before)

    def test_sms_on_assign_to_me_as_portal_technician(self):
        """assign_to_me via JSON-RPC runs as portal user — SMS must still queue."""
        helpdesk_group = self.env.ref(
            "zi_bondhu_app.group_friend_helpdesk_technician"
        )
        technician = self.env["res.users"].create(
            {
                "name": "Assign To Me SMS Tech",
                "login": "assign.to.me.sms@example.com",
                "password": "assign-to-me-sms",
                "groups_id": [
                    (
                        6,
                        0,
                        [
                            self.env.ref("base.group_portal").id,
                            helpdesk_group.id,
                        ],
                    )
                ],
                "is_technician": True,
                "is_approved": True,
            }
        )
        ticket = self.env["helpdesk.ticket"].create(
            {
                "name": "assign_to_me SMS",
                "user_id": False,
                "partner_id": self.partner.id,
                "stage_id": self.stage_awaiting.id,
            }
        )
        before = self._sms_message_count(ticket)
        ticket.with_user(technician).with_context(
            skip_friend_crm_outbound=True,
        ).assign_to_me()
        self.assertEqual(ticket.user_id, technician)
        self.assertEqual(ticket.stage_id, self.stage_assigned)
        self.assertGreater(self._sms_message_count(ticket), before)

    def test_sms_uses_contact_person_number_when_partner_has_no_mobile(self):
        self.stage_assigned.write({"send_sms_assigned_user": False})
        partner = self.env["res.partner"].create(
            {"name": "No Mobile Contact", "mobile": False, "phone": False}
        )
        ticket = self.env["helpdesk.ticket"].create(
            {
                "name": "Contact number SMS",
                "partner_id": partner.id,
                "contact_person_number": "01733334444",
                "stage_id": self.stage_awaiting.id,
            }
        )
        before = self._sms_message_count(ticket)
        ticket.sudo().with_context(
            mail_auto_subscribe_no_notify=True,
            skip_friend_crm_outbound=True,
        ).write({"stage_id": self.stage_assigned.id})
        self.assertGreater(self._sms_message_count(ticket), before)

    def _move_to(self, ticket, stage):
        ticket.sudo().with_context(
            mail_auto_subscribe_no_notify=True,
            skip_friend_crm_outbound=True,
        ).write({"stage_id": stage.id})

    def _move_to_assigned(self, ticket):
        self._move_to(ticket, self.stage_assigned)

    def _contact_ticket(self, name, **vals):
        return self.env["helpdesk.ticket"].create(
            dict(
                name=name,
                partner_id=self.partner.id,
                stage_id=self.stage_awaiting.id,
                **vals,
            )
        )

    def _skip_notes(self, ticket):
        return ticket.message_ids.filtered(
            lambda m: "Helpdesk SMS to contact skipped" in (m.body or "")
        )

    def _sms_partners(self, ticket):
        return self.env["mail.notification"].search(
            [
                ("notification_type", "=", "sms"),
                ("mail_message_id.model", "=", "helpdesk.ticket"),
                ("mail_message_id.res_id", "=", ticket.id),
            ]
        ).res_partner_id

    def test_send_payment_sms_defaults_on(self):
        ticket = self.env["helpdesk.ticket"].create({"name": "Default toggle"})
        self.assertTrue(ticket.send_payment_sms)

    def test_payment_off_skips_contact_and_logs_note(self):
        ticket = self._contact_ticket("Payment SMS disabled", send_payment_sms=False)
        before = self._sms_message_count(ticket)
        self._move_to(ticket, self.stage_payment)
        self.assertEqual(self._sms_message_count(ticket), before)
        notes = self._skip_notes(ticket)
        self.assertTrue(notes)
        self.assertIn("Send Payment SMS", notes[0].body)
        self.assertIn(self.stage_payment.name, notes[0].body)
        self.assertFalse(
            ticket.message_ids.filtered(
                lambda m: "no recipient phone number found" in (m.body or "")
            )
        )

    def test_payment_on_sends_contact_sms(self):
        ticket = self._contact_ticket("Payment SMS enabled")
        self._move_to(ticket, self.stage_payment)
        self.assertIn(self.partner, self._sms_partners(ticket))
        self.assertFalse(self._skip_notes(ticket))

    def test_payment_off_does_not_affect_assigned(self):
        self.stage_assigned.write({"send_sms_assigned_user": False})
        ticket = self._contact_ticket("Only payment disabled", send_payment_sms=False)
        self._move_to_assigned(ticket)
        self.assertIn(self.partner, self._sms_partners(ticket))
        self.assertFalse(self._skip_notes(ticket))

    def test_unflagged_stage_ignores_switch(self):
        stage = self.env["helpdesk.ticket.stage"].create(
            {
                "name": "Unflagged SMS Stage",
                "send_sms": True,
                "sms_template_id": self.sms_template.id,
                "send_sms_contact": True,
            }
        )
        ticket = self._contact_ticket("Switch off, unflagged stage", send_payment_sms=False)
        self._move_to(ticket, stage)
        self.assertIn(self.partner, self._sms_partners(ticket))

    def test_stage_flag_is_unique(self):
        with self.assertRaises(ValidationError):
            self.env["helpdesk.ticket.stage"].create(
                {"name": "Second Payment", "is_payment_requested_stage": True}
            )

    def test_archived_stage_does_not_block_flag(self):
        self.stage_payment.write({"is_payment_requested_stage": False})
        old = self.env["helpdesk.ticket.stage"].create(
            {"name": "Old Payment", "is_payment_requested_stage": True}
        )
        old.active = False
        new = self.env["helpdesk.ticket.stage"].create(
            {"name": "New Payment", "is_payment_requested_stage": True}
        )
        self.assertTrue(new.is_payment_requested_stage)

    def test_payment_off_still_sends_to_assigned_user(self):
        user = self.env["res.users"].create(
            {
                "name": "SMS Assignee",
                "login": "sms.assignee@example.com",
                "groups_id": [(6, 0, [self.env.ref("base.group_user").id])],
            }
        )
        user.partner_id.mobile = "01755556666"
        self.stage_payment.write({"send_sms_assigned_user": True})
        ticket = self.env["helpdesk.ticket"].create(
            {
                "name": "Assignee still notified",
                "partner_id": self.partner.id,
                "user_id": user.id,
                "stage_id": self.stage_awaiting.id,
                "send_payment_sms": False,
            }
        )
        self._move_to(ticket, self.stage_payment)
        partners = self._sms_partners(ticket)
        self.assertIn(user.partner_id, partners)
        self.assertNotIn(self.partner, partners)

    def test_send_payment_sms_is_tracked(self):
        ticket = self.env["helpdesk.ticket"].create({"name": "Tracked toggle"})
        self.env.cr.precommit.run()
        ticket.write({"send_payment_sms": False})
        self.env.cr.precommit.run()
        tracked = (
            self.env["mail.tracking.value"]
            .search(
                [
                    ("mail_message_id.model", "=", "helpdesk.ticket"),
                    ("mail_message_id.res_id", "=", ticket.id),
                ]
            )
            .mapped("field_id.name")
        )
        self.assertIn("send_payment_sms", tracked)

    def test_sms_on_assign_to_me_when_already_on_assigned_stage(self):
        """CRM may set Assigned before technician claims; assign_to_me must SMS."""
        helpdesk_group = self.env.ref(
            "zi_bondhu_app.group_friend_helpdesk_technician"
        )
        technician = self.env["res.users"].create(
            {
                "name": "Pre-Assigned SMS Tech",
                "login": "pre.assigned.sms@example.com",
                "password": "pre-assigned-sms",
                "groups_id": [
                    (
                        6,
                        0,
                        [
                            self.env.ref("base.group_portal").id,
                            helpdesk_group.id,
                        ],
                    )
                ],
                "is_technician": True,
                "is_approved": True,
            }
        )
        ticket = self.env["helpdesk.ticket"].create(
            {
                "name": "Pre-assigned stage SMS",
                "user_id": False,
                "partner_id": self.partner.id,
                "stage_id": self.stage_assigned.id,
            }
        )
        before = self._sms_message_count(ticket)
        ticket.with_user(technician).with_context(
            skip_friend_crm_outbound=True,
        ).assign_to_me()
        self.assertEqual(ticket.user_id, technician)
        self.assertEqual(ticket.stage_id, self.stage_assigned)
        self.assertGreater(self._sms_message_count(ticket), before)
