# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo.addons.base.controllers.rpc import RPC as BaseRPC
from odoo.exceptions import UserError
from odoo.http import route
from odoo.tools.translate import _

from ..friend_auth import require_firebase_device_token
from ..friend_bkash_api import (
    list_friend_pending_bkash_requests,
    request_friend_bkash_number_set,
    request_friend_bkash_number_update,
)
from ..friend_catalog_api import (
    list_friend_product_categories,
    list_friend_products,
    search_friend_products,
)
from ..friend_dashboard_api import get_friend_dashboard
from ..friend_helpdesk_api import (
    assign_friend_ticket_to_me,
    close_friend_ticket,
    list_friend_helpdesk_ticket_stages,
    list_friend_helpdesk_tickets,
    list_friend_helpdesk_tickets_done,
    post_friend_ticket_log_note,
    set_friend_ticket_payment_requested,
    update_friend_ticket_is_product_broken,
    update_friend_ticket_is_without_barcode,
    update_friend_ticket_product_serial_number,
)
from ..friend_locations_api import (
    list_friend_companies,
    list_friend_districts,
    list_friend_divisions,
    list_friend_postcodes,
    list_friend_upazilas,
)
from ..friend_profile_api import get_friend_profile
from ..friend_rpc_session import require_friend_request_env
from .session import FriendSession

_friend_session = FriendSession()

# Methods handled by this Friend JSON-RPC dispatcher (common service).
# External modules (e.g. zi_bondhu_service_order) may extend this set.
_FRIEND_RPC_METHODS = frozenset(
    {
        "login_friend",
        "signup_friend",
        "list_friend_companies",
        "list_friend_divisions",
        "list_friend_districts",
        "list_friend_upazilas",
        "list_friend_postcodes",
        "list_friend_helpdesk_tickets",
        "list_friend_helpdesk_tickets_done",
        "list_friend_helpdesk_ticket_stages",
        "assign_friend_ticket_to_me",
        "update_friend_ticket_product_serial_number",
        "update_friend_ticket_is_product_broken",
        "update_friend_ticket_is_without_barcode",
        "close_friend_ticket",
        "set_friend_ticket_payment_requested",
        "post_friend_ticket_log_note",
        "get_friend_profile",
        "list_friend_products",
        "search_friend_products",
        "list_friend_product_categories",
        "request_friend_bkash_number_set",
        "request_friend_bkash_number_update",
        "list_friend_pending_bkash_requests",
        "get_friend_dashboard",
    }
)


def _looks_like_lang_code(value):
    """True for codes like bn_IN / en_US (not numeric pagination values)."""
    if value in (None, "", False):
        return False
    if isinstance(value, bool) or isinstance(value, (int, float)):
        return False
    text = str(value).strip()
    if not text or text.isdigit():
        return False
    return "_" in text or len(text) in (2, 5)


def _parse_friend_ticket_list_extras(extra_args):
    """Parse limit, offset, lang from session-auth business args.

    Supported shapes:
    - []
    - [lang]
    - [limit]
    - [limit, offset]
    - [limit, offset, lang]
    """
    extras = list(extra_args or [])
    limit = offset = lang = None
    if not extras:
        return limit, offset, lang
    if len(extras) == 1 and _looks_like_lang_code(extras[0]):
        return None, None, extras[0]
    if extras and _looks_like_lang_code(extras[-1]) and len(extras) >= 3:
        lang = extras.pop()
    elif extras and _looks_like_lang_code(extras[-1]) and len(extras) == 2:
        if not _looks_like_lang_code(extras[0]):
            lang = extras.pop()
    if len(extras) >= 1:
        limit = extras[0]
    if len(extras) >= 2:
        offset = extras[1]
    if len(extras) >= 3 and lang is None:
        lang = extras[2]
    return limit, offset, lang


def _dispatch_friend_session_method(method, args):
    """Run a post-login Friend method using the Odoo session cookie."""
    env = require_friend_request_env()
    args = args or []

    if method == "get_friend_profile":
        return get_friend_profile(env)
    if method == "get_friend_dashboard":
        return get_friend_dashboard(env)
    if method == "list_friend_pending_bkash_requests":
        return list_friend_pending_bkash_requests(env)
    if method == "list_friend_helpdesk_ticket_stages":
        lang = args[0] if args else None
        return list_friend_helpdesk_ticket_stages(env, lang=lang)
    if method == "list_friend_helpdesk_tickets":
        limit, offset, lang = _parse_friend_ticket_list_extras(args)
        return list_friend_helpdesk_tickets(
            env, limit=limit, offset=offset, lang=lang
        )
    if method == "list_friend_helpdesk_tickets_done":
        limit, offset, lang = _parse_friend_ticket_list_extras(args)
        return list_friend_helpdesk_tickets_done(
            env, limit=limit, offset=offset, lang=lang
        )
    if method == "assign_friend_ticket_to_me":
        if len(args) < 1:
            raise UserError(
                _("assign_friend_ticket_to_me requires argument: ticket_id.")
            )
        return assign_friend_ticket_to_me(env, args[0])
    if method == "update_friend_ticket_product_serial_number":
        if len(args) < 2:
            raise UserError(
                _(
                    "update_friend_ticket_product_serial_number requires "
                    "arguments: ticket_id, product_serial_number."
                )
            )
        return update_friend_ticket_product_serial_number(env, args[0], args[1])
    if method == "update_friend_ticket_is_product_broken":
        if len(args) < 2:
            raise UserError(
                _(
                    "update_friend_ticket_is_product_broken requires "
                    "arguments: ticket_id, is_product_broken."
                )
            )
        return update_friend_ticket_is_product_broken(env, args[0], args[1])
    if method == "update_friend_ticket_is_without_barcode":
        if len(args) < 2:
            raise UserError(
                _(
                    "update_friend_ticket_is_without_barcode requires "
                    "arguments: ticket_id, is_without_barcode."
                )
            )
        return update_friend_ticket_is_without_barcode(env, args[0], args[1])
    if method == "close_friend_ticket":
        if len(args) < 1:
            raise UserError(_("close_friend_ticket requires argument: ticket_id."))
        return close_friend_ticket(env, args[0])
    if method == "set_friend_ticket_payment_requested":
        if len(args) < 1:
            raise UserError(
                _("set_friend_ticket_payment_requested requires argument: ticket_id.")
            )
        return set_friend_ticket_payment_requested(env, args[0])
    if method == "post_friend_ticket_log_note":
        if len(args) < 2:
            raise UserError(
                _(
                    "post_friend_ticket_log_note requires arguments: "
                    "ticket_id, note."
                )
            )
        return post_friend_ticket_log_note(env, args[0], args[1])
    if method == "list_friend_products":
        options = args[0] if args else {}
        return list_friend_products(env, options=options)
    if method == "search_friend_products":
        if len(args) < 1:
            raise UserError(
                _("search_friend_products requires arguments: search, [options].")
            )
        options = args[1] if len(args) > 1 else {}
        return search_friend_products(env, args[0], options=options)
    if method == "list_friend_product_categories":
        options = args[0] if args else {}
        return list_friend_product_categories(env, options=options)
    if method == "request_friend_bkash_number_set":
        if len(args) < 2:
            raise UserError(
                _(
                    "request_friend_bkash_number_set requires arguments: "
                    "friend_bkash_number, friend_bkash_account_type."
                )
            )
        return request_friend_bkash_number_set(env, args[0], args[1])
    if method == "request_friend_bkash_number_update":
        if len(args) < 2:
            raise UserError(
                _(
                    "request_friend_bkash_number_update requires arguments: "
                    "friend_bkash_number, friend_bkash_account_type."
                )
            )
        return request_friend_bkash_number_update(env, args[0], args[1])

    raise UserError(_("Unknown Friend session method: %s") % method)


class RPC(BaseRPC):
    # Persist session so login_friend cookie works on later Friend calls.
    @route("/jsonrpc", type="json", auth="none", save_session=True)
    def jsonrpc(self, service, method, args):
        if service != "common" or method not in _FRIEND_RPC_METHODS:
            return super().jsonrpc(service, method, args)

        args = args or []
        if method == "login_friend":
            if len(args) < 3:
                require_firebase_device_token(None)
            db, login, password = args[0], args[1], args[2]
            token = args[3] if len(args) > 3 else None
            phone = args[4] if len(args) > 4 else None
            device_id = args[5] if len(args) > 5 else None
            return _friend_session._authenticate_friend(
                db,
                login,
                password,
                firebase_device_token=token,
                firebase_device_id=device_id,
                phone=phone,
            )
        if method == "signup_friend":
            if len(args) < 2:
                raise UserError(
                    _("signup_friend requires arguments: db, values (object).")
                )
            return _friend_session._signup_friend(args[0], args[1])
        if method == "list_friend_companies":
            if not args:
                raise UserError(_("list_friend_companies requires argument: db."))
            lang = (
                args[1]
                if len(args) > 1 and _looks_like_lang_code(args[1])
                else None
            )
            return list_friend_companies(args[0], lang=lang)
        if method == "list_friend_divisions":
            if not args:
                raise UserError(_("list_friend_divisions requires argument: db."))
            lang = (
                args[1]
                if len(args) > 1 and _looks_like_lang_code(args[1])
                else None
            )
            return list_friend_divisions(args[0], lang=lang)
        if method == "list_friend_districts":
            if not args:
                raise UserError(
                    _("list_friend_districts requires arguments: db, division_id.")
                )
            division_id = args[1] if len(args) > 1 else None
            lang = (
                args[2]
                if len(args) > 2 and _looks_like_lang_code(args[2])
                else None
            )
            return list_friend_districts(args[0], division_id, lang=lang)
        if method == "list_friend_upazilas":
            if not args:
                raise UserError(
                    _("list_friend_upazilas requires arguments: db, district_id.")
                )
            district_id = args[1] if len(args) > 1 else None
            lang = (
                args[2]
                if len(args) > 2 and _looks_like_lang_code(args[2])
                else None
            )
            return list_friend_upazilas(args[0], district_id, lang=lang)
        if method == "list_friend_postcodes":
            if not args:
                raise UserError(
                    _("list_friend_postcodes requires arguments: db, thana_id.")
                )
            thana_id = args[1] if len(args) > 1 else None
            lang = (
                args[2]
                if len(args) > 2 and _looks_like_lang_code(args[2])
                else None
            )
            return list_friend_postcodes(args[0], thana_id, lang=lang)

        return _dispatch_friend_session_method(method, args)
