# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo.exceptions import UserError
from odoo.tests import common, tagged

from odoo.addons.zi_bondhu_app.friend_helpdesk_api import (
    list_friend_helpdesk_ticket_stages,
)


@tagged("post_install", "-at_install")
class TestFriendHelpdeskStageApi(common.TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.stage_assigned = cls.env.ref(
            "zi_bondhu_app.helpdesk_ticket_stage_assigned"
        )
        cls.stage_awaiting = cls.env.ref(
            "helpdesk_mgmt.helpdesk_ticket_stage_awaiting"
        )
        cls.technician = cls.env["res.users"].create(
            {
                "name": "Stage List Technician",
                "login": "stage.list.technician@example.com",
                "password": "stage-list-pass",
                "groups_id": [(6, 0, [cls.env.ref("base.group_portal").id])],
                "is_technician": True,
                "is_approved": True,
                "lang": "en_US",
            }
        )
        cls.bengali = cls.env["res.lang"].with_context(active_test=False).search(
            [("code", "=", "bn_IN")], limit=1
        )
        if not cls.bengali:
            cls.bengali = cls.env["res.lang"].create(
                {
                    "name": "Bengali",
                    "code": "bn_IN",
                    "iso_code": "bn",
                    "active": True,
                }
            )
        else:
            cls.bengali.active = True

    def test_list_stages_returns_active_stages_for_friend_user(self):
        result = list_friend_helpdesk_ticket_stages(self.env(user=self.technician))
        self.assertTrue(result["success"])
        self.assertEqual(result["lang"], "en_US")
        stage_ids = [row["id"] for row in result["stages"]]
        self.assertIn(self.stage_assigned.id, stage_ids)
        assigned_row = next(
            row for row in result["stages"] if row["id"] == self.stage_assigned.id
        )
        self.assertEqual(assigned_row["name"], self.stage_assigned.name)
        self.assertIn("sequence", assigned_row)
        self.assertIn("unattended", assigned_row)
        self.assertFalse(assigned_row["unattended"])
        self.assertIn("closed", assigned_row)
        self.assertIn("close_from_portal", assigned_row)
        awaiting_row = next(
            row for row in result["stages"] if row["id"] == self.stage_awaiting.id
        )
        self.assertTrue(awaiting_row["unattended"])

    def test_list_stages_honors_requested_language(self):
        self.stage_assigned.update_field_translations(
            "name",
            {"bn_IN": "নির্ধারিত"},
        )
        result = list_friend_helpdesk_ticket_stages(
            self.env(user=self.technician),
            lang="bn_IN",
        )
        self.assertEqual(result["lang"], "bn_IN")
        assigned_row = next(
            row for row in result["stages"] if row["id"] == self.stage_assigned.id
        )
        self.assertEqual(assigned_row["name"], "নির্ধারিত")

    def test_list_stages_rejects_unknown_language(self):
        with self.assertRaises(UserError):
            list_friend_helpdesk_ticket_stages(
                self.env(user=self.technician),
                lang="xx_YY",
            )

    def test_list_stages_rejects_non_friend_user(self):
        internal = self.env.ref("base.user_admin")
        with self.assertRaises(UserError):
            list_friend_helpdesk_ticket_stages(self.env(user=internal))
