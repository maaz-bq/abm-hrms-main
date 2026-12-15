# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import common, tagged


@tagged("post_install", "-at_install")
class TestFriendHelpdeskAssignment(common.TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.helpdesk_group = cls.env.ref(
            "zi_bondhu_app.group_friend_helpdesk_technician"
        )
        cls.technician = cls.env["res.users"].create(
            {
                "name": "Assign Technician",
                "login": "assign.technician@example.com",
                "password": "assign-tech-pass",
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
        cls.stage_new = cls.env.ref("helpdesk_mgmt.helpdesk_ticket_stage_new")
        cls.stage_assigned = cls.env.ref(
            "zi_bondhu_app.helpdesk_ticket_stage_assigned"
        )
        cls.stage_in_progress = cls.env.ref(
            "helpdesk_mgmt.helpdesk_ticket_stage_in_progress"
        )
        cls.stage_awaiting = cls.env.ref(
            "helpdesk_mgmt.helpdesk_ticket_stage_awaiting"
        )
        cls.team = cls.env["helpdesk.ticket.team"].create(
            {
                "name": "Friend Field Team",
                "alias_name": "friend-field-team",
            }
        )
        country = cls.env.ref("base.bd") or cls.env.ref("base.main_company").country_id
        cls.division = cls.env["division"].create(
            {"name": "Assign Division", "country_id": country.id}
        )
        cls.district = cls.env["district"].create(
            {
                "name": "Assign District",
                "division_id": cls.division.id,
                "country_id": country.id,
            }
        )
        cls.upazila = cls.env["district.thana"].create(
            {
                "name": "Assign Upazila",
                "district_id": cls.district.id,
                "division_id": cls.division.id,
                "country_id": country.id,
            }
        )
        cls.technician.write(
            {
                "division_id": cls.division.id,
                "district_id": cls.district.id,
                "upazila_id": cls.upazila.id,
                "firebase_device_token": "assign-test-token",
            }
        )
        cls.ticket = cls.env["helpdesk.ticket"].create(
            {
                "name": "Assignment test",
                "description": "<p>Test</p>",
                "team_id": cls.team.id,
                "division_id": cls.division.id,
                "district_id": cls.district.id,
                "upazila_id": cls.upazila.id,
            }
        )

    def setUp(self):
        super().setUp()
        self.ticket.invalidate_recordset()
        self.ticket.write(
            {
                "user_id": False,
                "stage_id": self.stage_new.id,
            }
        )

    def test_internal_user_can_assign_friend_technician(self):
        ticket = self.ticket.with_user(self.env.ref("base.user_admin"))
        ticket.write({"stage_id": self.stage_in_progress.id})
        ticket.write({"user_id": self.technician.id})
        self.assertEqual(ticket.user_id, self.technician)
        self.assertEqual(ticket.stage_id, self.stage_assigned)

    def test_internal_user_unassign_moves_to_awaiting(self):
        ticket = self.ticket.with_user(self.env.ref("base.user_admin"))
        ticket.write(
            {
                "user_id": self.technician.id,
                "stage_id": self.stage_in_progress.id,
            }
        )
        ticket.write({"user_id": False})
        self.assertFalse(ticket.user_id)
        self.assertEqual(ticket.stage_id, self.stage_awaiting)

    def test_friend_assignment_not_cleared_by_team_compute(self):
        self.ticket.write({"user_id": self.technician.id})
        self.ticket.invalidate_recordset(["user_id"])
        self.ticket._compute_user_id()
        self.assertEqual(self.ticket.user_id, self.technician)

    def test_friend_technician_can_assign_to_me(self):
        ticket = self.ticket.with_user(self.technician)
        self.assertFalse(ticket.user_id)
        ticket.assign_to_me()
        self.assertEqual(ticket.user_id, self.technician)
        self.assertEqual(ticket.stage_id, self.stage_assigned)

    def test_friend_technician_can_assign_to_me_across_company(self):
        company_b = self.env["res.company"].create({"name": "Assign Other Co"})
        self.technician.write(
            {
                "company_id": self.env.company.id,
                "company_ids": [Command.set([self.env.company.id])],
            }
        )
        self.ticket.write(
            {
                "stage_id": self.stage_awaiting.id,
                "company_id": company_b.id,
                "user_id": False,
            }
        )
        ticket = self.ticket.with_user(self.technician)
        ticket.assign_to_me()
        self.assertEqual(ticket.user_id, self.technician)
        self.assertEqual(ticket.stage_id, self.stage_assigned)

    def test_friend_technician_cannot_assign_to_me_when_already_assigned(self):
        other_technician = self.env["res.users"].create(
            {
                "name": "Other Assign Technician",
                "login": "other.assign.technician@example.com",
                "password": "other-assign-tech-pass",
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
            }
        )
        self.ticket.write(
            {
                "user_id": other_technician.id,
                "stage_id": self.stage_assigned.id,
            }
        )
        ticket = self.ticket.with_user(self.technician)
        with self.assertRaises(UserError):
            ticket.assign_to_me()

    def test_friend_technician_unassign_moves_to_awaiting(self):
        self.ticket.write(
            {"user_id": self.technician.id, "stage_id": self.stage_assigned.id}
        )
        ticket = self.ticket.with_user(self.technician)
        ticket.write({"user_id": False})
        self.assertFalse(ticket.user_id)
        self.assertEqual(ticket.stage_id, self.stage_awaiting)

    def test_internal_user_assign_to_me_moves_to_assigned(self):
        self.ticket.write({"stage_id": self.stage_new.id})
        ticket = self.ticket.with_user(self.env.ref("base.user_admin"))
        ticket.assign_to_me()
        self.assertEqual(ticket.user_id, self.env.ref("base.user_admin"))
        self.assertEqual(ticket.stage_id, self.stage_assigned)

    def test_approved_friend_visible_in_assignee_search(self):
        users = (
            self.env["res.users"]
            .with_user(self.env.ref("base.user_admin"))
            .search(
                [
                    "|",
                    ("share", "=", False),
                    "&",
                    "|",
                    ("is_technician", "=", True),
                    ("is_plumber", "=", True),
                    ("is_approved", "=", True),
                ]
            )
        )
        self.assertIn(self.technician, users)
