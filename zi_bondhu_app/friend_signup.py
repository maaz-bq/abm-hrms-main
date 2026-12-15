# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import base64
import logging
import re

from odoo.exceptions import UserError
from odoo.tools.translate import _

from .friend_auth import (
    _canonical_phone,
    _looks_like_email,
    _looks_like_phone,
    parse_firebase_credentials,
)
from .friend_portal_validation import validate_portal_signup_ascii_fields
from .friend_constants import (
    FRIEND_TYPE_PLUMBER,
    FRIEND_TYPE_TECHNICIAN,
    FRIEND_TYPES,
    user_is_friend,
)

_logger = logging.getLogger(__name__)

NID_RE = re.compile(r"^\d{10}$|^\d{13}$|^\d{17}$")


def _parse_friend_roles(values):
    """Map signup payload to technician/plumber role flags.

    Accepts (in order):
    - ``is_technician`` / ``is_plumber`` booleans (combinable)
    - ``friend_types`` list, e.g. ``["technician", "plumber"]``
    - legacy single ``friend_type`` / ``type`` string (``technician``, ``plumber``,
      or comma-separated ``technician,plumber``)
    """
    if "is_technician" in values or "is_plumber" in values:
        is_technician = bool(values.get("is_technician"))
        is_plumber = bool(values.get("is_plumber"))
        if is_technician or is_plumber:
            return {
                "is_technician": is_technician,
                "is_plumber": is_plumber,
            }

    friend_types = values.get("friend_types")
    if friend_types:
        if not isinstance(friend_types, (list, tuple)):
            raise UserError(_("friend_types must be a list."))
        roles = set()
        for item in friend_types:
            role = (item or "").strip().lower()
            if role in FRIEND_TYPES:
                roles.add(role)
            elif role:
                raise UserError(_("friend_types entries must be technician or plumber."))
        if not roles:
            raise UserError(_("Select at least one role: technician or plumber."))
        return {
            "is_technician": FRIEND_TYPE_TECHNICIAN in roles,
            "is_plumber": FRIEND_TYPE_PLUMBER in roles,
        }

    raw = (values.get("friend_type") or values.get("type") or "").strip().lower()
    if not raw:
        raise UserError(_("Select at least one role: technician or plumber."))

    roles = set()
    for part in raw.replace(";", ",").split(","):
        role = part.strip()
        if not role:
            continue
        if role not in FRIEND_TYPES:
            raise UserError(_("friend_type must be technician or plumber."))
        roles.add(role)
    if not roles:
        raise UserError(_("Select at least one role: technician or plumber."))
    return {
        "is_technician": FRIEND_TYPE_TECHNICIAN in roles,
        "is_plumber": FRIEND_TYPE_PLUMBER in roles,
    }


def _parse_friend_type(values):
    """Backward-compatible single-role parser for legacy callers/tests."""
    roles = _parse_friend_roles(values)
    if roles["is_technician"] and roles["is_plumber"]:
        raise UserError(_("friend_type must be technician or plumber."))
    if roles["is_technician"]:
        return FRIEND_TYPE_TECHNICIAN
    if roles["is_plumber"]:
        return FRIEND_TYPE_PLUMBER
    raise UserError(_("friend_type must be technician or plumber."))


def _role_flags_from_friend_type(friend_type):
    return {
        "is_technician": friend_type == FRIEND_TYPE_TECHNICIAN,
        "is_plumber": friend_type == FRIEND_TYPE_PLUMBER,
    }


def _friend_user_requires_approval(user):
    # Portal Friend users cannot read own res.users flags without sudo
    # (global ir.rule: share=False OR company_ids in company_ids).
    user = user.sudo()
    return user_is_friend(user) and not user.is_approved


def _parse_int(value, label, required=True):
    if value is None or value is False or value == "":
        if required:
            return None
        return False
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise UserError(_("%s must be a numeric id.") % label) from exc


PROFILE_IMAGE_ALIASES = (
    "image_1920",
    "image",
    "profile_image",
    "profile_photo",
    "avatar",
)

NID_IMAGE_ALIASES = {
    "friend_nid_front": (
        "friend_nid_front",
        "nid_front",
        "nid_image_front",
        "nid_photo_front",
        # legacy single-photo signup
        "nid_image",
        "nid_photo",
    ),
    "friend_nid_back": (
        "friend_nid_back",
        "nid_back",
        "nid_image_back",
        "nid_photo_back",
    ),
    "friend_nominee_nid_front": (
        "friend_nominee_nid_front",
        "nominee_nid_front",
        "nominee_nid_image_front",
        "nominee_nid_photo_front",
    ),
    "friend_nominee_nid_back": (
        "friend_nominee_nid_back",
        "nominee_nid_back",
        "nominee_nid_image_back",
        "nominee_nid_photo_back",
    ),
}


def _decode_base64_image(values, aliases, label, required=True):
    """Accept raw base64 or data-URI for one image field."""
    raw = None
    for key in aliases:
        raw = values.get(key)
        if raw:
            break
    if not raw:
        if required:
            raise UserError(_("%s is required.") % label)
        return False
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8")
    raw = raw.strip()
    if raw.startswith("data:") and "," in raw:
        raw = raw.split(",", 1)[1]
    try:
        base64.b64decode(raw, validate=True)
    except Exception as exc:
        raise UserError(_("%s must be valid base64 image data.") % label) from exc
    return raw


def _validate_location_chain(env, division_id, district_id, upazila_id, postcode_id=False):
    division = env["division"].sudo().browse(division_id)
    if not division.exists():
        raise UserError(_("Invalid division."))
    district = env["district"].sudo().browse(district_id)
    if not district.exists():
        raise UserError(_("Invalid district."))
    if district.division_id.id != division.id:
        raise UserError(_("District does not belong to the selected division."))
    thana = env["district.thana"].sudo().browse(upazila_id)
    if not thana.exists():
        raise UserError(_("Invalid upazila / thana."))
    if thana.district_id.id != district.id:
        raise UserError(_("Upazila / thana does not belong to the selected district."))
    postcode = env["postcode"].sudo()
    postcode_rec = postcode.browse(postcode_id) if postcode_id else postcode
    if postcode_id:
        if not postcode_rec.exists():
            raise UserError(_("Invalid post code."))
        if postcode_rec.thana_id.id != thana.id:
            raise UserError(_("Post code does not belong to the selected upazila / thana."))
    return division, district, thana, postcode_rec if postcode_id else False


def normalize_signup_values(values):
    if not isinstance(values, dict):
        raise UserError(
            _("signup_friend expects a values object (dict) as the second argument.")
        )
    login = (values.get("login") or values.get("email") or "").strip()
    password = values.get("password") or ""
    name = (values.get("name") or "").strip()
    phone = (values.get("friend_phone") or values.get("phone") or "").strip()

    if not login and phone:
        login = phone
    if not login:
        raise UserError(_("login (email) or phone is required."))
    if _looks_like_email(login):
        pass
    elif _looks_like_phone(login):
        phone = phone or login
    else:
        raise UserError(_("login must be a valid email address or phone number."))
    if _looks_like_phone(login) and not phone:
        phone = login
    nid_number = (values.get("friend_nid_number") or values.get("nid_number") or "").strip()
    nominee_name = (
        values.get("friend_nominee_name") or values.get("nominee_name") or ""
    ).strip()
    nominee_phone = (
        values.get("friend_nominee_phone") or values.get("nominee_phone") or ""
    ).strip()
    nominee_relation = (
        values.get("friend_nominee_relation")
        or values.get("nominee_relation")
        or values.get("nominee_relationship")
        or ""
    ).strip()
    nominee_nid_number = (
        values.get("friend_nominee_nid_number")
        or values.get("nominee_nid_number")
        or ""
    ).strip()
    token, firebase_device_id = parse_firebase_credentials(
        firebase_device_token=values.get("firebase_device_token"),
        firebase_device_id=values.get("firebase_device_id"),
    )
    division_id = _parse_int(values.get("division_id"), _("Division"))
    district_id = _parse_int(values.get("district_id"), _("District"))
    upazila_id = _parse_int(
        values.get("upazila_id") or values.get("thana_id"),
        _("Upazila / Thana"),
    )
    postcode_id = _parse_int(
        values.get("postcode_id") or values.get("post_code_id"),
        _("Post code"),
        required=False,
    )
    company_id = _parse_int(
        values.get("company_id") or values.get("friend_company_id"),
        _("Company"),
    )
    nid_front = _decode_base64_image(
        values, NID_IMAGE_ALIASES["friend_nid_front"], _("NID front photo")
    )
    nid_back = _decode_base64_image(
        values, NID_IMAGE_ALIASES["friend_nid_back"], _("NID back photo")
    )
    nominee_nid_front = _decode_base64_image(
        values,
        NID_IMAGE_ALIASES["friend_nominee_nid_front"],
        _("Nominee NID front photo"),
    )
    nominee_nid_back = _decode_base64_image(
        values,
        NID_IMAGE_ALIASES["friend_nominee_nid_back"],
        _("Nominee NID back photo"),
    )
    image_1920 = _decode_base64_image(
        values,
        PROFILE_IMAGE_ALIASES,
        _("Profile photo"),
        required=False,
    )
    role_flags = _parse_friend_roles(values)

    if not password:
        raise UserError(_("password is required."))
    if len(password) < 8:
        raise UserError(_("password must be at least 8 characters."))
    if not name:
        raise UserError(_("name is required."))
    if not nid_number:
        raise UserError(_("NID number is required."))
    if not nominee_name:
        raise UserError(_("Nominee name is required."))
    validate_portal_signup_ascii_fields(login, phone, nid_number)
    validate_portal_signup_ascii_fields(None, nominee_phone or None, nominee_nid_number or None)
    if not NID_RE.match(nid_number):
        raise UserError(_("NID number must be 10, 13, or 17 digits."))
    if nominee_nid_number and not NID_RE.match(nominee_nid_number):
        raise UserError(_("Nominee NID number must be 10, 13, or 17 digits."))
    if not division_id:
        raise UserError(_("division is required."))
    if not district_id:
        raise UserError(_("district is required."))
    if not upazila_id:
        raise UserError(_("upazila / thana is required."))
    if not company_id:
        raise UserError(_("company is required."))

    return {
        "login": login,
        "password": password,
        "name": name,
        "friend_phone": phone,
        "firebase_device_token": token,
        "firebase_device_id": firebase_device_id,
        "friend_nid_number": nid_number,
        "friend_nid_front": nid_front,
        "friend_nid_back": nid_back,
        "friend_nominee_name": nominee_name,
        "friend_nominee_phone": nominee_phone or False,
        "friend_nominee_relation": nominee_relation or False,
        "friend_nominee_nid_number": nominee_nid_number or False,
        "friend_nominee_nid_front": nominee_nid_front,
        "friend_nominee_nid_back": nominee_nid_back,
        "division_id": division_id,
        "district_id": district_id,
        "upazila_id": upazila_id,
        "postcode_id": postcode_id or False,
        "company_id": company_id,
        "is_technician": role_flags["is_technician"],
        "is_plumber": role_flags["is_plumber"],
        "image_1920": image_1920,
    }


def _users_with_phone(env, phone):
    canonical = _canonical_phone(phone)
    if not canonical:
        return env["res.users"]
    candidates = env["res.users"].sudo().search(
        [
            "|",
            ("friend_phone", "!=", False),
            ("partner_id.phone", "!=", False),
        ]
    )
    return candidates.filtered(
        lambda user: _canonical_phone(user.friend_phone) == canonical
        or _canonical_phone(user.partner_id.phone) == canonical
    )


def signup_friend_user(env, values):
    """Create a portal technician pending approval. Returns a result dict."""
    data = normalize_signup_values(values)
    Users = env["res.users"].sudo()
    if Users.search_count([("login", "=ilike", data["login"])], limit=1):
        raise UserError(_("An account with this login already exists."))
    if data["friend_phone"] and _users_with_phone(env, data["friend_phone"]):
        raise UserError(_("An account with this phone number already exists."))
    if Users._find_friend_duplicate("friend_nid_number", data["friend_nid_number"]):
        raise UserError(_("An account with this NID number already exists."))

    division, district, thana, postcode = _validate_location_chain(
        env,
        data["division_id"],
        data["district_id"],
        data["upazila_id"],
        data["postcode_id"],
    )
    company = env["res.company"].sudo().browse(data["company_id"])
    if not company.exists():
        raise UserError(_("Invalid company."))

    portal_group = env.ref("base.group_portal")
    helpdesk_group = env.ref("zi_bondhu_app.group_friend_helpdesk_technician")
    user_vals = {
        "name": data["name"],
        "login": data["login"],
        "email": data["login"],
        "password": data["password"],
        "groups_id": [(6, 0, [portal_group.id, helpdesk_group.id])],
        "company_id": company.id,
        "company_ids": [(6, 0, [company.id])],
        "tz": "Asia/Dhaka",
        "is_technician": data["is_technician"],
        "is_plumber": data["is_plumber"],
        "is_approved": False,
        "firebase_device_token": data["firebase_device_token"],
        "firebase_device_id": data.get("firebase_device_id") or False,
        "friend_phone": data["friend_phone"] or False,
        "friend_nid_number": data["friend_nid_number"],
        "friend_nid_front": data["friend_nid_front"],
        "friend_nid_back": data["friend_nid_back"],
        "friend_nominee_name": data["friend_nominee_name"],
        "friend_nominee_phone": data["friend_nominee_phone"],
        "friend_nominee_relation": data["friend_nominee_relation"],
        "friend_nominee_nid_number": data["friend_nominee_nid_number"],
        "friend_nominee_nid_front": data["friend_nominee_nid_front"],
        "friend_nominee_nid_back": data["friend_nominee_nid_back"],
        "division_id": division.id,
        "district_id": district.id,
        "upazila_id": thana.id,
    }
    if postcode:
        user_vals["postcode_id"] = postcode.id
    if data["image_1920"]:
        user_vals["image_1920"] = data["image_1920"]
    user = Users.create(user_vals)
    if data["friend_phone"] and user.partner_id:
        user.partner_id.sudo().write({"phone": data["friend_phone"]})

    _logger.info(
        "zi_bondhu_app: signup created user id=%s login=%s",
        user.id,
        user.login,
    )
    result = {
        "success": True,
        "uid": user.id,
        "login": user.login,
        "name": user.name,
        "friend_phone": user.friend_phone or False,
        "firebase_device_id": user.firebase_device_id or False,
        "friend_nid_number": user.friend_nid_number,
        "nominee_name": user.friend_nominee_name or False,
        "nominee_phone": user.friend_nominee_phone or False,
        "nominee_relation": user.friend_nominee_relation or False,
        "nominee_nid_number": user.friend_nominee_nid_number or False,
        "division_id": division.id,
        "division": division.name,
        "district_id": district.id,
        "district": district.name,
        "upazila_id": thana.id,
        "upazila": thana.name,
        "company_id": company.id,
        "company": company.name,
        "is_technician": user.is_technician,
        "is_plumber": user.is_plumber,
        "is_approved": user.is_approved,
        "message": _(
            "Account created successfully. An administrator must approve "
            "your account before you can sign in."
        ),
    }
    if postcode:
        result["postcode_id"] = postcode.id
        result["postcode"] = postcode.name
    else:
        result["postcode_id"] = False
        result["postcode"] = False
    return result


def friend_location_summary(user):
    return {
        "division_id": user.division_id.id or False,
        "division": user.division_id.name or False,
        "district_id": user.district_id.id or False,
        "district": user.district_id.name or False,
        "upazila_id": user.upazila_id.id or False,
        "upazila": user.upazila_id.name or False,
        "postcode_id": user.postcode_id.id or False,
        "postcode": user.postcode_id.name or False,
        "friend_nid_number": user.friend_nid_number or False,
        "friend_phone": user.friend_phone or False,
        "is_technician": user.is_technician,
        "is_plumber": user.is_plumber,
    }
