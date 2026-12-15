# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.zi_bondhu_app.tests.common import unique_login, unique_phone

from ..friend_service_order_api import list_friend_service_order_lines


@tagged("post_install", "-at_install", "zi_bondhu_service_order")
class TestFriendServiceOrderLinesLang(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        bn_lang = cls.env["res.lang"].with_context(active_test=False).search(
            [("code", "=", "bn_IN")], limit=1
        )
        if not bn_lang:
            bn_lang = cls.env["res.lang"].create(
                {
                    "name": "Bengali (India)",
                    "code": "bn_IN",
                    "iso_code": "bn_IN",
                    "url_code": "bn",
                }
            )
        elif not bn_lang.active:
            bn_lang.active = True
        cls.bn_lang = bn_lang

        cls.partner = cls.env["res.partner"].create({"name": "SOR Lang Customer"})
        cls.spare = cls.env["product.product"].create(
            {
                "name": "SOR Lang Spare EN",
                "list_price": 100.0,
                "sale_ok": True,
                "service_ok": True,
                "type": "consu",
            }
        )
        cls.spare.with_context(lang="bn_IN").write({"name": "SOR ল্যাং স্পেয়ার"})
        login = unique_login("scr.lang.friend")
        cls.friend = cls.env["res.users"].with_context(no_reset_password=True).create(
            {
                "name": "SOR Lang Friend",
                "login": login,
                "email": login,
                "password": "scr-lang-pass",
                "groups_id": [(6, 0, [cls.env.ref("base.group_portal").id])],
                "share": True,
                "is_technician": True,
                "is_approved": True,
                "phone": unique_phone(),
            }
        )
        cls.ticket = cls.env["helpdesk.ticket"].create(
            {
                "name": "SOR Lang Ticket",
                "description": "<p>SOR Lang</p>",
                "partner_id": cls.partner.id,
                "user_id": cls.friend.id,
                "company_id": cls.env.company.id,
            }
        )
        cls.order = cls.env["friend.service.order"].sudo().create(
            {
                "payer_type": "customer",
                "ticket_id": cls.ticket.id,
                "partner_id": cls.partner.id,
                "technician_id": cls.friend.id,
                "company_id": cls.env.company.id,
                "line_ids": [
                    (
                        0,
                        0,
                        {
                            "product_id": cls.spare.id,
                            "quantity": 1.0,
                            "price_unit": 100.0,
                            "line_type": "paid_spare_part",
                        },
                    )
                ],
            }
        )

    def test_list_lines_defaults_to_bn_in_when_lang_omitted(self):
        env = self.env(user=self.friend)
        result = list_friend_service_order_lines(env, self.order.id)
        self.assertEqual(result["lang"], "bn_IN")
        self.assertEqual(result["lines"][0]["product_name"], "SOR ল্যাং স্পেয়ার")

    def test_list_lines_translates_product_name_for_bn_in(self):
        env = self.env(user=self.friend)
        result = list_friend_service_order_lines(env, self.order.id, lang="bn_IN")
        self.assertTrue(result["success"])
        self.assertEqual(result["lang"], "bn_IN")
        self.assertEqual(result["lines"][0]["product_name"], "SOR ল্যাং স্পেয়ার")
        self.assertEqual(result["lines"][0]["name"], "SOR ল্যাং স্পেয়ার")

    def test_list_lines_accepts_lang_options_object(self):
        env = self.env(user=self.friend)
        result = list_friend_service_order_lines(
            env, self.order.id, lang={"lang": "bn_IN"}
        )
        self.assertEqual(result["lang"], "bn_IN")
        self.assertEqual(result["lines"][0]["product_name"], "SOR ল্যাং স্পেয়ার")

    def test_list_lines_en_us_keeps_english(self):
        env = self.env(user=self.friend)
        result = list_friend_service_order_lines(env, self.order.id, lang="en_US")
        self.assertEqual(result["lang"], "en_US")
        self.assertEqual(
            result["lines"][0]["product_name"],
            self.spare.with_context(lang="en_US").display_name,
        )

    def test_list_lines_rejects_unknown_or_inactive_lang(self):
        env = self.env(user=self.friend)
        with self.assertRaises(UserError):
            list_friend_service_order_lines(env, self.order.id, lang="xx_YY")
        # en_IN exists on many DBs but is inactive — not in get_installed().
        with self.assertRaises(UserError):
            list_friend_service_order_lines(env, self.order.id, lang="en_IN")
