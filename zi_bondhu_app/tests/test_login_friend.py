# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo.exceptions import UserError
from odoo.service import common as odoo_common
from odoo.tests import common, new_test_user, tagged

from odoo.addons.zi_bondhu_app.friend_auth import resolve_friend_login
from odoo.addons.zi_bondhu_app.tests.common import committed_env, unique_login, unique_phone


@tagged("post_install", "-at_install")
class TestLoginFriend(common.TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.password = "friend_app_test"
        cls.friend_user = new_test_user(
            cls.env,
            login="friend_app_test@example.com",
            password=cls.password,
            groups="base.group_portal",
        )
        cls.friend_user.write(
            {
                "is_technician": True,
                "is_approved": True,
            }
        )

    def test_exp_login_friend_registered(self):
        self.assertTrue(hasattr(odoo_common, "exp_login_friend"))
        self.assertFalse(hasattr(odoo_common, "exp_login_care"))

    def test_login_friend_stores_token(self):
        db = common.get_db_name()
        with committed_env(self.registry) as cenv:
            login = unique_login("rpc.friend.login")
            user = new_test_user(
                cenv,
                login=login,
                password=self.password,
                groups="base.group_portal",
            )
            user.write(
                {
                    "is_technician": True,
                    "is_approved": True,
                }
            )
            login = user.login
            user_id = user.id

        token = "test-fcm-token-friend-app"
        uid = odoo_common.exp_login_friend(db, login, self.password, token)
        self.assertEqual(uid, user_id)

        with committed_env(self.registry) as cenv:
            user = cenv["res.users"].browse(user_id)
            self.assertEqual(user.firebase_device_token, token)

    def test_login_friend_bad_password(self):
        db = common.get_db_name()
        with committed_env(self.registry) as cenv:
            login = unique_login("rpc.friend.badpass")
            user = new_test_user(
                cenv,
                login=login,
                password=self.password,
                groups="base.group_portal",
            )
            user.write(
                {
                    "is_technician": True,
                    "is_approved": True,
                }
            )
            login = user.login

        uid = odoo_common.exp_login_friend(
            db,
            login,
            "wrong-password-xyz",
            "ignored-token",
        )
        self.assertFalse(uid)

    def test_login_friend_missing_token(self):
        db = common.get_db_name()
        with committed_env(self.registry) as cenv:
            login = unique_login("rpc.friend.missingtoken")
            user = new_test_user(
                cenv,
                login=login,
                password=self.password,
                groups="base.group_portal",
            )
            user.write(
                {
                    "is_technician": True,
                    "is_approved": True,
                }
            )
            login = user.login

        with self.assertRaises(UserError):
            odoo_common.exp_login_friend(db, login, self.password)

    def test_resolve_friend_login_by_phone(self):
        self.friend_user.sudo().write({"friend_phone": "+8801712345678"})
        resolved = resolve_friend_login(
            self.env,
            login="",
            phone="01712345678",
        )
        self.assertEqual(resolved, self.friend_user.login)

    def test_resolve_friend_login_phone_in_login_arg(self):
        self.friend_user.sudo().write({"friend_phone": "01700001111"})
        resolved = resolve_friend_login(self.env, login="01700001111")
        self.assertEqual(resolved, self.friend_user.login)

    def test_login_friend_with_phone(self):
        db = common.get_db_name()
        phone = unique_phone()
        with committed_env(self.registry) as cenv:
            login = unique_login("rpc.friend.phone")
            user = new_test_user(
                cenv,
                login=login,
                password=self.password,
                groups="base.group_portal",
            )
            user.sudo().write(
                {
                    "is_technician": True,
                    "is_approved": True,
                    "friend_phone": f"+880{phone[1:]}",
                }
            )
            user_id = user.id

        token = "test-fcm-token-phone-login"
        uid = odoo_common.exp_login_friend(
            db,
            "",
            self.password,
            token,
            phone=phone,
        )
        self.assertEqual(uid, user_id)
