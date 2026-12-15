# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo.exceptions import UserError
from odoo.tools.translate import _

from odoo.addons.zi_bondhu_app.controllers import rpc as friend_rpc
from odoo.addons.zi_bondhu_app.friend_rpc_session import require_friend_request_env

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

_SCR_RPC_METHODS = frozenset(
    {
        "get_or_create_friend_service_order",
        "get_friend_service_order",
        "get_friend_company_service_order",
        "list_friend_service_order_lines",
        "add_friend_service_order_line",
        "remove_friend_service_order_line",
        "confirm_friend_ticket_billing",
        "mark_friend_service_order_paid_via_portal",
        "mark_friend_service_order_paid_to_technician",
        "download_friend_service_order_invoice_pdf",
    }
)

friend_rpc._FRIEND_RPC_METHODS = frozenset(
    set(friend_rpc._FRIEND_RPC_METHODS) | set(_SCR_RPC_METHODS)
)

_original_jsonrpc = friend_rpc.RPC.jsonrpc


def _dispatch_scr_session(method, args):
    """Service-order Friend methods: session cookie only (no uid/password)."""
    env = require_friend_request_env()
    args = args or []

    if method == "get_or_create_friend_service_order":
        if len(args) < 1:
            raise UserError(
                _(
                    "get_or_create_friend_service_order requires argument: "
                    "ticket_id."
                )
            )
        lang = args[1] if len(args) > 1 else None
        return get_or_create_friend_service_order(env, args[0], lang=lang)
    if method == "get_friend_company_service_order":
        if len(args) < 1:
            raise UserError(
                _(
                    "get_friend_company_service_order requires argument: "
                    "ticket_ids."
                )
            )
        return get_friend_company_service_order(env, args[0])
    if method == "get_friend_service_order":
        if len(args) < 1:
            raise UserError(
                _("get_friend_service_order requires argument: service_order_id.")
            )
        lang = args[1] if len(args) > 1 else None
        return get_friend_service_order(env, args[0], lang=lang)
    if method == "list_friend_service_order_lines":
        if len(args) < 1:
            raise UserError(
                _(
                    "list_friend_service_order_lines requires argument: "
                    "service_order_id."
                )
            )
        lang = args[1] if len(args) > 1 else None
        return list_friend_service_order_lines(env, args[0], lang=lang)
    if method == "add_friend_service_order_line":
        if len(args) < 2:
            raise UserError(
                _(
                    "add_friend_service_order_line requires arguments: "
                    "service_order_id, product_id, [quantity, price_unit]."
                )
            )
        quantity = args[2] if len(args) > 2 else 1.0
        price_unit = args[3] if len(args) > 3 else None
        return add_friend_service_order_line(
            env,
            args[0],
            args[1],
            quantity=quantity,
            price_unit=price_unit,
        )
    if method == "remove_friend_service_order_line":
        if len(args) < 2:
            raise UserError(
                _(
                    "remove_friend_service_order_line requires arguments: "
                    "service_order_id, line_id."
                )
            )
        return remove_friend_service_order_line(env, args[0], args[1])
    if method == "confirm_friend_ticket_billing":
        if len(args) < 1:
            raise UserError(
                _("confirm_friend_ticket_billing requires argument: ticket_id.")
            )
        return confirm_friend_ticket_billing(env, args[0])
    if method == "mark_friend_service_order_paid_via_portal":
        if len(args) < 2:
            raise UserError(
                _(
                    "mark_friend_service_order_paid_via_portal requires "
                    "arguments: service_order_id, portal_payment_reference, "
                    "[payment_date]."
                )
            )
        payment_date = args[2] if len(args) > 2 else None
        return mark_friend_service_order_paid_via_portal(
            env,
            args[0],
            args[1],
            payment_date=payment_date,
        )
    if method == "mark_friend_service_order_paid_to_technician":
        if len(args) < 1:
            raise UserError(
                _(
                    "mark_friend_service_order_paid_to_technician requires "
                    "argument: service_order_id."
                )
            )
        return mark_friend_service_order_paid_to_technician(env, args[0])
    if method == "download_friend_service_order_invoice_pdf":
        if len(args) < 1:
            raise UserError(
                _(
                    "download_friend_service_order_invoice_pdf requires "
                    "argument: service_order_id."
                )
            )
        return download_friend_service_order_invoice_pdf(env, args[0])
    raise UserError(_("Unknown service order method: %s") % method)


def _jsonrpc_with_scr(self, service, method, args):
    if service == "common" and method in _SCR_RPC_METHODS:
        return _dispatch_scr_session(method, args)
    return _original_jsonrpc(self, service, method, args)


friend_rpc.RPC.jsonrpc = _jsonrpc_with_scr
