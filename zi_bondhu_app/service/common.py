# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import logging

from odoo import SUPERUSER_ID, api
from odoo.exceptions import AccessDenied
from odoo.modules.registry import Registry
from odoo.service import common as odoo_common, security
from odoo.tools.translate import _

from ..friend_auth import (
    parse_firebase_credentials,
    require_firebase_device_token,
    resolve_friend_login,
    store_firebase_credentials,
)
from ..friend_locations_api import (
    list_friend_companies,
    list_friend_districts,
    list_friend_divisions,
    list_friend_postcodes,
    list_friend_upazilas,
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
from ..friend_bkash_api import (
    list_friend_pending_bkash_requests,
    request_friend_bkash_number_set,
    request_friend_bkash_number_update,
)
from ..friend_profile_api import get_friend_profile
from ..friend_catalog_api import (
    list_friend_product_categories,
    list_friend_products,
    search_friend_products,
)
from ..friend_signup import _friend_user_requires_approval, signup_friend_user

_logger = logging.getLogger(__name__)


def exp_login_friend(
    db,
    login,
    password,
    firebase_device_token=None,
    firebase_device_id=None,
    phone=None,
):
    """XML-RPC common.login_friend (uid only). JSON /jsonrpc uses controllers.rpc."""
    token, device_id = parse_firebase_credentials(
        firebase_device_token=firebase_device_token,
        firebase_device_id=firebase_device_id,
    )
    registry = Registry(db)
    with registry.cursor() as cr:
        env = api.Environment(cr, SUPERUSER_ID, {})
        login = resolve_friend_login(env, login=login, phone=phone)
    uid = odoo_common.exp_login(db, login, password)
    if not uid:
        return uid
    try:
        registry = Registry(db)
        with registry.cursor() as cr:
            env = api.Environment(cr, SUPERUSER_ID, {})
            user = env["res.users"].browse(uid)
            if _friend_user_requires_approval(user):
                return False
            store_firebase_credentials(env, uid, token, device_id=device_id)
            cr.commit()
    except Exception:
        _logger.exception(
            "zi_bondhu_app: login succeeded but failed to store "
            "firebase_device_token for user id=%s",
            uid,
        )
    return uid


def exp_signup_friend(db, values):
    """XML-RPC common.signup_friend. JSON /jsonrpc uses controllers.rpc."""
    registry = Registry(db)
    with registry.cursor() as cr:
        env = api.Environment(cr, SUPERUSER_ID, {})
        result = signup_friend_user(env, values)
        cr.commit()
        return result


def exp_list_friend_companies(db, lang=None):
    return list_friend_companies(db, lang=lang)


def exp_list_friend_divisions(db, lang=None):
    return list_friend_divisions(db, lang=lang)


def exp_list_friend_districts(db, division_id=None, lang=None):
    return list_friend_districts(db, division_id, lang=lang)


def exp_list_friend_upazilas(db, district_id=None, lang=None):
    return list_friend_upazilas(db, district_id, lang=lang)


def exp_list_friend_postcodes(db, thana_id=None, lang=None):
    return list_friend_postcodes(db, thana_id, lang=lang)




def exp_list_friend_helpdesk_tickets(
    db, uid, password, limit=None, offset=None, lang=None
):
    """Return active helpdesk tickets for the logged-in Friend user."""
    uid = int(uid)
    security.check(db, uid, password)
    registry = Registry(db)
    with registry.cursor() as cr:
        env = api.Environment(cr, uid, {})
        user = env["res.users"].browse(uid)
        if _friend_user_requires_approval(user):
            raise AccessDenied(
                _(
                    "Your ZI Bondhu account is pending administrator approval. "
                    "Please try again later."
                )
            )
        return list_friend_helpdesk_tickets(
            env, limit=limit, offset=offset, lang=lang
        )


def exp_list_friend_helpdesk_tickets_done(
    db, uid, password, limit=None, offset=None, lang=None
):
    """Return completed helpdesk tickets for the logged-in Friend user."""
    uid = int(uid)
    security.check(db, uid, password)
    registry = Registry(db)
    with registry.cursor() as cr:
        env = api.Environment(cr, uid, {})
        user = env["res.users"].browse(uid)
        if _friend_user_requires_approval(user):
            raise AccessDenied(
                _(
                    "Your ZI Bondhu account is pending administrator approval. "
                    "Please try again later."
                )
            )
        return list_friend_helpdesk_tickets_done(
            env, limit=limit, offset=offset, lang=lang
        )


def exp_list_friend_helpdesk_ticket_stages(db, uid, password, lang=None):
    """Return helpdesk ticket stages for the ZI Bondhu (optional lang code)."""
    uid = int(uid)
    security.check(db, uid, password)
    registry = Registry(db)
    with registry.cursor() as cr:
        env = api.Environment(cr, uid, {})
        user = env["res.users"].browse(uid)
        if _friend_user_requires_approval(user):
            raise AccessDenied(
                _(
                    "Your ZI Bondhu account is pending administrator approval. "
                    "Please try again later."
                )
            )
        return list_friend_helpdesk_ticket_stages(env, lang=lang)


def exp_assign_friend_ticket_to_me(db, uid, password, ticket_id):
    """Claim a visible helpdesk ticket for the Friend user (XML-RPC legacy)."""
    uid = int(uid)
    security.check(db, uid, password)
    registry = Registry(db)
    with registry.cursor() as cr:
        env = api.Environment(cr, uid, {})
        user = env["res.users"].browse(uid)
        if _friend_user_requires_approval(user):
            raise AccessDenied(
                _(
                    "Your ZI Bondhu account is pending administrator approval. "
                    "Please try again later."
                )
            )
        result = assign_friend_ticket_to_me(env, ticket_id)
        cr.commit()
        return result


def exp_update_friend_ticket_product_serial_number(
    db, uid, password, ticket_id, product_serial_number
):
    """Store product_serial_number on a helpdesk ticket assigned to the user."""
    uid = int(uid)
    security.check(db, uid, password)
    registry = Registry(db)
    with registry.cursor() as cr:
        env = api.Environment(cr, uid, {})
        user = env["res.users"].browse(uid)
        if _friend_user_requires_approval(user):
            raise AccessDenied(
                _(
                    "Your ZI Bondhu account is pending administrator approval. "
                    "Please try again later."
                )
            )
        result = update_friend_ticket_product_serial_number(
            env, ticket_id, product_serial_number
        )
        cr.commit()
        return result


def exp_update_friend_ticket_is_product_broken(
    db, uid, password, ticket_id, is_product_broken
):
    """Store is_product_broken on a helpdesk ticket assigned to the user."""
    uid = int(uid)
    security.check(db, uid, password)
    registry = Registry(db)
    with registry.cursor() as cr:
        env = api.Environment(cr, uid, {})
        user = env["res.users"].browse(uid)
        if _friend_user_requires_approval(user):
            raise AccessDenied(
                _(
                    "Your ZI Bondhu account is pending administrator approval. "
                    "Please try again later."
                )
            )
        result = update_friend_ticket_is_product_broken(
            env, ticket_id, is_product_broken
        )
        cr.commit()
        return result


def exp_update_friend_ticket_is_without_barcode(
    db, uid, password, ticket_id, is_without_barcode
):
    """Store is_without_barcode on a helpdesk ticket assigned to the user."""
    uid = int(uid)
    security.check(db, uid, password)
    registry = Registry(db)
    with registry.cursor() as cr:
        env = api.Environment(cr, uid, {})
        user = env["res.users"].browse(uid)
        if _friend_user_requires_approval(user):
            raise AccessDenied(
                _(
                    "Your ZI Bondhu account is pending administrator approval. "
                    "Please try again later."
                )
            )
        result = update_friend_ticket_is_without_barcode(
            env, ticket_id, is_without_barcode
        )
        cr.commit()
        return result


def exp_get_friend_profile(db, uid, password):
    """Return profile for the authenticated ZI Bondhu user."""
    uid = int(uid)
    security.check(db, uid, password)
    registry = Registry(db)
    with registry.cursor() as cr:
        env = api.Environment(cr, uid, {})
        user = env["res.users"].browse(uid)
        if _friend_user_requires_approval(user):
            raise AccessDenied(
                _(
                    "Your ZI Bondhu account is pending administrator approval. "
                    "Please try again later."
                )
            )
        return get_friend_profile(env)


def _exp_friend_authenticated(db, uid, password, callback):
    uid = int(uid)
    security.check(db, uid, password)
    registry = Registry(db)
    with registry.cursor() as cr:
        env = api.Environment(cr, uid, {})
        user = env["res.users"].browse(uid)
        if _friend_user_requires_approval(user):
            raise AccessDenied(
                _(
                    "Your ZI Bondhu account is pending administrator approval. "
                    "Please try again later."
                )
            )
        return callback(env)


def exp_list_friend_products(db, uid, password, options=None):
    """Return all matching service products for the mobile catalog."""
    return _exp_friend_authenticated(
        db,
        uid,
        password,
        lambda env: list_friend_products(env, options=options),
    )


def exp_search_friend_products(db, uid, password, search, options=None):
    """Search service products for the mobile catalog."""
    return _exp_friend_authenticated(
        db,
        uid,
        password,
        lambda env: search_friend_products(env, search, options=options),
    )


def exp_list_friend_product_categories(db, uid, password, options=None):
    """Return all product categories for the mobile catalog."""
    return _exp_friend_authenticated(
        db,
        uid,
        password,
        lambda env: list_friend_product_categories(env, options=options),
    )


def exp_request_friend_bkash_number_set(
    db, uid, password, friend_bkash_number, friend_bkash_account_type
):
    """Submit a first-time bKash set request for the authenticated Friend user."""
    uid = int(uid)
    security.check(db, uid, password)
    registry = Registry(db)
    with registry.cursor() as cr:
        env = api.Environment(cr, uid, {})
        user = env["res.users"].browse(uid)
        if _friend_user_requires_approval(user):
            raise AccessDenied(
                _(
                    "Your ZI Bondhu account is pending administrator approval. "
                    "Please try again later."
                )
            )
        result = request_friend_bkash_number_set(
            env, friend_bkash_number, friend_bkash_account_type
        )
        cr.commit()
        return result


def exp_request_friend_bkash_number_update(
    db, uid, password, friend_bkash_number, friend_bkash_account_type
):
    """Submit a bKash update request for the authenticated Friend user."""
    uid = int(uid)
    security.check(db, uid, password)
    registry = Registry(db)
    with registry.cursor() as cr:
        env = api.Environment(cr, uid, {})
        user = env["res.users"].browse(uid)
        if _friend_user_requires_approval(user):
            raise AccessDenied(
                _(
                    "Your ZI Bondhu account is pending administrator approval. "
                    "Please try again later."
                )
            )
        result = request_friend_bkash_number_update(
            env, friend_bkash_number, friend_bkash_account_type
        )
        cr.commit()
        return result


def exp_list_friend_pending_bkash_requests(db, uid, password):
    """Return pending bKash requests for the authenticated Friend user."""
    uid = int(uid)
    security.check(db, uid, password)
    registry = Registry(db)
    with registry.cursor() as cr:
        env = api.Environment(cr, uid, {})
        user = env["res.users"].browse(uid)
        if _friend_user_requires_approval(user):
            raise AccessDenied(
                _(
                    "Your ZI Bondhu account is pending administrator approval. "
                    "Please try again later."
                )
            )
        return list_friend_pending_bkash_requests(env)


def exp_close_friend_ticket(db, uid, password, ticket_id):
    """Close a helpdesk ticket assigned to the logged-in Friend user."""
    uid = int(uid)
    security.check(db, uid, password)
    registry = Registry(db)
    with registry.cursor() as cr:
        env = api.Environment(cr, uid, {})
        user = env["res.users"].browse(uid)
        if _friend_user_requires_approval(user):
            raise AccessDenied(
                _(
                    "Your ZI Bondhu account is pending administrator approval. "
                    "Please try again later."
                )
            )
        result = close_friend_ticket(env, ticket_id)
        cr.commit()
        return result


def exp_set_friend_ticket_payment_requested(db, uid, password, ticket_id):
    """Move an assigned ticket to Payment Requested for the Friend user."""
    uid = int(uid)
    security.check(db, uid, password)
    registry = Registry(db)
    with registry.cursor() as cr:
        env = api.Environment(cr, uid, {})
        user = env["res.users"].browse(uid)
        if _friend_user_requires_approval(user):
            raise AccessDenied(
                _(
                    "Your ZI Bondhu account is pending administrator approval. "
                    "Please try again later."
                )
            )
        result = set_friend_ticket_payment_requested(env, ticket_id)
        cr.commit()
        return result


def exp_post_friend_ticket_log_note(db, uid, password, ticket_id, note):
    """Store technician_note HTML on a helpdesk ticket assigned to the Friend user."""
    uid = int(uid)
    security.check(db, uid, password)
    registry = Registry(db)
    with registry.cursor() as cr:
        env = api.Environment(cr, uid, {})
        user = env["res.users"].browse(uid)
        if _friend_user_requires_approval(user):
            raise AccessDenied(
                _(
                    "Your ZI Bondhu account is pending administrator approval. "
                    "Please try again later."
                )
            )
        result = post_friend_ticket_log_note(env, ticket_id, note)
        cr.commit()
        return result


def exp_get_friend_dashboard(db, uid, password):
    """Return ZI Bondhu dashboard stats for the logged-in user."""
    uid = int(uid)
    security.check(db, uid, password)
    registry = Registry(db)
    with registry.cursor() as cr:
        env = api.Environment(cr, uid, {})
        user = env["res.users"].browse(uid)
        if _friend_user_requires_approval(user):
            raise AccessDenied(
                _(
                    "Your ZI Bondhu account is pending administrator approval. "
                    "Please try again later."
                )
            )
        return get_friend_dashboard(env)


odoo_common.exp_login_friend = exp_login_friend
odoo_common.exp_signup_friend = exp_signup_friend
odoo_common.exp_list_friend_companies = exp_list_friend_companies
odoo_common.exp_list_friend_divisions = exp_list_friend_divisions
odoo_common.exp_list_friend_districts = exp_list_friend_districts
odoo_common.exp_list_friend_upazilas = exp_list_friend_upazilas
odoo_common.exp_list_friend_postcodes = exp_list_friend_postcodes
odoo_common.exp_list_friend_helpdesk_tickets = exp_list_friend_helpdesk_tickets
odoo_common.exp_list_friend_helpdesk_tickets_done = (
    exp_list_friend_helpdesk_tickets_done
)
odoo_common.exp_list_friend_helpdesk_ticket_stages = (
    exp_list_friend_helpdesk_ticket_stages
)
odoo_common.exp_assign_friend_ticket_to_me = exp_assign_friend_ticket_to_me
odoo_common.exp_update_friend_ticket_product_serial_number = (
    exp_update_friend_ticket_product_serial_number
)
odoo_common.exp_update_friend_ticket_is_product_broken = (
    exp_update_friend_ticket_is_product_broken
)
odoo_common.exp_update_friend_ticket_is_without_barcode = (
    exp_update_friend_ticket_is_without_barcode
)
odoo_common.exp_get_friend_profile = exp_get_friend_profile
odoo_common.exp_list_friend_products = exp_list_friend_products
odoo_common.exp_search_friend_products = exp_search_friend_products
odoo_common.exp_list_friend_product_categories = exp_list_friend_product_categories
odoo_common.exp_request_friend_bkash_number_set = exp_request_friend_bkash_number_set
odoo_common.exp_request_friend_bkash_number_update = (
    exp_request_friend_bkash_number_update
)
odoo_common.exp_list_friend_pending_bkash_requests = (
    exp_list_friend_pending_bkash_requests
)
odoo_common.exp_close_friend_ticket = exp_close_friend_ticket
odoo_common.exp_set_friend_ticket_payment_requested = (
    exp_set_friend_ticket_payment_requested
)
odoo_common.exp_post_friend_ticket_log_note = exp_post_friend_ticket_log_note
odoo_common.exp_get_friend_dashboard = exp_get_friend_dashboard
