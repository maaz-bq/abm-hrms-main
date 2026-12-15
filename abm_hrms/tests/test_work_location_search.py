# -*- coding: utf-8 -*-

from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestWorkLocationSearch(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.location = cls.env["hr.work.location"].create(
            {
                "name": "Factory Floor",
                "location_code": "WBL076",
                "address_id": cls.env.company.partner_id.id,
            }
        )

    def test_name_search_by_location_code(self):
        result = self.env["hr.work.location"].name_search("WBL076")

        self.assertIn(self.location.id, [record_id for record_id, _name in result])

    def test_search_by_location_code(self):
        found = self.env["hr.work.location"].search(
            [("location_code", "=", "WBL076")]
        )

        self.assertIn(self.location, found)
