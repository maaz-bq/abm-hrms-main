# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.zi_bondhu_app.friend_locations_api import (
    list_friend_companies,
    list_friend_divisions,
)


@tagged("post_install", "-at_install")
class TestFriendLocationsApiLang(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        country = cls.env.ref("base.bd") or cls.env.ref("base.main_company").country_id
        cls.division = cls.env["division"].create(
            {"name": "Mobile API Division", "country_id": country.id}
        )
        bn_lang = cls.env["res.lang"].search([("code", "=", "bn_IN")], limit=1)
        if not bn_lang:
            bn_lang = cls.env["res.lang"].create(
                {
                    "name": "Bengali (India)",
                    "code": "bn_IN",
                    "iso_code": "bn_IN",
                    "url_code": "bn",
                }
            )
        cls.division.with_context(lang="bn_IN").write({"name": "মোবাইল বিভাগ"})

    def test_list_friend_companies(self):
        rows = list_friend_companies(self.env.cr.dbname)
        self.assertTrue(any(item["id"] == self.env.company.id for item in rows))
        row = next(item for item in rows if item["id"] == self.env.company.id)
        self.assertEqual(row["name"], self.env.company.name)

    def test_list_friend_divisions_without_lang(self):
        rows = list_friend_divisions(self.env.cr.dbname)
        row = next(item for item in rows if item["id"] == self.division.id)
        self.assertEqual(row["name"], "Mobile API Division")

    def test_list_friend_divisions_with_lang(self):
        rows = list_friend_divisions(self.env.cr.dbname, lang="bn_IN")
        row = next(item for item in rows if item["id"] == self.division.id)
        self.assertEqual(row["name"], "মোবাইল বিভাগ")
