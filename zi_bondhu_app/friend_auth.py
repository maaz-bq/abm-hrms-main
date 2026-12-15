# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import logging
import re

from odoo.exceptions import UserError
from odoo.tools.translate import _

_logger = logging.getLogger(__name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def parse_firebase_credentials(firebase_device_token=None, firebase_device_id=None):
    """Return (fcm_token, device_id). At least one input is required.

    If only ``firebase_device_id`` is sent, it is used as the FCM token as well
    (legacy behaviour). When both are sent, they are stored separately.
    """
    token = ""
    if firebase_device_token is not None:
        token = (firebase_device_token or "").strip()
    device_id = ""
    if firebase_device_id is not None:
        device_id = (firebase_device_id or "").strip()

    if not token and not device_id:
        raise UserError(_("firebase_device_token or firebase_device_id is required."))
    if not token:
        token = device_id
    return token, device_id or False


def require_firebase_device_token(firebase_device_token=None, firebase_device_id=None):
    """Return the FCM token (backward-compatible helper)."""
    token, _device_id = parse_firebase_credentials(
        firebase_device_token=firebase_device_token,
        firebase_device_id=firebase_device_id,
    )
    return token


def store_firebase_credentials(env, uid, token, device_id=False):
    vals = {"firebase_device_token": token}
    if device_id:
        vals["firebase_device_id"] = device_id
    env["res.users"].browse(uid).sudo().write(vals)
    _logger.info(
        "zi_bondhu_app: stored firebase credentials for user id=%s",
        uid,
    )


def store_firebase_device_token(env, uid, token, device_id=False):
    """Backward-compatible alias."""
    store_firebase_credentials(env, uid, token, device_id=device_id)


def _canonical_phone(phone):
    """Normalize to local digits without country/leading zero (e.g. 1712345678)."""
    digits = re.sub(r"\D", "", phone or "")
    if not digits:
        return ""
    if digits.startswith("880"):
        digits = digits[3:]
    if digits.startswith("0"):
        digits = digits[1:]
    return digits


def _looks_like_email(value):
    value = (value or "").strip()
    return bool(value) and EMAIL_RE.match(value) is not None


def _looks_like_phone(value):
    canonical = _canonical_phone(value)
    return len(canonical) >= 10


def resolve_friend_login(env, login=None, phone=None):
    """Return the Odoo login (email) from email login or mobile phone lookup."""
    login = (login or "").strip()
    phone = (phone or "").strip()
    if _looks_like_email(login):
        return login
    if phone:
        lookup_phone = phone
    elif login and _looks_like_phone(login):
        lookup_phone = login
    elif login:
        return login
    else:
        raise UserError(_("login (email) or phone is required."))

    if _looks_like_email(lookup_phone):
        return lookup_phone

    canonical = _canonical_phone(lookup_phone)
    if not canonical:
        raise UserError(_("phone must contain a valid number."))

    Users = env["res.users"].sudo()
    candidates = Users.search(
        [
            "|",
            ("friend_phone", "!=", False),
            ("partner_id.phone", "!=", False),
        ]
    )
    matched = candidates.filtered(
        lambda user: _canonical_phone(user.friend_phone) == canonical
        or _canonical_phone(user.partner_id.phone) == canonical
    )
    if not matched:
        raise UserError(_("No account found for this phone number."))
    if len(matched) > 1:
        raise UserError(
            _("Multiple accounts use this phone number. Please sign in with email.")
        )
    return matched.login
