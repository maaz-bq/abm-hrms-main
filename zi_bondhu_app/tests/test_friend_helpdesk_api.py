# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from uuid import uuid4

from odoo.exceptions import UserError
from odoo.tests import common, tagged

from odoo.addons.zi_bondhu_app.friend_helpdesk_api import (
    close_friend_ticket,
    post_friend_ticket_log_note,
    set_friend_ticket_payment_requested,
    update_friend_ticket_is_product_broken,
    update_friend_ticket_is_without_barcode,
    update_friend_ticket_product_serial_number,
)
from odoo.addons.zi_bondhu_app.tests.common import committed_env


def _rpc_helpdesk_ticket(registry, suffix, password):
    with committed_env(registry) as cenv:
        technician = cenv["res.users"].create(
            {
                "name": f"RPC Helpdesk {suffix}",
                "login": f"rpc.helpdesk.{suffix}.{uuid4().hex}@example.com",
                "password": password,
                "groups_id": [(6, 0, [cenv.ref("base.group_portal").id])],
                "is_technician": True,
                "is_approved": True,
            }
        )
        ticket = cenv["helpdesk.ticket"].create(
            {
                "name": f"RPC helpdesk ticket {suffix}",
                "description": "<p>Test</p>",
                "user_id": technician.id,
            }
        )
        return technician.id, ticket.id, password


@tagged("post_install", "-at_install")
class TestFriendHelpdeskTicketSerial(common.TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.technician = cls.env["res.users"].create(
            {
                "name": "Serial Technician",
                "login": "serial.technician@example.com",
                "password": "serial-tech-pass",
                "groups_id": [(6, 0, [cls.env.ref("base.group_portal").id])],
                "is_technician": True,
                "is_approved": True,
            }
        )
        cls.other_technician = cls.env["res.users"].create(
            {
                "name": "Other Serial Technician",
                "login": "other.serial.technician@example.com",
                "password": "other-serial-tech-pass",
                "groups_id": [(6, 0, [cls.env.ref("base.group_portal").id])],
                "is_technician": True,
                "is_approved": True,
            }
        )
        cls.ticket = cls.env["helpdesk.ticket"].create(
            {
                "name": "Serial update test",
                "description": "<p>Test</p>",
                "user_id": cls.technician.id,
            }
        )

    def test_update_friend_ticket_product_serial_number(self):
        env = self.env(user=self.technician)
        in_progress = self.env.ref(
            "helpdesk_mgmt.helpdesk_ticket_stage_in_progress"
        )
        result = update_friend_ticket_product_serial_number(
            env, self.ticket.id, "SN-ABC-123"
        )
        self.assertTrue(result["success"])
        self.assertEqual(result["ticket_id"], self.ticket.id)
        self.assertEqual(result["product_serial_number"], "SN-ABC-123")
        self.assertEqual(result["stage_id"], in_progress.id)
        self.assertEqual(self.ticket.product_serial_number, "SN-ABC-123")
        self.assertEqual(self.ticket.stage_id, in_progress)
        self.assertFalse(self.ticket.is_without_barcode)

    def test_update_friend_ticket_product_serial_number_clears_without_barcode(self):
        env = self.env(user=self.technician)
        self.ticket.write({"is_without_barcode": True})
        update_friend_ticket_product_serial_number(env, self.ticket.id, "SN-CLEAR-001")
        self.assertFalse(self.ticket.is_without_barcode)

    def test_update_friend_ticket_product_serial_number_not_assigned(self):
        env = self.env(user=self.other_technician)
        with self.assertRaises(UserError):
            update_friend_ticket_product_serial_number(
                env, self.ticket.id, "SN-ABC-123"
            )

    def test_exp_update_friend_ticket_product_serial_number_auth(self):
        from odoo.exceptions import AccessDenied
        from odoo.service import common as odoo_common

        db = common.get_db_name()
        tech_id, ticket_id, password = _rpc_helpdesk_ticket(
            self.registry, "serial", "serial-tech-pass"
        )
        with self.assertRaises(AccessDenied):
            odoo_common.exp_update_friend_ticket_product_serial_number(
                db,
                tech_id,
                "wrong-password",
                ticket_id,
                "SN-ABC-123",
            )
        result = odoo_common.exp_update_friend_ticket_product_serial_number(
            db,
            tech_id,
            password,
            ticket_id,
            "SN-RPC-456",
        )
        self.assertEqual(result["product_serial_number"], "SN-RPC-456")

    def test_update_friend_ticket_is_product_broken(self):
        env = self.env(user=self.technician)
        result = update_friend_ticket_is_product_broken(env, self.ticket.id, True)
        self.assertTrue(result["success"])
        self.assertEqual(result["ticket_id"], self.ticket.id)
        self.assertTrue(result["is_product_broken"])
        self.assertTrue(self.ticket.is_product_broken)

    def test_update_friend_ticket_is_product_broken_not_assigned(self):
        env = self.env(user=self.other_technician)
        with self.assertRaises(UserError):
            update_friend_ticket_is_product_broken(env, self.ticket.id, True)

    def test_exp_update_friend_ticket_is_product_broken_auth(self):
        from odoo.exceptions import AccessDenied
        from odoo.service import common as odoo_common

        db = common.get_db_name()
        tech_id, ticket_id, password = _rpc_helpdesk_ticket(
            self.registry, "broken", "serial-tech-pass"
        )
        with self.assertRaises(AccessDenied):
            odoo_common.exp_update_friend_ticket_is_product_broken(
                db,
                tech_id,
                "wrong-password",
                ticket_id,
                True,
            )
        result = odoo_common.exp_update_friend_ticket_is_product_broken(
            db,
            tech_id,
            password,
            ticket_id,
            False,
        )
        self.assertFalse(result["is_product_broken"])

    def test_update_friend_ticket_is_without_barcode(self):
        env = self.env(user=self.technician)
        in_progress = self.env.ref(
            "helpdesk_mgmt.helpdesk_ticket_stage_in_progress"
        )
        result = update_friend_ticket_is_without_barcode(env, self.ticket.id, True)
        self.assertTrue(result["success"])
        self.assertTrue(result["is_without_barcode"])
        self.assertTrue(self.ticket.is_without_barcode)
        self.assertEqual(result["stage_id"], in_progress.id)
        self.assertEqual(self.ticket.stage_id, in_progress)

    def test_update_friend_ticket_is_without_barcode_false_keeps_stage(self):
        env = self.env(user=self.technician)
        assigned = self.env.ref("zi_bondhu_app.helpdesk_ticket_stage_assigned")
        self.ticket.write({"stage_id": assigned.id, "is_without_barcode": True})
        result = update_friend_ticket_is_without_barcode(env, self.ticket.id, False)
        self.assertFalse(result["is_without_barcode"])
        self.assertEqual(self.ticket.stage_id, assigned)

    def test_update_friend_ticket_is_without_barcode_not_assigned(self):
        env = self.env(user=self.other_technician)
        with self.assertRaises(UserError):
            update_friend_ticket_is_without_barcode(env, self.ticket.id, True)

    def test_exp_update_friend_ticket_is_without_barcode_auth(self):
        from odoo.exceptions import AccessDenied
        from odoo.service import common as odoo_common

        db = common.get_db_name()
        tech_id, ticket_id, password = _rpc_helpdesk_ticket(
            self.registry, "barcode", "serial-tech-pass"
        )
        with self.assertRaises(AccessDenied):
            odoo_common.exp_update_friend_ticket_is_without_barcode(
                db,
                tech_id,
                "wrong-password",
                ticket_id,
                True,
            )
        result = odoo_common.exp_update_friend_ticket_is_without_barcode(
            db,
            tech_id,
            password,
            ticket_id,
            False,
        )
        self.assertFalse(result["is_without_barcode"])

    def test_close_friend_ticket(self):
        env = self.env(user=self.technician)
        done_stage = self.env.ref("helpdesk_mgmt.helpdesk_ticket_stage_done")
        result = close_friend_ticket(env, self.ticket.id)
        self.assertTrue(result["success"])
        self.assertEqual(result["action"], "closed")
        self.assertEqual(result["stage_id"], done_stage.id)
        self.assertTrue(result["closed"])
        self.assertEqual(self.ticket.stage_id, done_stage)

    def test_close_friend_ticket_already_closed(self):
        env = self.env(user=self.technician)
        done_stage = self.env.ref("helpdesk_mgmt.helpdesk_ticket_stage_done")
        self.ticket.write({"stage_id": done_stage.id})
        result = close_friend_ticket(env, self.ticket.id)
        self.assertEqual(result["action"], "already_closed")

    def test_close_friend_ticket_not_assigned(self):
        env = self.env(user=self.other_technician)
        with self.assertRaises(UserError):
            close_friend_ticket(env, self.ticket.id)

    def test_exp_close_friend_ticket_auth(self):
        from odoo.exceptions import AccessDenied
        from odoo.service import common as odoo_common

        db = common.get_db_name()
        tech_id, ticket_id, password = _rpc_helpdesk_ticket(
            self.registry, "close", "serial-tech-pass"
        )
        with self.assertRaises(AccessDenied):
            odoo_common.exp_close_friend_ticket(
                db,
                tech_id,
                "wrong-password",
                ticket_id,
            )
        result = odoo_common.exp_close_friend_ticket(
            db,
            tech_id,
            password,
            ticket_id,
        )
        self.assertTrue(result["closed"])

    def test_set_friend_ticket_payment_requested(self):
        env = self.env(user=self.technician)
        payment_stage = self.env.ref(
            "zi_bondhu_app.helpdesk_ticket_stage_payment_requested"
        )
        result = set_friend_ticket_payment_requested(env, self.ticket.id)
        self.assertTrue(result["success"])
        self.assertEqual(result["action"], "payment_requested")
        self.assertEqual(result["stage_id"], payment_stage.id)
        self.assertEqual(self.ticket.stage_id, payment_stage)
        self.assertTrue(result.get("sms_payment_link"))

    def test_set_friend_ticket_payment_requested_already(self):
        env = self.env(user=self.technician)
        payment_stage = self.env.ref(
            "zi_bondhu_app.helpdesk_ticket_stage_payment_requested"
        )
        self.ticket.write({"stage_id": payment_stage.id})
        result = set_friend_ticket_payment_requested(env, self.ticket.id)
        self.assertEqual(result["action"], "already_payment_requested")
        self.assertTrue(result.get("sms_payment_link"))

    def test_set_friend_ticket_payment_requested_not_assigned(self):
        env = self.env(user=self.other_technician)
        with self.assertRaises(UserError):
            set_friend_ticket_payment_requested(env, self.ticket.id)

    def test_post_friend_ticket_log_note(self):
        env = self.env(user=self.technician)
        result = post_friend_ticket_log_note(
            env,
            self.ticket.id,
            "<p>Replaced faulty valve; <strong>customer confirmed</strong>.</p>",
        )
        self.assertTrue(result["success"])
        self.assertEqual(result["ticket_id"], self.ticket.id)
        self.assertIn(
            "Replaced faulty valve",
            result["technician_note"],
        )
        self.assertIn("customer confirmed", self.ticket.technician_note)
        self.assertNotIn("mail.message", str(result))

    def test_post_friend_ticket_log_note_requires_note(self):
        env = self.env(user=self.technician)
        with self.assertRaises(UserError):
            post_friend_ticket_log_note(env, self.ticket.id, "   ")
        with self.assertRaises(UserError):
            post_friend_ticket_log_note(env, self.ticket.id, "<p></p>")

    def test_post_friend_ticket_log_note_not_assigned(self):
        env = self.env(user=self.other_technician)
        with self.assertRaises(UserError):
            post_friend_ticket_log_note(env, self.ticket.id, "Should fail.")

    def test_exp_post_friend_ticket_log_note_auth(self):
        from odoo.exceptions import AccessDenied
        from odoo.service import common as odoo_common

        db = common.get_db_name()
        tech_id, ticket_id, password = _rpc_helpdesk_ticket(
            self.registry, "note", "serial-tech-pass"
        )
        with self.assertRaises(AccessDenied):
            odoo_common.exp_post_friend_ticket_log_note(
                db,
                tech_id,
                "wrong-password",
                ticket_id,
                "<p>Test note</p>",
            )
        result = odoo_common.exp_post_friend_ticket_log_note(
            db,
            tech_id,
            password,
            ticket_id,
            "<p>RPC technician note</p>",
        )
        self.assertIn("RPC technician note", result["technician_note"])
