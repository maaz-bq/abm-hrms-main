# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo.exceptions import UserError
from odoo.service import common as odoo_common
from odoo.tests import common, tagged

from odoo.addons.zi_bondhu_app.friend_bkash_api import (
    list_friend_pending_bkash_requests,
    request_friend_bkash_number_set,
    request_friend_bkash_number_update,
)
from odoo.addons.zi_bondhu_app.friend_profile_api import get_friend_profile
from odoo.addons.zi_bondhu_app.tests.common import committed_env, unique_login, unique_phone


@tagged("post_install", "-at_install")
class TestFriendBkashApi(common.TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.helpdesk_group = cls.env.ref(
            "zi_bondhu_app.group_friend_helpdesk_technician"
        )
        cls.technician = cls.env["res.users"].create(
            {
                "name": "bKash Technician",
                "login": "bkash.technician@example.com",
                "password": "bkash-tech-pass",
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

    def test_set_request_stays_pending_until_approved(self):
        env = self.env(user=self.technician)
        result = request_friend_bkash_number_set(env, "01799887766", "personal")
        self.assertTrue(result["friend_bkash_has_pending_request"])
        self.assertEqual(result["friend_bkash_pending_number"], "01799887766")
        self.assertEqual(result["friend_bkash_pending_account_type"], "personal")
        self.assertFalse(self.technician.friend_bkash_number)

        request = self.env["friend.bkash.change.request"].browse(result["request_id"])
        request.with_user(self.env.ref("base.user_admin")).action_approve()
        self.technician.invalidate_recordset(
            ["friend_bkash_number", "friend_bkash_account_type"]
        )
        self.assertEqual(self.technician.friend_bkash_number, "01799887766")
        self.assertEqual(self.technician.friend_bkash_account_type, "personal")

    def test_account_type_is_required(self):
        env = self.env(user=self.technician)
        with self.assertRaises(UserError):
            request_friend_bkash_number_set(env, "01799887766", "")
        with self.assertRaises(UserError):
            request_friend_bkash_number_set(env, "01799887766", "invalid")

    def test_account_type_accepts_merchant_alias(self):
        env = self.env(user=self.technician)
        result = request_friend_bkash_number_set(env, "01799880000", "merchant")
        self.assertEqual(result["friend_bkash_pending_account_type"], "merchant")

    def test_set_request_blocked_when_number_already_approved(self):
        self.technician.with_context(from_friend_bkash_workflow=True).write(
            {
                "friend_bkash_number": "01710001111",
                "friend_bkash_account_type": "personal",
            }
        )
        env = self.env(user=self.technician)
        with self.assertRaises(UserError):
            request_friend_bkash_number_set(env, "01710002222", "agent")

    def test_update_request_requires_existing_number(self):
        env = self.env(user=self.technician)
        with self.assertRaises(UserError):
            request_friend_bkash_number_update(env, "01710003333", "personal")

    def test_update_request_and_approval_flow(self):
        self.technician.with_context(from_friend_bkash_workflow=True).write(
            {
                "friend_bkash_number": "01710001111",
                "friend_bkash_account_type": "personal",
            }
        )
        env = self.env(user=self.technician)
        result = request_friend_bkash_number_update(env, "01710004444", "merchant")
        self.assertTrue(result["friend_bkash_has_pending_request"])
        self.assertEqual(self.technician.friend_bkash_number, "01710001111")

        request = self.env["friend.bkash.change.request"].browse(result["request_id"])
        request.with_user(self.env.ref("base.user_admin")).action_approve()
        self.technician.invalidate_recordset(
            ["friend_bkash_number", "friend_bkash_account_type"]
        )
        self.assertEqual(self.technician.friend_bkash_number, "01710004444")
        self.assertEqual(self.technician.friend_bkash_account_type, "merchant")

    def test_only_one_pending_request_allowed(self):
        env = self.env(user=self.technician)
        request_friend_bkash_number_set(env, "01710005555", "agent")
        with self.assertRaises(UserError):
            request_friend_bkash_number_set(env, "01710006666", "agent")

    def test_profile_shows_pending_set_request(self):
        env = self.env(user=self.technician)
        request_friend_bkash_number_set(env, "01710007777", "personal")
        profile = get_friend_profile(env)
        self.assertFalse(profile["friend_bkash_number"])
        self.assertEqual(profile["friend_bkash_pending_number"], "01710007777")
        self.assertEqual(profile["friend_bkash_pending_account_type"], "personal")
        self.assertEqual(profile["friend_bkash_request_state"], "pending")

    def test_list_pending_bkash_requests(self):
        env = self.env(user=self.technician)
        empty = list_friend_pending_bkash_requests(env)
        self.assertEqual(empty["count"], 0)
        self.assertFalse(empty["requests"])

        request_friend_bkash_number_set(env, "01710009999", "agent")
        pending = list_friend_pending_bkash_requests(env)
        self.assertEqual(pending["count"], 1)
        self.assertEqual(pending["requests"][0]["request_type"], "set")
        self.assertEqual(pending["requests"][0]["new_number"], "01710009999")
        self.assertEqual(pending["requests"][0]["new_account_type"], "agent")
        self.assertEqual(pending["requests"][0]["state"], "pending")
        self.assertTrue(pending["friend_bkash_has_pending_request"])

    def test_exp_list_friend_pending_bkash_requests(self):
        db = common.get_db_name()
        with committed_env(self.registry) as cenv:
            helpdesk_group = cenv.ref("zi_bondhu_app.group_friend_helpdesk_technician")
            technician = cenv["res.users"].create(
                {
                    "name": "RPC bKash Technician",
                    "login": unique_login("rpc.bkash.technician"),
                    "password": "bkash-tech-pass",
                    "groups_id": [
                        (
                            6,
                            0,
                            [
                                cenv.ref("base.group_portal").id,
                                helpdesk_group.id,
                            ],
                        )
                    ],
                    "is_technician": True,
                    "is_approved": True,
                }
            )
            tech_id = technician.id

        phone = unique_phone()
        odoo_common.exp_request_friend_bkash_number_set(
            db,
            tech_id,
            "bkash-tech-pass",
            phone,
            "merchant",
        )
        result = odoo_common.exp_list_friend_pending_bkash_requests(
            db,
            tech_id,
            "bkash-tech-pass",
        )
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["requests"][0]["new_number"], phone)
        self.assertEqual(result["requests"][0]["new_account_type"], "merchant")
