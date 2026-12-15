# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import base64

from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import HttpCase, TransactionCase

from odoo.addons.zi_bondhu_app.friend_catalog_api import (
    list_friend_product_categories,
    list_friend_products,
    search_friend_products,
)
from odoo.addons.zi_bondhu_app.friend_media import (
    KIND_CATALOG_PRODUCT,
    mint_catalog_media_token,
    verify_catalog_media_token,
)

TINY_PNG_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


@tagged("post_install", "-at_install")
class TestFriendCatalogApi(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.group = cls.env.ref("zi_bondhu_app.group_friend_helpdesk_technician")
        cls.technician = cls.env["res.users"].create(
            {
                "name": "Catalog Technician",
                "login": "catalog.tech@example.com",
                "groups_id": [(6, 0, [cls.group.id])],
                "is_technician": True,
                "is_approved": True,
            }
        )
        cls.category = cls.env["product.category"].create({"name": "Catalog Cat"})
        cls.product = cls.env["product.product"].create(
            {
                "name": "Catalog Service Product",
                "type": "service",
                "service_ok": True,
                "sale_ok": True,
                "list_price": 150.0,
                "categ_id": cls.category.id,
            }
        )
        cls.product.write({"image_1920": TINY_PNG_B64})
        cls.other_product = cls.env["product.product"].create(
            {
                "name": "Hidden Stock Product",
                "type": "consu",
                "service_ok": False,
                "sale_ok": True,
            }
        )

    def test_list_friend_products_returns_image_url(self):
        env = self.env(user=self.technician)
        result = list_friend_products(env)
        self.assertTrue(result["success"])
        row = next(item for item in result["products"] if item["id"] == self.product.id)
        self.assertEqual(row["list_price"], 150.0)
        self.assertEqual(row["categ_id"], self.category.id)
        self.assertIn("convenience_ok", row)
        self.assertFalse(row["convenience_ok"])
        self.assertIn("/friend/media/product/", row["image_128"]["url"])
        self.assertNotIn("expires_at", row["image_128"])
        product_ids = {item["id"] for item in result["products"]}
        self.assertIn(self.product.id, product_ids)
        self.assertNotIn(self.other_product.id, product_ids)

    def test_search_friend_products_returns_convenience_ok(self):
        convenience = self.env["product.product"].create(
            {
                "name": "Convenience Service",
                "type": "service",
                "service_ok": True,
                "convenience_ok": True,
                "list_price": 0.0,
            }
        )
        env = self.env(user=self.technician)
        result = search_friend_products(env, "Convenience Service")
        row = next(item for item in result["products"] if item["id"] == convenience.id)
        self.assertTrue(row["convenience_ok"])

    def test_list_friend_products_filters_by_category(self):
        other_category = self.env["product.category"].create({"name": "Other Cat"})
        other = self.env["product.product"].create(
            {
                "name": "Other Category Product",
                "type": "service",
                "service_ok": True,
                "sale_ok": True,
                "categ_id": other_category.id,
            }
        )
        env = self.env(user=self.technician)
        result = list_friend_products(env, options={"category_id": self.category.id})
        product_ids = {item["id"] for item in result["products"]}
        self.assertIn(self.product.id, product_ids)
        self.assertNotIn(other.id, product_ids)
        self.assertEqual(result["category_id"], self.category.id)

    def test_search_friend_products_filters_by_category(self):
        other_category = self.env["product.category"].create({"name": "Search Other Cat"})
        self.env["product.product"].create(
            {
                "name": "Catalog Service Product Duplicate",
                "type": "service",
                "service_ok": True,
                "sale_ok": True,
                "categ_id": other_category.id,
            }
        )
        env = self.env(user=self.technician)
        result = search_friend_products(
            env,
            "Catalog Service",
            options={"category_id": self.category.id},
        )
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["products"][0]["id"], self.product.id)
        self.assertEqual(result["category_id"], self.category.id)

    def test_list_friend_products_with_lang_and_category(self):
        env = self.env(user=self.technician)
        result = list_friend_products(
            env,
            options={"category_id": self.category.id, "lang": "en_US"},
        )
        self.assertEqual(result["category_id"], self.category.id)
        product_ids = {item["id"] for item in result["products"]}
        self.assertIn(self.product.id, product_ids)

        env = self.env(user=self.technician)
        result = search_friend_products(env, "Catalog Service")
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["products"][0]["id"], self.product.id)

    def test_search_requires_term(self):
        env = self.env(user=self.technician)
        with self.assertRaises(UserError):
            search_friend_products(env, "")

    def test_list_friend_product_categories(self):
        env = self.env(user=self.technician)
        result = list_friend_product_categories(env)
        self.assertTrue(result["success"])
        row = next(item for item in result["categories"] if item["id"] == self.category.id)
        self.assertEqual(row["name"], self.category.name)
        if "sequence" in self.category._fields:
            self.assertIn("sequence", row)

    def _ensure_bn_in_lang(self):
        bn_lang = self.env["res.lang"].search([("code", "=", "bn_IN")], limit=1)
        if bn_lang:
            if not bn_lang.active:
                bn_lang.active = True
            return bn_lang
        return self.env["res.lang"].create(
            {
                "name": "Bengali (India)",
                "code": "bn_IN",
                "iso_code": "bn_IN",
                "url_code": "bn",
            }
        )

    def test_list_friend_product_categories_respects_lang(self):
        """Category API must return translated name, not stored English complete_name."""
        self._ensure_bn_in_lang()
        self.category.with_context(lang="en_US").write({"name": "Catalog Cat"})
        self.category.with_context(lang="bn_IN").write({"name": "ক্যাটাগরি পরীক্ষা"})
        # Force stored complete_name to stay English (the bug path).
        self.category.invalidate_recordset()
        self.assertEqual(
            self.category.with_context(lang="bn_IN").display_name,
            self.category.complete_name,
        )

        env = self.env(user=self.technician)
        result = list_friend_product_categories(env, options={"lang": "bn_IN"})
        row = next(item for item in result["categories"] if item["id"] == self.category.id)
        self.assertEqual(row["name"], "ক্যাটাগরি পরীক্ষা")
        self.assertNotEqual(row["name"], self.category.complete_name)

        result_en = list_friend_product_categories(env, options={"lang": "en_US"})
        row_en = next(
            item for item in result_en["categories"] if item["id"] == self.category.id
        )
        self.assertEqual(row_en["name"], "Catalog Cat")

    def test_list_friend_product_categories_lang_builds_parent_path(self):
        self._ensure_bn_in_lang()
        parent = self.env["product.category"].create({"name": "Parent Cat"})
        child = self.env["product.category"].create(
            {"name": "Child Cat", "parent_id": parent.id}
        )
        parent.with_context(lang="bn_IN").write({"name": "প্যারেন্ট"})
        child.with_context(lang="bn_IN").write({"name": "চাইল্ড"})

        env = self.env(user=self.technician)
        result = list_friend_product_categories(env, options={"lang": "bn_IN"})
        row = next(item for item in result["categories"] if item["id"] == child.id)
        self.assertEqual(row["name"], "প্যারেন্ট / চাইল্ড")
        self.assertNotEqual(row["name"], child.complete_name)

    def test_list_friend_products_categ_name_respects_lang(self):
        self._ensure_bn_in_lang()
        self.category.with_context(lang="bn_IN").write({"name": "সার্ভিস ক্যাটাগরি"})
        env = self.env(user=self.technician)
        result = list_friend_products(
            env, options={"category_id": self.category.id, "lang": "bn_IN"}
        )
        row = next(item for item in result["products"] if item["id"] == self.product.id)
        self.assertEqual(row["categ_name"], "সার্ভিস ক্যাটাগরি")
        self.assertNotEqual(row["categ_name"], self.category.complete_name)

    def test_catalog_token_does_not_expire(self):
        token = mint_catalog_media_token(
            self.env,
            kind=KIND_CATALOG_PRODUCT,
            res_id=self.product.id,
            field="image_128",
        )
        res_id, field = verify_catalog_media_token(
            self.env,
            token,
            expected_kind=KIND_CATALOG_PRODUCT,
            expected_res_id=self.product.id,
            expected_field="image_128",
        )
        self.assertEqual(res_id, self.product.id)
        self.assertEqual(field, "image_128")


@tagged("post_install", "-at_install")
class TestFriendCatalogMediaHttp(HttpCase):
    def setUp(self):
        super().setUp()
        self.group = self.env.ref("zi_bondhu_app.group_friend_helpdesk_technician")
        self.technician = self.env["res.users"].create(
            {
                "name": "Catalog HTTP Technician",
                "login": "catalog.http@example.com",
                "groups_id": [(6, 0, [self.group.id])],
                "is_technician": True,
                "is_approved": True,
            }
        )
        self.product = self.env["product.product"].create(
            {
                "name": "HTTP Catalog Product",
                "type": "service",
                "service_ok": True,
                "sale_ok": True,
            }
        )
        self.product.write({"image_1920": TINY_PNG_B64})

    def test_product_image_url_downloads_bytes(self):
        env = self.env(user=self.technician)
        result = list_friend_products(env)
        row = next(item for item in result["products"] if item["id"] == self.product.id)
        response = self.url_open(row["image_128"]["url"])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, base64.b64decode(TINY_PNG_B64))
