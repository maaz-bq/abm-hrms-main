# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.zi_bondhu_app.tests.common import unique_login, unique_phone


@tagged("post_install", "-at_install", "zi_bondhu_app")
class TestFriendUserSearch(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.phone = unique_phone()
        login = unique_login("friend.search")
        cls.friend = cls.env["res.users"].with_context(no_reset_password=True).create(
            {
                "name": "Searchable Friend",
                "login": cls.phone,
                "email": login,
                "groups_id": [(6, 0, [cls.env.ref("base.group_portal").id])],
                "share": True,
                "is_technician": True,
                "is_approved": True,
                "friend_phone": cls.phone,
                "friend_nid_number": "1234567890999",
            }
        )

    def test_search_display_name_by_login_phone(self):
        Users = self.env["res.users"]
        found = Users.search([("display_name", "ilike", self.phone)])
        self.assertIn(self.friend, found)

    def test_search_display_name_by_friend_phone_field(self):
        other_login = unique_login("friend.search.other")
        other_phone = unique_phone()
        friend = self.env["res.users"].with_context(no_reset_password=True).create(
            {
                "name": "Phone Only Friend",
                "login": other_login,
                "email": other_login,
                "groups_id": [(6, 0, [self.env.ref("base.group_portal").id])],
                "share": True,
                "is_technician": True,
                "is_approved": True,
                "friend_phone": other_phone,
            }
        )
        found = self.env["res.users"].search([("display_name", "ilike", other_phone)])
        self.assertIn(friend, found)

    def test_friend_search_view_filter_domain_includes_phone(self):
        view = self.env.ref("zi_bondhu_app.view_friend_users_search")
        self.assertIn("friend_phone", view.arch_db)
        self.assertIn("filter_domain", view.arch_db)
        self.assertIn("login", view.arch_db)
