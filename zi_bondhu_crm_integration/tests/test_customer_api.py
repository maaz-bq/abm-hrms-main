# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestFriendCrmCustomerApi(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.crm_group = cls.env.ref(
            "zi_bondhu_crm_integration.group_friend_crm_integration"
        )
        cls.portal_user = cls.env["res.users"].create(
            {
                "name": "Call Center Portal Customers",
                "login": "callcenter.customers@example.com",
                "groups_id": [(6, 0, [cls.crm_group.id])],
            }
        )
        cls.api = cls.env["friend.crm.integration"].with_user(cls.portal_user)
        cls.customer = cls.env["res.partner"].create(
            {
                "name": "Listed Customer",
                "mobile": "01711112222",
                "street": "House 10",
                "customer_rank": 1,
            }
        )

    def test_get_customer_by_mobile(self):
        result = self.api.get_customer_by_mobile({"mobile_number": "01711112222"})
        self.assertTrue(result["success"])
        self.assertEqual(result["partner_id"], self.customer.id)
        self.assertEqual(result["customer_name"], "Listed Customer")
        self.assertEqual(result["full_address"], "House 10")

    def test_get_customer_by_mobile_not_found(self):
        with self.assertRaises(UserError):
            self.api.get_customer_by_mobile({"mobile_number": "01999999999"})

    def test_list_customers_includes_customer(self):
        result = self.api.list_customers({})
        self.assertTrue(result["success"])
        partner_ids = [row["partner_id"] for row in result["customers"]]
        self.assertIn(self.customer.id, partner_ids)

    def test_list_customers_search(self):
        result = self.api.list_customers({"search": "Listed Customer"})
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["customers"][0]["partner_id"], self.customer.id)

    def test_list_customers_excludes_mobile_only_contacts(self):
        mobile_only = self.env["res.partner"].create(
            {
                "name": "Mobile Only Contact",
                "mobile": "01733334444",
                "customer_rank": 0,
            }
        )
        result = self.api.list_customers({"search": "Mobile Only Contact"})
        partner_ids = [row["partner_id"] for row in result["customers"]]
        self.assertNotIn(mobile_only.id, partner_ids)

    def test_get_customer_by_mobile_excludes_non_customers(self):
        self.env["res.partner"].create(
            {
                "name": "Technician With Mobile",
                "mobile": "01755556666",
                "customer_rank": 0,
            }
        )
        with self.assertRaises(UserError):
            self.api.get_customer_by_mobile({"mobile_number": "01755556666"})
