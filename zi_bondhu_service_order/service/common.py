# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo import api
from odoo.exceptions import AccessDenied
from odoo.modules.registry import Registry
from odoo.service import common as odoo_common, security
from odoo.tools.translate import _

from odoo.addons.zi_bondhu_app.friend_signup import _friend_user_requires_approval

from ..friend_service_order_api import (
    add_friend_service_order_line,
    confirm_friend_ticket_billing,
    download_friend_service_order_invoice_pdf,
    get_friend_company_service_order,
    get_friend_service_order,
    get_or_create_friend_service_order,
    list_friend_service_order_lines,
    mark_friend_service_order_paid_to_technician,
    mark_friend_service_order_paid_via_portal,
    remove_friend_service_order_line,
)


def _checked_friend_env(db, uid, password):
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
        yield env


def exp_get_or_create_friend_service_order(db, uid, password, ticket_id, lang=None):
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
        return get_or_create_friend_service_order(env, ticket_id, lang=lang)


def exp_get_friend_company_service_order(db, uid, password, ticket_ids):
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
        return get_friend_company_service_order(env, ticket_ids)


def exp_get_friend_service_order(db, uid, password, order_id, lang=None):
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
        return get_friend_service_order(env, order_id, lang=lang)


def exp_list_friend_service_order_lines(db, uid, password, order_id, lang=None):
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
        return list_friend_service_order_lines(env, order_id, lang=lang)


def exp_add_friend_service_order_line(
    db, uid, password, order_id, product_id, quantity=1.0, price_unit=None
):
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
        return add_friend_service_order_line(
            env,
            order_id,
            product_id,
            quantity=quantity,
            price_unit=price_unit,
        )


def exp_remove_friend_service_order_line(db, uid, password, order_id, line_id):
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
        return remove_friend_service_order_line(env, order_id, line_id)


def exp_confirm_friend_ticket_billing(db, uid, password, ticket_id):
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
        return confirm_friend_ticket_billing(env, ticket_id)


def exp_mark_friend_service_order_paid_via_portal(
    db, uid, password, order_id, portal_payment_reference, payment_date=None
):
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
        return mark_friend_service_order_paid_via_portal(
            env,
            order_id,
            portal_payment_reference,
            payment_date=payment_date,
        )


def exp_mark_friend_service_order_paid_to_technician(db, uid, password, order_id):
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
        return mark_friend_service_order_paid_to_technician(env, order_id)


def exp_download_friend_service_order_invoice_pdf(db, uid, password, order_id):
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
        return download_friend_service_order_invoice_pdf(env, order_id)


odoo_common.exp_get_or_create_friend_service_order = (
    exp_get_or_create_friend_service_order
)
odoo_common.exp_get_friend_company_service_order = (
    exp_get_friend_company_service_order
)
odoo_common.exp_get_friend_service_order = exp_get_friend_service_order
odoo_common.exp_list_friend_service_order_lines = exp_list_friend_service_order_lines
odoo_common.exp_add_friend_service_order_line = exp_add_friend_service_order_line
odoo_common.exp_remove_friend_service_order_line = (
    exp_remove_friend_service_order_line
)
odoo_common.exp_confirm_friend_ticket_billing = exp_confirm_friend_ticket_billing
odoo_common.exp_mark_friend_service_order_paid_via_portal = (
    exp_mark_friend_service_order_paid_via_portal
)
odoo_common.exp_mark_friend_service_order_paid_to_technician = (
    exp_mark_friend_service_order_paid_to_technician
)
odoo_common.exp_download_friend_service_order_invoice_pdf = (
    exp_download_friend_service_order_invoice_pdf
)
