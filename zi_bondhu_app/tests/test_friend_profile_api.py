# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from urllib.parse import parse_qs, urlparse

from odoo.exceptions import AccessDenied, UserError
from odoo.service import common as odoo_common
from odoo.tests import common, tagged

from odoo.addons.zi_bondhu_app.friend_bkash_api import (
    request_friend_bkash_number_set,
    request_friend_bkash_number_update,
)
from odoo.addons.zi_bondhu_app.friend_media import (
    KIND_PROFILE_IMAGE,
    verify_media_token,
)
from odoo.addons.zi_bondhu_app.friend_profile_api import get_friend_profile
from odoo.addons.zi_bondhu_app.tests.common import committed_env, unique_login

TINY_PNG_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


@tagged("post_install", "-at_install")
class TestFriendProfileApi(common.TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.helpdesk_group = cls.env.ref(
            "zi_bondhu_app.group_friend_helpdesk_technician"
        )
        country = cls.env.ref("base.bd") or cls.env.ref("base.main_company").country_id
        cls.division = cls.env["division"].create(
            {"name": "Profile Division", "country_id": country.id}
        )
        cls.district = cls.env["district"].create(
            {
                "name": "Profile District",
                "division_id": cls.division.id,
                "country_id": country.id,
            }
        )
        cls.thana = cls.env["district.thana"].create(
            {
                "name": "Profile Thana",
                "district_id": cls.district.id,
                "division_id": cls.division.id,
                "country_id": country.id,
            }
        )
        cls.technician = cls.env["res.users"].create(
            {
                "name": "Profile Technician",
                "login": "profile.technician@example.com",
                "password": "profile-tech-pass",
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
                "friend_phone": "01712345679",
                "friend_nid_number": "1234567890124",
                "firebase_device_id": "device-profile-001",
                "division_id": cls.division.id,
                "district_id": cls.district.id,
                "upazila_id": cls.thana.id,
                "image_1920": TINY_PNG_B64,
            }
        )

    def test_get_friend_profile(self):
        env = self.env(user=self.technician)
        result = get_friend_profile(env)
        self.assertTrue(result["success"])
        self.assertEqual(result["uid"], self.technician.id)
        self.assertEqual(result["login"], "profile.technician@example.com")
        self.assertEqual(result["phone"], "01712345679")
        self.assertTrue(result["is_technician"])
        self.assertFalse(result["is_plumber"])
        self.assertTrue(result["is_approved"])
        self.assertEqual(result["division_id"], self.division.id)
        self.assertEqual(result["upazila"], "Profile Thana")
        self.assertNotIn("image_1920", result)
        image = result["image_256"]
        self.assertTrue(isinstance(image, dict))
        self.assertIn("/friend/media/profile/image_256", image["url"])
        self.assertIn("token=", image["url"])
        self.assertTrue(image["expires_at"])
        self.assertTrue(
            image["expires_at"].endswith("+00:00") or image["expires_at"].endswith("Z")
        )
        self.assertGreater(image["expires_in"], 0)
        self.assertEqual(image["refresh"], "get_friend_profile")
        self.assertFalse(result["friend_nid_front"])
        self.assertNotIn("password", result)

        token = parse_qs(urlparse(image["url"]).query)["token"][0]
        uid, resource, _exp = verify_media_token(
            env,
            token,
            expected_kind=KIND_PROFILE_IMAGE,
            expected_resource="image_256",
        )
        self.assertEqual(uid, self.technician.id)
        self.assertEqual(resource, "image_256")

    def test_get_friend_profile_rejects_non_friend_user(self):
        env = self.env(user=self.env.ref("base.user_admin"))
        with self.assertRaises(UserError):
            get_friend_profile(env)

    def test_exp_get_friend_profile_auth(self):
        db = common.get_db_name()
        with committed_env(self.registry) as cenv:
            helpdesk_group = cenv.ref("zi_bondhu_app.group_friend_helpdesk_technician")
            technician = cenv["res.users"].create(
                {
                    "name": "RPC Profile Technician",
                    "login": unique_login("rpc.profile.technician"),
                    "password": "profile-tech-pass",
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

        with self.assertRaises(AccessDenied):
            odoo_common.exp_get_friend_profile(
                db,
                tech_id,
                "wrong-password",
            )

    def test_exp_get_friend_profile(self):
        db = common.get_db_name()
        with committed_env(self.registry) as cenv:
            helpdesk_group = cenv.ref("zi_bondhu_app.group_friend_helpdesk_technician")
            technician = cenv["res.users"].create(
                {
                    "name": "RPC Profile Technician 2",
                    "login": unique_login("rpc.profile.technician2"),
                    "password": "profile-tech-pass",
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
                    "firebase_device_id": "device-profile-rpc-001",
                    "image_1920": TINY_PNG_B64,
                }
            )
            tech_id = technician.id

        result = odoo_common.exp_get_friend_profile(
            db,
            tech_id,
            "profile-tech-pass",
        )
        self.assertEqual(result["uid"], tech_id)
        self.assertEqual(result["firebase_device_id"], "device-profile-rpc-001")
        self.assertTrue(result["image_256"]["url"])

    def test_get_friend_profile_includes_bkash_number(self):
        self.technician.with_context(from_friend_bkash_workflow=True).write(
            {
                "friend_bkash_number": "01711223344",
                "friend_bkash_account_type": "merchant",
            }
        )
        env = self.env(user=self.technician)
        result = get_friend_profile(env)
        self.assertEqual(result["friend_bkash_number"], "01711223344")
        self.assertEqual(result["friend_bkash_account_type"], "merchant")

    def test_set_request_rejects_invalid_number(self):
        env = self.env(user=self.technician)
        with self.assertRaises(UserError):
            request_friend_bkash_number_set(env, "123", "personal")

    def test_set_request_rejects_duplicate_number(self):
        other = self.env["res.users"].create(
            {
                "name": "Other Technician",
                "login": "other.technician@example.com",
                "groups_id": [
                    (
                        6,
                        0,
                        [
                            self.env.ref("base.group_portal").id,
                            self.helpdesk_group.id,
                        ],
                    )
                ],
                "is_technician": True,
                "is_approved": True,
                "friend_bkash_number": "01755556666",
            }
        )
        env = self.env(user=self.technician)
        with self.assertRaises(UserError):
            request_friend_bkash_number_set(env, other.friend_bkash_number, "personal")

    def test_update_request_rejects_same_number(self):
        self.technician.with_context(from_friend_bkash_workflow=True).write(
            {
                "friend_bkash_number": "01710001111",
                "friend_bkash_account_type": "personal",
            }
        )
        env = self.env(user=self.technician)
        with self.assertRaises(UserError):
            request_friend_bkash_number_update(env, "01710001111", "personal")
