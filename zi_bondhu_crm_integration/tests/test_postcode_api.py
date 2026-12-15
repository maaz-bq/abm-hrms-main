# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestFriendCrmPostcodeApi(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.crm_group = cls.env.ref(
            "zi_bondhu_crm_integration.group_friend_crm_integration"
        )
        cls.country = cls.env.ref("base.bd") or cls.env.ref("base.main_company").country_id
        cls.division = cls.env["division"].create(
            {"name": "CRM Test Division", "country_id": cls.country.id}
        )
        cls.district = cls.env["district"].create(
            {
                "name": "CRM Test District",
                "division_id": cls.division.id,
                "country_id": cls.country.id,
            }
        )
        cls.thana = cls.env["district.thana"].create(
            {
                "name": "CRM Test Thana",
                "district_id": cls.district.id,
                "division_id": cls.division.id,
                "country_id": cls.country.id,
            }
        )
        cls.postcode = cls.env["postcode"].create(
            {
                "name": "9999",
                "thana_id": cls.thana.id,
                "district_id": cls.district.id,
                "division_id": cls.division.id,
                "country_id": cls.country.id,
            }
        )
        cls.portal_user = cls.env["res.users"].create(
            {
                "name": "Call Center Postcodes",
                "login": "callcenter.postcodes@example.com",
                "groups_id": [(6, 0, [cls.crm_group.id])],
            }
        )
        cls.api = cls.env["friend.crm.integration"].with_user(cls.portal_user)

    def test_list_postcodes_returns_location_fields(self):
        result = self.api.list_postcodes({})
        postcode_ids = [row["postcode_id"] for row in result["postcodes"]]
        self.assertIn(self.postcode.id, postcode_ids)
        row = next(
            item for item in result["postcodes"] if item["postcode_id"] == self.postcode.id
        )
        self.assertEqual(row["name"], "9999")
        self.assertEqual(row["thana_id"], self.thana.id)
        self.assertEqual(row["thana"], "CRM Test Thana")
        self.assertEqual(row["district_id"], self.district.id)
        self.assertEqual(row["district"], "CRM Test District")
        self.assertEqual(row["division_id"], self.division.id)
        self.assertEqual(row["division"], "CRM Test Division")

    def test_list_postcodes_search(self):
        result = self.api.list_postcodes({"search": "9999"})
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["postcodes"][0]["postcode_id"], self.postcode.id)

    def test_list_postcodes_filter_by_thana_id(self):
        result = self.api.list_postcodes({"thana_id": self.thana.id})
        postcode_ids = [row["postcode_id"] for row in result["postcodes"]]
        self.assertIn(self.postcode.id, postcode_ids)

    def test_list_postcodes_filter_by_thana_name(self):
        result = self.api.list_postcodes({"thana": "CRM Test Thana"})
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["postcodes"][0]["postcode_id"], self.postcode.id)

    def test_list_postcodes_rejects_invalid_thana(self):
        with self.assertRaises(UserError):
            self.api.list_postcodes({"thana": "Missing Thana"})
