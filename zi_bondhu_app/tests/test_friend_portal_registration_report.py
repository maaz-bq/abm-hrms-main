# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import base64
import subprocess
import tempfile

from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.zi_bondhu_app.friend_portal_signup_pdf import (
    PORTAL_SIGNUP_PDF_REPORT,
    portal_registration_brand_company,
    render_friend_portal_registration_pdf,
)

TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def _pdf_page_count(pdf_bytes):
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=True) as tmp:
        tmp.write(pdf_bytes)
        tmp.flush()
        try:
            out = subprocess.check_output(
                ["pdfinfo", tmp.name],
                stderr=subprocess.STDOUT,
                text=True,
            )
        except (subprocess.CalledProcessError, FileNotFoundError):
            return None
    for line in out.splitlines():
        if line.startswith("Pages:"):
            return int(line.split(":", 1)[1].strip())
    return None


@tagged("post_install", "-at_install")
class TestFriendPortalRegistrationReport(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.group = cls.env.ref("zi_bondhu_app.group_friend_helpdesk_technician")
        cls.friend = cls.env["res.users"].create(
            {
                "name": "Report Friend User",
                "login": "report.friend.user@example.com",
                "password": "secret123",
                "groups_id": [(6, 0, [cls.group.id])],
                "is_technician": True,
                "friend_phone": "01710000000",
                "friend_nid_number": "1234567890123",
            }
        )

    def test_render_friend_portal_registration_pdf(self):
        pdf_content, _report_type = render_friend_portal_registration_pdf(
            self.env, self.friend
        )
        self.assertTrue(pdf_content)
        self.assertIn(b"%PDF", pdf_content[:8])
        self.assertIn(b"Report Friend User", pdf_content)
        page_count = _pdf_page_count(pdf_content)
        if page_count is not None:
            self.assertEqual(page_count, 1)

    def test_report_action_for_friend_user(self):
        action = self.friend.action_print_friend_portal_registration_pdf()
        self.assertEqual(action["type"], "ir.actions.report")
        self.assertEqual(action["report_name"], PORTAL_SIGNUP_PDF_REPORT)

    def test_report_rejects_non_friend_user(self):
        admin = self.env.ref("base.user_admin")
        report = self.env.ref(PORTAL_SIGNUP_PDF_REPORT)
        with self.assertRaises(UserError):
            report._render_qweb_pdf(
                "zi_bondhu_app.report_friend_portal_registration_document",
                res_ids=admin.ids,
            )

    def test_brand_company_logo_falls_back_when_user_company_has_no_logo(self):
        main_company = self.env.company
        main_company.logo = TINY_PNG
        child_company = self.env["res.company"].create(
            {
                "name": "Child Company Without Logo",
            }
        )
        friend = self.env["res.users"].create(
            {
                "name": "Logo Fallback Friend",
                "login": "logo.fallback.friend@example.com",
                "password": "secret123",
                "groups_id": [(6, 0, [self.group.id])],
                "company_id": child_company.id,
                "company_ids": [(6, 0, [child_company.id])],
                "is_technician": True,
                "friend_phone": "01710000001",
                "friend_nid_number": "1234567890124",
            }
        )
        brand = portal_registration_brand_company(self.env, friend)
        self.assertTrue(brand.logo)
        self.assertEqual(brand, main_company)

        pdf_content, _report_type = render_friend_portal_registration_pdf(
            self.env, friend
        )
        self.assertIn(b"/Image", pdf_content)

    def test_portal_registration_logos_embedded(self):
        logos = self.env["res.users"].friend_portal_registration_logos()
        self.assertTrue(logos["zi_bondhu"])
        self.assertTrue(logos["zi_group"])

        pdf_content, _report_type = render_friend_portal_registration_pdf(
            self.env, self.friend
        )
        self.assertIn(b"/Image", pdf_content)
