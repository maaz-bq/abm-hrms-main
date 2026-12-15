# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestFriendUserUniqueFields(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.helpdesk_group = cls.env.ref(
            "zi_bondhu_app.group_friend_helpdesk_technician"
        )
        cls.user_a = cls.env["res.users"].create(
            {
                "name": "Unique User A",
                "login": "unique.user.a@example.com",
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
                "friend_nid_number": "7777777777777",
                "friend_bkash_number": "01770001111",
            }
        )
        cls.user_b = cls.env["res.users"].create(
            {
                "name": "Unique User B",
                "login": "unique.user.b@example.com",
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
                "is_plumber": True,
                "friend_nid_number": "6666666666666",
                "friend_bkash_number": "01770002222",
            }
        )

    def test_duplicate_nid_rejected_on_write(self):
        with self.assertRaises(ValidationError):
            self.user_b.write({"friend_nid_number": self.user_a.friend_nid_number})

    def test_duplicate_bkash_rejected_on_write(self):
        with self.assertRaises(ValidationError):
            self.user_b.write({"friend_bkash_number": self.user_a.friend_bkash_number})

    def test_empty_bkash_and_nid_allowed_for_multiple_users(self):
        users = self.env["res.users"].create(
            [
                {
                    "name": "Empty Unique 1",
                    "login": "empty.unique.1@example.com",
                    "is_technician": True,
                },
                {
                    "name": "Empty Unique 2",
                    "login": "empty.unique.2@example.com",
                    "is_technician": True,
                },
            ]
        )
        self.assertFalse(users[0].friend_bkash_number)
        self.assertFalse(users[1].friend_nid_number)
