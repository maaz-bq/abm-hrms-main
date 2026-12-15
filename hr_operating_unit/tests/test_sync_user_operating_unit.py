# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import Command
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestSyncUserOperatingUnit(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env["res.company"].create({"name": "OU Sync Co"})
        cls.env.user.company_ids = [Command.link(cls.company.id)]

        cls.ou_target, cls.ou_acting = cls.env["operating.unit"].create(
            [
                {
                    "name": "Target OU",
                    "code": "OUSYNC-TGT",
                    "company_id": cls.company.id,
                    "partner_id": cls.company.partner_id.id,
                },
                {
                    "name": "Acting OU",
                    "code": "OUSYNC-ACT",
                    "company_id": cls.company.id,
                    "partner_id": cls.company.partner_id.id,
                },
            ]
        )
        # The user pressing the button sits in a different operating unit than
        # the user the employee is created for.
        cls.env.user.default_operating_unit_id = cls.ou_acting

        cls.target_user = cls.env["res.users"].create(
            {
                "name": "Target User",
                "login": "ou-sync-target",
                "company_id": cls.company.id,
                "company_ids": [Command.set([cls.company.id])],
                "assigned_operating_unit_ids": [Command.set([cls.ou_target.id])],
                "default_operating_unit_id": cls.ou_target.id,
            }
        )

    def test_create_employee_uses_target_user_operating_unit(self):
        self.target_user.with_company(self.company).action_create_employee()

        employee = self.env["hr.employee"].search([("user_id", "=", self.target_user.id)])
        self.assertEqual(len(employee), 1)
        self.assertEqual(employee.default_operating_unit_id, self.ou_target)
        self.assertEqual(employee.operating_unit_ids, self.ou_target)
        self.assertNotIn(self.ou_acting, employee.operating_unit_ids)

    def test_onchange_user_syncs_operating_unit(self):
        employee = self.env["hr.employee"].with_company(self.company).new({"name": "Draft"})
        employee.user_id = self.target_user
        employee._onchange_user()

        self.assertEqual(employee.default_operating_unit_id, self.ou_target)
        # Values read back from an onchange are NewId-wrapped, compare origins.
        self.assertEqual(employee.operating_unit_ids._origin, self.ou_target)

    def test_sync_user_without_user_keeps_defaults(self):
        vals = self.env["hr.employee"]._sync_user(self.env["res.users"])

        self.assertNotIn("operating_unit_ids", vals)
        self.assertNotIn("default_operating_unit_id", vals)
