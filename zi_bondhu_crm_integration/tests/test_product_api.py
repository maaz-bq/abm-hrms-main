# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestFriendCrmProductApi(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.crm_group = cls.env.ref(
            "zi_bondhu_crm_integration.group_friend_crm_integration"
        )
        cls.category = cls.env["product.category"].create(
            {"name": "CRM Product Category"}
        )
        cls.service_product = cls.env["product.product"].create(
            {
                "name": "CRM Repair Service",
                "type": "service",
                "service_ok": True,
                "sale_ok": True,
                "list_price": 150.0,
                "default_code": "CRM-REP-01",
                "categ_id": cls.category.id,
            }
        )
        cls.hidden_product = cls.env["product.product"].create(
            {
                "name": "CRM Hidden Product",
                "type": "service",
                "service_ok": False,
                "sale_ok": True,
                "list_price": 10.0,
            }
        )
        cls.portal_user = cls.env["res.users"].create(
            {
                "name": "Call Center Products",
                "login": "callcenter.products@example.com",
                "groups_id": [(6, 0, [cls.crm_group.id])],
            }
        )
        cls.api = cls.env["friend.crm.integration"].with_user(cls.portal_user)

    def test_list_products_includes_service_ok_only(self):
        result = self.api.list_products({})
        product_ids = [row["product_id"] for row in result["products"]]
        self.assertIn(self.service_product.id, product_ids)
        self.assertNotIn(self.hidden_product.id, product_ids)

    def test_list_products_search(self):
        result = self.api.list_products({"search": "CRM-REP"})
        self.assertEqual(result["count"], 1)
        row = result["products"][0]
        self.assertEqual(row["product_id"], self.service_product.id)
        self.assertEqual(row["default_code"], "CRM-REP-01")
        self.assertEqual(row["list_price"], 150.0)
        self.assertEqual(row["category_id"], self.category.id)
        self.assertTrue(row["service_ok"])

    def test_list_products_filter_category(self):
        result = self.api.list_products({"category_id": self.category.id})
        product_ids = [row["product_id"] for row in result["products"]]
        self.assertIn(self.service_product.id, product_ids)
        self.assertTrue(
            all(row["category_id"] == self.category.id for row in result["products"])
        )
