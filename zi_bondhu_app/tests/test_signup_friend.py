# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo.exceptions import UserError
from odoo.tests import common, tagged

from odoo.addons.zi_bondhu_app.friend_signup import signup_friend_user

TINY_PNG_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def _signup_nid_images():
    return {
        "nid_front": TINY_PNG_B64,
        "nid_back": TINY_PNG_B64,
        "nominee_nid_front": TINY_PNG_B64,
        "nominee_nid_back": TINY_PNG_B64,
        "nominee_name": "Nominee Test",
        "nominee_phone": "01710000000",
        "nominee_relation": "Spouse",
        "nominee_nid_number": "1999999999999",
    }


@tagged("post_install", "-at_install")
class TestSignupFriend(common.TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        country = cls.env.ref("base.bd") or cls.env.ref("base.main_company").country_id
        cls.division = cls.env["division"].create(
            {"name": "Friend Test Division", "country_id": country.id}
        )
        cls.district = cls.env["district"].create(
            {
                "name": "Friend Test District",
                "division_id": cls.division.id,
                "country_id": country.id,
            }
        )
        cls.thana = cls.env["district.thana"].create(
            {
                "name": "Friend Test Thana",
                "district_id": cls.district.id,
                "division_id": cls.division.id,
                "country_id": country.id,
            }
        )

    def test_signup_friend_stores_profile_image(self):
        values = {
            "login": "friend.profile.image@example.com",
            "password": "secret123",
            "name": "Profile Image Test",
            "firebase_device_token": "fcm-profile",
            "friend_type": "technician",
            "nid_number": "6666666666666",
            "division_id": self.division.id,
            "district_id": self.district.id,
            "upazila_id": self.thana.id,
            "company_id": self.env.company.id,
            "image_1920": TINY_PNG_B64,
            **_signup_nid_images(),
        }
        result = signup_friend_user(self.env, values)
        user = self.env["res.users"].browse(result["uid"])
        self.assertTrue(user.image_1920)

    def test_signup_friend_creates_technician(self):
        values = {
            "login": "friend.signup.test@example.com",
            "password": "secret123",
            "name": "Friend Signup Test",
            "firebase_device_token": "fcm-test-token",
            "friend_type": "technician",
            "phone": "+8801700000000",
            "nid_number": "1234567890123",
            "division_id": self.division.id,
            "district_id": self.district.id,
            "upazila_id": self.thana.id,
            "company_id": self.env.company.id,
            **_signup_nid_images(),
        }
        result = signup_friend_user(self.env, values)
        self.assertTrue(result["success"])
        self.assertEqual(result["friend_phone"], "+8801700000000")
        self.assertEqual(result["friend_nid_number"], "1234567890123")
        user = self.env["res.users"].browse(result["uid"])
        self.assertTrue(user.is_technician)
        self.assertFalse(user.is_plumber)
        self.assertFalse(user.is_approved)
        self.assertTrue(user.friend_nid_front)
        self.assertTrue(user.friend_nid_back)
        self.assertTrue(user.friend_nominee_nid_front)
        self.assertTrue(user.friend_nominee_nid_back)
        self.assertEqual(user.friend_nominee_name, "Nominee Test")
        self.assertEqual(user.friend_nominee_phone, "01710000000")
        self.assertEqual(user.friend_nominee_relation, "Spouse")
        self.assertEqual(user.friend_nominee_nid_number, "1999999999999")
        self.assertEqual(user.company_id, self.env.company)
        self.assertEqual(result["company_id"], self.env.company.id)
        self.assertEqual(user.tz, "Asia/Dhaka")
        self.assertEqual(user.division_id, self.division)
        self.assertEqual(user.upazila_id, self.thana)

    def test_signup_friend_optional_nominee_phone_relation_nid(self):
        values = {
            "login": "friend.optional.nominee@example.com",
            "password": "secret123",
            "name": "Optional Nominee Fields",
            "firebase_device_token": "fcm-optional-nominee",
            "friend_type": "technician",
            "nid_number": "1333333333333",
            "division_id": self.division.id,
            "district_id": self.district.id,
            "upazila_id": self.thana.id,
            "company_id": self.env.company.id,
            "nid_front": TINY_PNG_B64,
            "nid_back": TINY_PNG_B64,
            "nominee_name": "Nominee Name Only",
            "nominee_nid_front": TINY_PNG_B64,
            "nominee_nid_back": TINY_PNG_B64,
        }
        result = signup_friend_user(self.env, values)
        user = self.env["res.users"].browse(result["uid"])
        self.assertEqual(user.friend_nominee_name, "Nominee Name Only")
        self.assertFalse(user.friend_nominee_phone)
        self.assertFalse(user.friend_nominee_relation)
        self.assertFalse(user.friend_nominee_nid_number)

    def test_signup_friend_requires_company(self):
        values = {
            "login": "friend.missing.company@example.com",
            "password": "secret123",
            "name": "Missing Company Test",
            "firebase_device_token": "fcm-missing-company",
            "friend_type": "technician",
            "nid_number": "7777777777777",
            "division_id": self.division.id,
            "district_id": self.district.id,
            "upazila_id": self.thana.id,
            **_signup_nid_images(),
        }
        with self.assertRaises(UserError):
            signup_friend_user(self.env, values)

    def test_signup_friend_accepts_legacy_nid_image_as_front(self):
        values = {
            "login": "friend.legacy.nid@example.com",
            "password": "secret123",
            "name": "Legacy NID Test",
            "firebase_device_token": "fcm-legacy",
            "friend_type": "technician",
            "nid_number": "4444444444444",
            "division_id": self.division.id,
            "district_id": self.district.id,
            "upazila_id": self.thana.id,
            "company_id": self.env.company.id,
            "nid_image": TINY_PNG_B64,
            "nid_back": TINY_PNG_B64,
            "nominee_name": "Nominee Legacy",
            "nominee_phone": "01710000001",
            "nominee_relation": "Parent",
            "nominee_nid_number": "1888888888888",
            "nominee_nid_front": TINY_PNG_B64,
            "nominee_nid_back": TINY_PNG_B64,
        }
        result = signup_friend_user(self.env, values)
        user = self.env["res.users"].browse(result["uid"])
        self.assertTrue(user.friend_nid_front)

    def test_signup_friend_requires_nominee_nid_back(self):
        values = {
            "login": "friend.missing.nid@example.com",
            "password": "secret123",
            "name": "Missing NID Test",
            "firebase_device_token": "fcm-missing",
            "friend_type": "technician",
            "nid_number": "5555555555555",
            "division_id": self.division.id,
            "district_id": self.district.id,
            "upazila_id": self.thana.id,
            "company_id": self.env.company.id,
            "nid_front": TINY_PNG_B64,
            "nid_back": TINY_PNG_B64,
            "nominee_name": "Nominee Missing",
            "nominee_phone": "01710000002",
            "nominee_relation": "Sibling",
            "nominee_nid_number": "1777777777777",
            "nominee_nid_front": TINY_PNG_B64,
        }
        with self.assertRaises(UserError):
            signup_friend_user(self.env, values)

    def test_signup_friend_stores_firebase_device_id(self):
        values = {
            "login": "friend.firebase.id@example.com",
            "password": "secret123",
            "name": "Firebase ID Test",
            "firebase_device_token": "fcm-token-abc",
            "firebase_device_id": "install-id-xyz-123",
            "friend_type": "technician",
            "nid_number": "3333333333333",
            "division_id": self.division.id,
            "district_id": self.district.id,
            "upazila_id": self.thana.id,
            "company_id": self.env.company.id,
            **_signup_nid_images(),
        }
        result = signup_friend_user(self.env, values)
        user = self.env["res.users"].browse(result["uid"])
        self.assertEqual(user.firebase_device_token, "fcm-token-abc")
        self.assertEqual(user.firebase_device_id, "install-id-xyz-123")
        self.assertEqual(result["firebase_device_id"], "install-id-xyz-123")

    def test_signup_friend_plumber(self):
        values = {
            "login": "friend.plumber@example.com",
            "password": "secret123",
            "name": "Friend Plumber Test",
            "firebase_device_token": "fcm-plumber",
            "friend_type": "plumber",
            "nid_number": "2222222222222",
            "division_id": self.division.id,
            "district_id": self.district.id,
            "upazila_id": self.thana.id,
            "company_id": self.env.company.id,
            **_signup_nid_images(),
        }
        result = signup_friend_user(self.env, values)
        user = self.env["res.users"].browse(result["uid"])
        self.assertFalse(user.is_technician)
        self.assertTrue(user.is_plumber)

    def test_signup_friend_creates_technician_and_plumber(self):
        values = {
            "login": "friend.both.roles@example.com",
            "password": "secret123",
            "name": "Friend Dual Role Test",
            "firebase_device_token": "fcm-both-roles",
            "is_technician": True,
            "is_plumber": True,
            "nid_number": "3333333333333",
            "division_id": self.division.id,
            "district_id": self.district.id,
            "upazila_id": self.thana.id,
            "company_id": self.env.company.id,
            **_signup_nid_images(),
        }
        result = signup_friend_user(self.env, values)
        user = self.env["res.users"].browse(result["uid"])
        self.assertTrue(user.is_technician)
        self.assertTrue(user.is_plumber)

    def test_signup_friend_accepts_friend_types_list(self):
        values = {
            "login": "friend.types.list@example.com",
            "password": "secret123",
            "name": "Friend Types List Test",
            "firebase_device_token": "fcm-types-list",
            "friend_types": ["technician", "plumber"],
            "nid_number": "4444444444444",
            "division_id": self.division.id,
            "district_id": self.district.id,
            "upazila_id": self.thana.id,
            "company_id": self.env.company.id,
            **_signup_nid_images(),
        }
        result = signup_friend_user(self.env, values)
        user = self.env["res.users"].browse(result["uid"])
        self.assertTrue(user.is_technician)
        self.assertTrue(user.is_plumber)

    def test_signup_friend_phone_as_login(self):
        values = {
            "password": "secret123",
            "name": "Phone Signup Test",
            "firebase_device_token": "fcm-phone-signup",
            "friend_type": "technician",
            "phone": "01712345679",
            "nid_number": "1111111111111",
            "division_id": self.division.id,
            "district_id": self.district.id,
            "upazila_id": self.thana.id,
            "company_id": self.env.company.id,
            **_signup_nid_images(),
        }
        result = signup_friend_user(self.env, values)
        user = self.env["res.users"].browse(result["uid"])
        self.assertEqual(user.login, "01712345679")
        self.assertEqual(user.email, "01712345679")
        self.assertEqual(user.friend_phone, "01712345679")

    def test_signup_friend_duplicate_login(self):
        values = {
            "login": "friend.dup@example.com",
            "password": "secret123",
            "name": "First",
            "firebase_device_token": "token-a",
            "friend_type": "technician",
            "nid_number": "9876543210987",
            "division_id": self.division.id,
            "district_id": self.district.id,
            "upazila_id": self.thana.id,
            "company_id": self.env.company.id,
            **_signup_nid_images(),
        }
        signup_friend_user(self.env, values)
        with self.assertRaises(UserError):
            signup_friend_user(self.env, values)

    def test_signup_friend_duplicate_nid(self):
        values = {
            "login": "friend.nid.a@example.com",
            "password": "secret123",
            "name": "First NID",
            "firebase_device_token": "token-nid-a",
            "friend_type": "technician",
            "nid_number": "8888888888888",
            "division_id": self.division.id,
            "district_id": self.district.id,
            "upazila_id": self.thana.id,
            "company_id": self.env.company.id,
            **_signup_nid_images(),
        }
        signup_friend_user(self.env, values)
        duplicate_values = dict(values)
        duplicate_values.update(
            {
                "login": "friend.nid.b@example.com",
                "firebase_device_token": "token-nid-b",
                "name": "Second NID",
            }
        )
        with self.assertRaises(UserError):
            signup_friend_user(self.env, duplicate_values)
