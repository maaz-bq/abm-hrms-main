# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import json

from odoo.tests import tagged
from odoo.tests.common import HttpCase

TINY_PNG_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)

NOMINEE_FIELDS = {
    "nominee_name": "Portal Nominee",
    "nominee_phone": "01719999999",
    "nominee_relation": "Spouse",
    "nominee_nid_number": "1666666666666",
    "nominee_nid_front": TINY_PNG_B64,
    "nominee_nid_back": TINY_PNG_B64,
}


@tagged("post_install", "-at_install")
class TestBondhuPortalSignup(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        country = cls.env.ref("base.bd") or cls.env.ref("base.main_company").country_id
        cls.division = cls.env["division"].create(
            {"name": "Portal Test Division", "country_id": country.id}
        )
        cls.district = cls.env["district"].create(
            {
                "name": "Portal Test District",
                "division_id": cls.division.id,
                "country_id": country.id,
            }
        )
        cls.thana = cls.env["district.thana"].create(
            {
                "name": "Portal Test Thana",
                "district_id": cls.district.id,
                "division_id": cls.division.id,
                "country_id": country.id,
            }
        )
        cls.postcode = cls.env["postcode"].create(
            {
                "name": "1212",
                "thana_id": cls.thana.id,
            }
        )

    def test_register_page_renders(self):
        response = self.url_open("/bondhu/register")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Become a ZI Bondhu", response.content)
        self.assertIn(b"bondhu_portal_content.js", response.content)
        self.assertIn(b"bondhu-lang-switcher", response.content)
        self.assertIn(b"bondhu-nominee-name", response.content)
        self.assertIn(b"bondhu-form-single", response.content)
        self.assertNotIn(b"bondhu-steps", response.content)

    def test_location_api_returns_divisions(self):
        response = self.url_open("/bondhu/register/data/divisions")
        self.assertEqual(response.status_code, 200)
        payload = json.loads(response.text)
        self.assertTrue(isinstance(payload, list))
        self.assertTrue(any(row["id"] == self.division.id for row in payload))
        # Legacy /api/ path kept for compatibility (ad blockers often block /api/).
        legacy = self.url_open("/bondhu/register/api/divisions")
        self.assertEqual(legacy.status_code, 200)
        self.assertEqual(json.loads(legacy.text), payload)

    def test_companies_api_returns_active_companies(self):
        for path in (
            "/bondhu/register/data/companies",
            "/bondhu/register/data/companies?lang=bn",
            "/bondhu/register/data/companies?lang=en",
            "/bondhu/register/api/companies?lang=bn",
        ):
            response = self.url_open(path)
            self.assertEqual(response.status_code, 200, path)
            payload = json.loads(response.text)
            self.assertTrue(isinstance(payload, list), path)
            self.assertTrue(
                any(row["id"] == self.env.company.id for row in payload),
                path,
            )
        self.assertIn(b"bondhu-company", self.url_open("/bondhu/register").content)

    def test_location_cascade_endpoints_data_and_legacy_api(self):
        """Portal dropdown chain + legacy /api/ aliases stay in sync."""
        pairs = [
            (
                "/bondhu/register/data/districts?division_id=%s" % self.division.id,
                "/bondhu/register/api/districts?division_id=%s" % self.division.id,
                self.district.id,
            ),
            (
                "/bondhu/register/data/upazilas?district_id=%s" % self.district.id,
                "/bondhu/register/api/upazilas?district_id=%s" % self.district.id,
                self.thana.id,
            ),
            (
                "/bondhu/register/data/postcodes?thana_id=%s" % self.thana.id,
                "/bondhu/register/api/postcodes?thana_id=%s" % self.thana.id,
                self.postcode.id,
            ),
        ]
        for data_path, api_path, expected_id in pairs:
            data_resp = self.url_open(data_path)
            api_resp = self.url_open(api_path)
            self.assertEqual(data_resp.status_code, 200, data_path)
            self.assertEqual(api_resp.status_code, 200, api_path)
            data_rows = json.loads(data_resp.text)
            api_rows = json.loads(api_resp.text)
            self.assertTrue(isinstance(data_rows, list), data_path)
            self.assertEqual(data_rows, api_rows, data_path)
            self.assertTrue(
                any(row["id"] == expected_id for row in data_rows),
                data_path,
            )

    def test_location_api_returns_translated_division_name(self):
        bn_lang = self.env["res.lang"].search([("code", "=", "bn_IN")], limit=1)
        if not bn_lang:
            bn_lang = self.env["res.lang"].create(
                {
                    "name": "Bengali (India)",
                    "code": "bn_IN",
                    "iso_code": "bn_IN",
                    "url_code": "bn",
                }
            )
        self.division.with_context(lang="bn_IN").write(
            {"name": "পোর্টাল পরীক্ষা বিভাগ"}
        )
        response = self.url_open("/bondhu/register/data/divisions?lang=bn")
        self.assertEqual(response.status_code, 200)
        payload = json.loads(response.text)
        row = next(item for item in payload if item["id"] == self.division.id)
        self.assertEqual(row["name"], "পোর্টাল পরীক্ষা বিভাগ")

    def test_location_api_without_lang_keeps_english_name(self):
        bn_lang = self.env["res.lang"].search([("code", "=", "bn_IN")], limit=1)
        if not bn_lang:
            self.env["res.lang"].create(
                {
                    "name": "Bengali (India)",
                    "code": "bn_IN",
                    "iso_code": "bn_IN",
                    "url_code": "bn",
                }
            )
        self.division.with_context(lang="bn_IN").write(
            {"name": "পোর্টাল পরীক্ষা বিভাগ"}
        )
        response = self.url_open("/bondhu/register/data/divisions")
        self.assertEqual(response.status_code, 200)
        payload = json.loads(response.text)
        row = next(item for item in payload if item["id"] == self.division.id)
        self.assertEqual(row["name"], "Portal Test Division")

    def test_portal_submit_application_pdf_download(self):
        payload = {
            "is_technician": True,
            "is_plumber": False,
            "name": "Portal PDF Test",
            "login": "portal.pdf.test@example.com",
            "password": "secret123",
            "phone": "+8801733333333",
            "nid_number": "1111111111111",
            "division_id": self.division.id,
            "district_id": self.district.id,
            "upazila_id": self.thana.id,
            "company_id": self.env.company.id,
            "firebase_device_id": "web-portal-pdf-device",
            "nid_front": TINY_PNG_B64,
            "nid_back": TINY_PNG_B64,
            **NOMINEE_FIELDS,
        }
        response = self.url_open(
            "/bondhu/register/submit",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        result = json.loads(response.text)
        pdf_response = self.url_open(result["application_pdf_url"])
        self.assertEqual(pdf_response.status_code, 200)
        self.assertIn(b"PDF", pdf_response.content[:8])
        self.assertEqual(
            pdf_response.headers.get("Content-Type"),
            "application/pdf",
        )

    def test_portal_submit_creates_pending_user(self):
        payload = {
            "friend_type": "technician",
            "name": "Portal Signup Test",
            "login": "portal.signup.test@example.com",
            "password": "secret123",
            "phone": "+8801711111111",
            "nid_number": "1234567890123",
            "division_id": self.division.id,
            "district_id": self.district.id,
            "upazila_id": self.thana.id,
            "company_id": self.env.company.id,
            "firebase_device_id": "web-portal-test-device",
            "nid_front": TINY_PNG_B64,
            "nid_back": TINY_PNG_B64,
            **NOMINEE_FIELDS,
        }
        response = self.url_open(
            "/bondhu/register/submit",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 200)
        result = json.loads(response.text)
        self.assertTrue(result["success"])
        self.assertIn("application_pdf_url", result)
        self.assertIn("token=", result["application_pdf_url"])
        self.assertTrue(
            result["application_pdf_url"].startswith(
                "/friend/media/portal/signup/"
            ),
            result["application_pdf_url"],
        )
        self.assertTrue(result["application_pdf_filename"].endswith(".pdf"))
        user = self.env["res.users"].browse(result["uid"])
        self.assertFalse(user.is_approved)
        self.assertTrue(user.is_technician)
        self.assertEqual(user.friend_nominee_name, "Portal Nominee")
        self.assertEqual(user.friend_nominee_phone, "01719999999")
        self.assertEqual(user.friend_nominee_relation, "Spouse")
        self.assertEqual(user.friend_nominee_nid_number, "1666666666666")

    def test_portal_submit_with_postcode(self):
        payload = {
            "friend_type": "technician",
            "name": "Portal Postcode Test",
            "login": "portal.postcode.test@example.com",
            "password": "secret123",
            "phone": "+8801722222222",
            "nid_number": "9876543210987",
            "division_id": self.division.id,
            "district_id": self.district.id,
            "upazila_id": self.thana.id,
            "company_id": self.env.company.id,
            "postcode_id": self.postcode.id,
            "firebase_device_id": "web-portal-postcode-device",
            "nid_front": TINY_PNG_B64,
            "nid_back": TINY_PNG_B64,
            **NOMINEE_FIELDS,
        }
        response = self.url_open(
            "/bondhu/register/submit",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        result = json.loads(response.text)
        self.assertTrue(result["success"], result)
        self.assertEqual(result["postcode_id"], self.postcode.id)

    def test_portal_submit_rejects_bengali_nid_digits(self):
        payload = {
            "friend_type": "technician",
            "name": "Portal Bengali NID Test",
            "login": "portal.bengali.nid@example.com",
            "password": "secret123",
            "phone": "+8801744444444",
            "nid_number": "১২৩৪৫৬৭৮৯০১",
            "division_id": self.division.id,
            "district_id": self.district.id,
            "upazila_id": self.thana.id,
            "company_id": self.env.company.id,
            "firebase_device_id": "web-portal-bengali-nid",
            "nid_front": TINY_PNG_B64,
            "nid_back": TINY_PNG_B64,
            **NOMINEE_FIELDS,
        }
        response = self.url_open(
            "/bondhu/register/submit",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("English digits", response.text)

    def test_application_pdf_uses_english_location_names(self):
        bn_lang = self.env["res.lang"].search([("code", "=", "bn_IN")], limit=1)
        if not bn_lang:
            bn_lang = self.env["res.lang"].create(
                {
                    "name": "Bengali (India)",
                    "code": "bn_IN",
                    "iso_code": "bn_IN",
                    "url_code": "bn",
                }
            )
        self.division.with_context(lang="bn_IN").write({"name": "বাংলা বিভাগ"})
        payload = {
            "is_technician": True,
            "name": "Portal PDF English Location",
            "login": "portal.pdf.location@example.com",
            "password": "secret123",
            "phone": "+8801755555555",
            "nid_number": "1234567890123",
            "division_id": self.division.id,
            "district_id": self.district.id,
            "upazila_id": self.thana.id,
            "company_id": self.env.company.id,
            "firebase_device_id": "web-portal-pdf-location",
            "nid_front": TINY_PNG_B64,
            "nid_back": TINY_PNG_B64,
            **NOMINEE_FIELDS,
        }
        response = self.url_open(
            "/bondhu/register/submit",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        result = json.loads(response.text)
        pdf_response = self.url_open(result["application_pdf_url"])
        self.assertEqual(pdf_response.status_code, 200)
        self.assertIn(b"Portal Test Division", pdf_response.content)
        self.assertNotIn("বাংলা বিভাগ".encode("utf-8"), pdf_response.content)
