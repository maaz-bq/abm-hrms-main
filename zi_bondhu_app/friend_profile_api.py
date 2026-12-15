# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo.exceptions import UserError
from odoo.tools.translate import _

from .friend_constants import user_is_friend
from .friend_bkash_api import _pending_bkash_request, _serialize_bkash_profile
from .friend_media import PROFILE_IMAGE_FIELDS, profile_image_descriptor


def get_friend_profile(env):
    """Return the logged-in ZI Bondhu user profile (no password)."""
    user = env.user
    if not user_is_friend(user):
        raise UserError(_("Only ZI Bondhu users can read this profile."))

    user = user.sudo()
    profile = {
        "success": True,
        "uid": user.id,
        "login": user.login,
        "name": user.name,
        "email": user.email or user.login or False,
        "phone": user.friend_phone or False,
        "friend_phone": user.friend_phone or False,
        **_serialize_bkash_profile(user, _pending_bkash_request(env, user)),
        "is_technician": user.is_technician,
        "is_plumber": user.is_plumber,
        "is_approved": user.is_approved,
        "nid_number": user.friend_nid_number or False,
        "friend_nid_number": user.friend_nid_number or False,
        "nominee_name": user.friend_nominee_name or False,
        "friend_nominee_name": user.friend_nominee_name or False,
        "nominee_phone": user.friend_nominee_phone or False,
        "friend_nominee_phone": user.friend_nominee_phone or False,
        "nominee_relation": user.friend_nominee_relation or False,
        "friend_nominee_relation": user.friend_nominee_relation or False,
        "nominee_nid_number": user.friend_nominee_nid_number or False,
        "friend_nominee_nid_number": user.friend_nominee_nid_number or False,
        "firebase_device_id": user.firebase_device_id or False,
        "company_id": user.company_id.id or False,
        "company": user.company_id.name or False,
        "division_id": user.division_id.id or False,
        "division": user.division_id.name or False,
        "district_id": user.district_id.id or False,
        "district": user.district_id.name or False,
        "upazila_id": user.upazila_id.id or False,
        "upazila": user.upazila_id.name or False,
        "postcode_id": user.postcode_id.id or False,
        "postcode": user.postcode_id.name or False,
    }
    for field_name in PROFILE_IMAGE_FIELDS:
        profile[field_name] = profile_image_descriptor(env, user, field_name)
    return profile
