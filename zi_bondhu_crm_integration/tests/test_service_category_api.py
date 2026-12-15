# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestFriendCrmServiceCategoryApi(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.crm_group = cls.env.ref(
            "zi_bondhu_crm_integration.group_friend_crm_integration"
        )
        cls.category_new = cls.env["helpdesk.ticket.category"].create(
            {"name": "CRM Category New", "sequence": 10}
        )
        cls.category_repair = cls.env["helpdesk.ticket.category"].create(
            {"name": "CRM Category Repair", "sequence": 20}
        )
        cls.portal_user = cls.env["res.users"].create(
            {
                "name": "Call Center Categories",
                "login": "callcenter.categories@example.com",
                "groups_id": [(6, 0, [cls.crm_group.id])],
            }
        )
        cls.api = cls.env["friend.crm.integration"].with_user(cls.portal_user)

    def test_list_service_categories(self):
        result = self.api.list_service_categories({})
        category_ids = [row["category_id"] for row in result["categories"]]
        self.assertIn(self.category_new.id, category_ids)
        self.assertIn(self.category_repair.id, category_ids)
        row = next(
            item
            for item in result["categories"]
            if item["category_id"] == self.category_repair.id
        )
        self.assertEqual(row["category_name"], "CRM Category Repair")
        self.assertIn("service_fee_applicable", row)
        self.assertIn("service_fee_paid_by_company", row)
        self.assertFalse(row["service_fee_paid_by_company"])
        self.assertIn("service_fee_product_id", row)
        self.assertIn("sequence", row)

    def test_list_service_categories_search(self):
        result = self.api.list_service_categories({"search": "Repair"})
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["categories"][0]["category_id"], self.category_repair.id)
