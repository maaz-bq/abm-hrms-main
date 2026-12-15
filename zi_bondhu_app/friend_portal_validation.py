# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

"""Portal signup field rules and PDF language for Bondhu registration."""

import re

from odoo.exceptions import UserError
from odoo.tools.translate import _

from .friend_auth import _canonical_phone, _looks_like_email

ASCII_PRINTABLE_RE = re.compile(r"^[\x00-\x7F]*$")
ASCII_DIGITS_RE = re.compile(r"^[0-9]+$")
ASCII_PHONE_CHARS_RE = re.compile(r"^[0-9+\s\-()]+$")
PORTAL_PDF_LANG = "en_US"


def portal_pdf_render_lang(env):
    """Language for registration PDF (English labels and location names)."""
    installed = dict(env["res.lang"].get_installed())
    if PORTAL_PDF_LANG in installed:
        return PORTAL_PDF_LANG
    return next(iter(installed), PORTAL_PDF_LANG)


def _require_ascii_printable(value, label):
    if value and not ASCII_PRINTABLE_RE.match(value):
        raise UserError(
            _(
                "%s must use English characters only (Latin letters, "
                "English digits, and standard email symbols).",
                label,
            )
        )


def validate_portal_signup_ascii_fields(login, phone, nid_number):
    """Reject Bengali digits/letters in login, phone, and NID fields."""
    if login:
        _require_ascii_printable(login, _("Login (email or phone)"))
    if phone:
        _require_ascii_printable(phone, _("Phone"))
        if not ASCII_PHONE_CHARS_RE.match(phone):
            raise UserError(_("Phone must use English digits only."))
        if len(_canonical_phone(phone)) < 10:
            raise UserError(_("Enter a valid phone number."))
    if nid_number:
        _require_ascii_printable(nid_number, _("NID number"))
        if not ASCII_DIGITS_RE.match(nid_number):
            raise UserError(_("NID number must use English digits (0-9) only."))
    if login and _looks_like_email(login) and not ASCII_PRINTABLE_RE.match(login):
        raise UserError(_("Email must use English characters only."))
