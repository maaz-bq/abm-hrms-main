# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from urllib.parse import parse_qs, urlparse

from odoo.tests import tagged
from odoo.tests.common import HttpCase

from odoo.addons.zi_bondhu_app.friend_media import KIND_PROFILE_IMAGE, mint_media_token
from odoo.addons.zi_bondhu_app.friend_profile_api import get_friend_profile

TINY_PNG_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


@tagged("post_install", "-at_install")
class TestFriendMediaHttp(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.technician = cls.env["res.users"].create(
            {
                "name": "Media Technician",
                "login": "media.technician@example.com",
                "password": "media-tech-pass",
                "groups_id": [(6, 0, [cls.env.ref("base.group_portal").id])],
                "is_technician": True,
                "is_approved": True,
                "image_1920": TINY_PNG_B64,
            }
        )

    def test_profile_image_url_downloads_bytes(self):
        env = self.env(user=self.technician)
        profile = get_friend_profile(env)
        parsed = urlparse(profile["image_256"]["url"])
        response = self.url_open(parsed.path + "?" + parsed.query)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.content.startswith(b"\x89PNG"))

    def test_expired_token_is_rejected(self):
        env = self.env(user=self.technician)
        token, _exp, _ttl = mint_media_token(
            env,
            uid=self.technician.id,
            kind=KIND_PROFILE_IMAGE,
            resource="image_256",
            ttl=-5,
        )
        db = env.cr.dbname
        response = self.url_open(
            f"/friend/media/profile/image_256?db={db}&token={token}"
        )
        self.assertEqual(response.status_code, 403)
        self.assertIn(b"expired", response.content)

    def test_profile_descriptor_has_token_query(self):
        env = self.env(user=self.technician)
        profile = get_friend_profile(env)
        parsed = urlparse(profile["image_256"]["url"])
        query = parse_qs(parsed.query)
        self.assertEqual(query["db"][0], env.cr.dbname)
