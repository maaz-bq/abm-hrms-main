# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo import fields
from odoo.exceptions import UserError
from odoo.tools.translate import _

from .friend_auth import _looks_like_phone
from .friend_constants import FRIEND_BKASH_ACCOUNT_TYPES, user_is_friend


def _require_friend_bkash_user(env):
    user = env.user
    if not user_is_friend(user):
        raise UserError(_("Only ZI Bondhu users can manage bKash number."))
    return user


def _normalize_bkash_number(value):
    text = (value or "").strip()
    if not text:
        raise UserError(_("friend_bkash_number is required."))
    if not _looks_like_phone(text):
        raise UserError(_("Invalid bKash number."))
    return text


def _normalize_bkash_account_type(value):
    if value in (None, "", False):
        raise UserError(_("friend_bkash_account_type is required."))
    account_type = str(value).strip().lower()
    if account_type == "marchant":
        account_type = "merchant"
    if account_type not in FRIEND_BKASH_ACCOUNT_TYPES:
        raise UserError(
            _(
                "friend_bkash_account_type must be one of: personal, merchant, agent."
            )
        )
    return account_type


def _serialize_bkash_profile(user, pending_request):
    return {
        "friend_bkash_number": user.friend_bkash_number or False,
        "friend_bkash_account_type": user.friend_bkash_account_type or False,
        "friend_bkash_pending_number": pending_request.new_number
        if pending_request
        else False,
        "friend_bkash_pending_account_type": pending_request.new_account_type
        if pending_request
        else False,
        "friend_bkash_request_state": pending_request.state
        if pending_request
        else False,
        "friend_bkash_has_pending_request": bool(pending_request),
    }


def _pending_bkash_request(env, user):
    return env["friend.bkash.change.request"].sudo().search(
        [
            ("user_id", "=", user.id),
            ("state", "=", "pending"),
        ],
        limit=1,
    )


def _request_response(user, pending):
    return {
        "success": True,
        "uid": user.id,
        "request_id": pending.id,
        "request_name": pending.name,
        **_serialize_bkash_profile(user, pending),
    }


_REQUEST_TYPE_API = {
    "initial_link": "set",
    "change_request": "update",
}


def _serialize_pending_bkash_request(request):
    return {
        "request_id": request.id,
        "request_name": request.name,
        "request_type": _REQUEST_TYPE_API.get(request.request_type, request.request_type),
        "state": request.state,
        "old_number": request.old_number or False,
        "new_number": request.new_number or False,
        "old_account_type": request.old_account_type or False,
        "new_account_type": request.new_account_type or False,
        "requested_at": fields.Datetime.to_string(request.requested_at)
        if request.requested_at
        else False,
    }


def list_friend_pending_bkash_requests(env):
    """Return pending bKash requests for the logged-in Friend user."""
    user = _require_friend_bkash_user(env)
    requests = env["friend.bkash.change.request"].sudo().search(
        [
            ("user_id", "=", user.id),
            ("state", "=", "pending"),
        ],
        order="id desc",
    )
    return {
        "success": True,
        "count": len(requests),
        "requests": [_serialize_pending_bkash_request(request) for request in requests],
        **_serialize_bkash_profile(user.sudo(), requests[:1] if requests else False),
    }


def request_friend_bkash_number_set(env, friend_bkash_number, friend_bkash_account_type):
    """Request to set bKash number for the first time (pending admin approval)."""
    user = _require_friend_bkash_user(env).sudo()
    if user.friend_bkash_number:
        raise UserError(
            _("bKash number is already set. Submit an update request instead.")
        )
    normalized = _normalize_bkash_number(friend_bkash_number)
    account_type = _normalize_bkash_account_type(friend_bkash_account_type)
    request_model = env["friend.bkash.change.request"]
    request_model._assert_bkash_number_available(
        normalized,
        exclude_user_ids=user.ids,
    )
    pending = request_model._create_set_request(user, normalized, account_type)
    return _request_response(user, pending)


def request_friend_bkash_number_update(
    env, friend_bkash_number, friend_bkash_account_type
):
    """Request to change an approved bKash number (pending admin approval)."""
    user = _require_friend_bkash_user(env).sudo()
    if not user.friend_bkash_number:
        raise UserError(_("Submit a set request before requesting an update."))
    normalized = _normalize_bkash_number(friend_bkash_number)
    account_type = _normalize_bkash_account_type(friend_bkash_account_type)
    if (
        normalized == user.friend_bkash_number
        and account_type == user.friend_bkash_account_type
    ):
        raise UserError(
            _("The new bKash number and account type must differ from the current ones.")
        )
    request_model = env["friend.bkash.change.request"]
    request_model._assert_bkash_number_available(
        normalized,
        exclude_user_ids=user.ids,
    )
    pending = request_model._create_update_request(
        user,
        user.friend_bkash_number,
        normalized,
        user.friend_bkash_account_type,
        account_type,
    )
    return _request_response(user, pending)
