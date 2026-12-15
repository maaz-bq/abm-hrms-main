# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo.tests import common, tagged
from odoo.tests.common import HttpCase, JsonRpcException

from odoo.addons.zi_bondhu_app.friend_helpdesk_api import assign_friend_ticket_to_me
from odoo.addons.zi_bondhu_app.tests.common import unique_login, unique_phone


@tagged("post_install", "-at_install", "zi_bondhu_app")
class TestFriendSessionRpc(HttpCase):
    """JSON-RPC Friend methods authenticate via session_id after login_friend."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.password = "friend-session-pass"
        cls.login = unique_login("session.friend")
        cls.phone = unique_phone()
        country = cls.env.ref("base.bd") or cls.env.company.country_id
        cls.division = cls.env["division"].create(
            {"name": "Session Div", "country_id": country.id}
        )
        cls.district = cls.env["district"].create(
            {
                "name": "Session Dist",
                "division_id": cls.division.id,
                "country_id": country.id,
            }
        )
        cls.thana = cls.env["district.thana"].create(
            {
                "name": "Session Thana",
                "district_id": cls.district.id,
                "division_id": cls.division.id,
                "country_id": country.id,
            }
        )
        cls.technician = cls.env["res.users"].create(
            {
                "name": "Session Friend Technician",
                "login": cls.login,
                "password": cls.password,
                "groups_id": [(6, 0, [cls.env.ref("base.group_portal").id])],
                "is_technician": True,
                "is_approved": True,
                "friend_phone": cls.phone,
                "firebase_device_id": "device-session-friend-001",
                "division_id": cls.division.id,
                "district_id": cls.district.id,
                "upazila_id": cls.thana.id,
            }
        )
        cls.db_name = cls.env.cr.dbname

    def _jsonrpc_common(self, method, args):
        return self.make_jsonrpc_request(
            "/jsonrpc",
            {
                "service": "common",
                "method": method,
                "args": args,
            },
        )

    def _login_friend_session(self):
        result = self._jsonrpc_common(
            "login_friend",
            [
                self.db_name,
                self.login,
                self.password,
                "fcm-session-token",
                None,
                "device-session-friend-001",
            ],
        )
        self.assertTrue(result.get("uid"))
        self.assertEqual(result["uid"], self.technician.id)
        self.assertIn("session_id", self.opener.cookies)
        return result

    def test_session_profile_without_password(self):
        self._login_friend_session()
        profile = self._jsonrpc_common("get_friend_profile", [])
        self.assertEqual(profile["id"], self.technician.id)
        self.assertTrue(profile.get("is_technician"))

    def test_session_required_without_login(self):
        with self.assertRaises(JsonRpcException):
            self._jsonrpc_common("get_friend_profile", [])

    def test_legacy_auth_triplet_rejected_on_jsonrpc(self):
        """Body uid/password alone must not authenticate session methods."""
        with self.assertRaises(JsonRpcException):
            self._jsonrpc_common(
                "get_friend_profile",
                [self.db_name, self.technician.id, self.password],
            )

    def test_assign_friend_ticket_to_me_session(self):
        ticket = self.env["helpdesk.ticket"].create(
            {
                "name": "Session assign ticket",
                "description": "<p>Test</p>",
                "user_id": False,
                "division_id": self.division.id,
                "district_id": self.district.id,
                "upazila_id": self.thana.id,
            }
        )
        self._login_friend_session()
        result = self._jsonrpc_common("assign_friend_ticket_to_me", [ticket.id])
        self.assertTrue(result["success"])
        self.assertEqual(result["ticket_id"], ticket.id)
        self.assertEqual(result["user_id"], self.technician.id)
        ticket.invalidate_recordset()
        self.assertEqual(ticket.user_id, self.technician)


@tagged("post_install", "-at_install", "zi_bondhu_app")
class TestAssignFriendTicketApi(common.TransactionCase):
    def test_assign_friend_ticket_api_direct(self):
        password = "assign-api-pass"
        login = unique_login("assign.api")
        country = self.env.ref("base.bd") or self.env.company.country_id
        division = self.env["division"].create(
            {"name": "Assign API Div", "country_id": country.id}
        )
        district = self.env["district"].create(
            {
                "name": "Assign API Dist",
                "division_id": division.id,
                "country_id": country.id,
            }
        )
        thana = self.env["district.thana"].create(
            {
                "name": "Assign API Thana",
                "district_id": district.id,
                "division_id": division.id,
                "country_id": country.id,
            }
        )
        technician = self.env["res.users"].create(
            {
                "name": "Assign API Tech",
                "login": login,
                "password": password,
                "groups_id": [(6, 0, [self.env.ref("base.group_portal").id])],
                "is_technician": True,
                "is_approved": True,
                "division_id": division.id,
                "district_id": district.id,
                "upazila_id": thana.id,
            }
        )
        ticket = self.env["helpdesk.ticket"].create(
            {
                "name": "Assign API ticket",
                "description": "<p>Test</p>",
                "user_id": False,
                "division_id": division.id,
                "district_id": district.id,
                "upazila_id": thana.id,
            }
        )
        env = self.env(user=technician)
        result = assign_friend_ticket_to_me(env, ticket.id)
        self.assertTrue(result["success"])
        self.assertEqual(ticket.user_id, technician)
