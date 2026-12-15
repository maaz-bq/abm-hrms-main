# -*- coding: utf-8 -*-

from odoo import Command
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestEmployeeNameSearch(TransactionCase):
    """Employees without HR rights are rerouted to hr.employee.public."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.employee = cls.env["hr.employee"].create(
            {
                "name": "Badge Search Employee",
                "identification_id": "BADGE-4242",
            }
        )
        cls.internal_user = cls.env["res.users"].create(
            {
                "name": "Plain Internal",
                "login": "abm-plain-internal",
                "groups_id": [Command.set([cls.env.ref("base.group_user").id])],
            }
        )

    def test_name_search_by_badge_as_internal_user(self):
        result = (
            self.env["hr.employee"]
            .with_user(self.internal_user)
            .name_search("BADGE-4242")
        )

        self.assertIn(self.employee.id, [record_id for record_id, _name in result])

    def test_name_search_without_term_as_internal_user(self):
        # Opening an employee dropdown searches with an empty term.
        result = self.env["hr.employee"].with_user(self.internal_user).name_search("")

        self.assertIn(self.employee.id, [record_id for record_id, _name in result])

    def test_badge_number_readable_on_public_profile(self):
        public = (
            self.env["hr.employee.public"]
            .with_user(self.internal_user)
            .browse(self.employee.id)
        )

        self.assertEqual(public.identification_id, "BADGE-4242")
