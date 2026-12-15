# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo.exceptions import UserError
from odoo.tools.translate import _

from odoo.addons.zi_bondhu_app.friend_constants import user_is_friend
from odoo.addons.zi_bondhu_app.friend_helpdesk_api import _resolve_friend_api_lang
from odoo.addons.zi_bondhu_app.friend_media import service_order_invoice_pdf_descriptor


DEFAULT_FRIEND_SOR_LANG = "bn_IN"


def _parse_friend_lang_arg(env, value):
    """Accept ``\"bn_IN\"`` or ``{\"lang\": \"bn_IN\"}``; default to ``bn_IN``."""
    if isinstance(value, dict):
        value = value.get("lang")
    if value in (None, "", False):
        installed = dict(env["res.lang"].get_installed())
        if DEFAULT_FRIEND_SOR_LANG in installed:
            return DEFAULT_FRIEND_SOR_LANG
        return _resolve_friend_api_lang(env, None)
    return _resolve_friend_api_lang(env, value)


def _parse_positive_int(value, label):
    try:
        value = int(value)
    except (TypeError, ValueError) as exc:
        raise UserError(_("%s must be a numeric id.") % label) from exc
    if value <= 0:
        raise UserError(_("%s must be a positive integer.") % label)
    return value


def _parse_qty(value):
    try:
        qty = float(value)
    except (TypeError, ValueError) as exc:
        raise UserError(_("quantity must be a number.")) from exc
    if qty <= 0:
        raise UserError(_("quantity must be greater than zero."))
    return qty


def _parse_price_unit(value):
    if value in (None, "", False):
        return None
    try:
        price = float(value)
    except (TypeError, ValueError) as exc:
        raise UserError(_("price_unit must be a number.")) from exc
    if price < 0:
        raise UserError(_("price_unit must be zero or greater."))
    return price


def _require_friend(env):
    if not user_is_friend(env.user):
        raise UserError(_("Only ZI Bondhu users can access service orders this way."))


def _friend_owned_ticket(env, ticket_id):
    _require_friend(env)
    ticket_id = _parse_positive_int(ticket_id, _("ticket_id"))
    ticket = env["helpdesk.ticket"].sudo().browse(ticket_id)
    if not ticket.exists():
        raise UserError(_("Helpdesk ticket not found."))
    if ticket.user_id.id != env.user.id:
        raise UserError(_("You are not allowed to access this helpdesk ticket."))
    return ticket


def _require_customer_bill(charge):
    if charge.payer_type != "customer":
        raise UserError(
            _(
                "This service order is paid by the company and cannot be "
                "changed from the app."
            )
        )


def _friend_owned_order(env, order_id):
    _require_friend(env)
    order_id = _parse_positive_int(order_id, _("service_order_id"))
    charge = env["friend.service.order"].sudo().browse(order_id)
    if not charge.exists():
        raise UserError(_("Service Order not found."))
    if charge.technician_id.id != env.user.id:
        raise UserError(_("You are not allowed to access this service order."))
    return charge


def _serialize_line(line, lang=None):
    product = line.product_id
    if product and lang:
        product = product.with_context(lang=lang)
    taxes = line.tax_ids
    if taxes and lang:
        taxes = taxes.with_context(lang=lang)
    product_name = product.display_name if product else False
    return {
        "id": line.id,
        "order_id": line.order_id.id,
        "product_id": product.id if product else False,
        "product_name": product_name,
        # Prefer translated product label when a product is set (line.name is stored EN).
        "name": product_name or line.name or False,
        "quantity": line.quantity,
        "price_unit": line.price_unit,
        "tax_ids": taxes.ids,
        "tax_names": taxes.mapped("name"),
        "price_subtotal": line.price_subtotal,
        "price_tax": line.price_tax,
        "price_total": line.price_total,
        "line_type": line.line_type,
        "is_service_fee": bool(line.is_service_fee),
        "convenience_ok": bool(product.convenience_ok) if product else False,
    }


def _serialize_order(charge, lang=None):
    return {
        "id": charge.id,
        "name": charge.name,
        "payer_type": charge.payer_type,
        "state": charge.state,
        "ticket_id": charge.ticket_id.id,
        "ticket_number": charge.ticket_number or False,
        "partner_id": charge.partner_id.id,
        "partner_name": charge.partner_id.display_name,
        "technician_id": charge.technician_id.id,
        "amount_untaxed": charge.amount_untaxed,
        "amount_tax": charge.amount_tax,
        "amount_total": charge.amount_total,
        "currency_id": charge.currency_id.id,
        "portal_payment_reference": charge.portal_payment_reference or False,
        "portal_payment_date": (
            fields_date(charge.portal_payment_date)
            if charge.portal_payment_date
            else False
        ),
        "lines": [
            _serialize_line(line, lang=lang)
            for line in charge.line_ids.sorted(key=lambda line: (line.sequence, line.id))
        ],
    }


def fields_date(value):
    return value.isoformat() if value else False


def get_or_create_friend_service_order(env, ticket_id, lang=None):
    """Ensure the single service order for the ticket; return it."""
    ticket = _friend_owned_ticket(env, ticket_id)
    lang = _parse_friend_lang_arg(env, lang)
    order = env["friend.service.order"].sudo().get_or_create_for_ticket(
        ticket, technician=env.user
    )
    return {
        "success": True,
        "ticket_id": ticket.id,
        "lang": lang,
        "service_order": _serialize_order(order, lang=lang),
    }


def get_friend_company_service_order(env, ticket_ids):
    """Read-only company fee orders for Done tickets assigned to this Friend.

    Tickets that are not Done, or that have no company order, are omitted.
    """
    if isinstance(ticket_ids, int) or (
        isinstance(ticket_ids, str) and str(ticket_ids).strip().isdigit()
    ):
        ticket_ids = [ticket_ids]
    if not isinstance(ticket_ids, (list, tuple)) or not ticket_ids:
        raise UserError(_("ticket_ids is required."))
    done = env.ref(
        "helpdesk_mgmt.helpdesk_ticket_stage_done", raise_if_not_found=False
    )
    orders = []
    for ticket_id in ticket_ids:
        ticket = _friend_owned_ticket(env, ticket_id)
        if not done or ticket.stage_id != done:
            continue
        charge = (
            env["friend.service.order"]
            .sudo()
            .search(
                [
                    ("ticket_id", "=", ticket.id),
                    ("payer_type", "=", "company"),
                    ("state", "!=", "cancelled"),
                ],
                limit=1,
            )
        )
        if charge:
            orders.append(_serialize_order(charge))
    return {
        "success": True,
        "service_orders": orders,
    }


def get_friend_service_order(env, order_id, lang=None):
    charge = _friend_owned_order(env, order_id)
    _require_customer_bill(charge)
    lang = _parse_friend_lang_arg(env, lang)
    return {
        "success": True,
        "lang": lang,
        "service_order": _serialize_order(charge, lang=lang),
    }


def list_friend_service_order_lines(env, order_id, lang=None):
    charge = _friend_owned_order(env, order_id)
    _require_customer_bill(charge)
    lang = _parse_friend_lang_arg(env, lang)
    return {
        "success": True,
        "lang": lang,
        "service_order_id": charge.id,
        "name": charge.name,
        "state": charge.state,
        "amount_total": charge.amount_total,
        "lines": [
            _serialize_line(line, lang=lang)
            for line in charge.line_ids.sorted(key=lambda line: line.id)
        ],
    }


def add_friend_service_order_line(
    env, order_id, product_id, quantity=1.0, price_unit=None
):
    charge = _friend_owned_order(env, order_id)
    _require_customer_bill(charge)
    if charge.state != "draft":
        raise UserError(_("You can only add lines on a draft service order."))
    product_id = _parse_positive_int(product_id, _("product_id"))
    qty = _parse_qty(quantity if quantity is not None else 1.0)
    parsed_price = _parse_price_unit(price_unit)

    product = env["product.product"].sudo().browse(product_id)
    if not product.exists():
        raise UserError(_("Product not found."))
    category = charge.ticket_id.category_id
    if (
        category
        and category.service_fee_applicable
        and category.service_fee_paid_by_company
        and category.service_fee_product_id
        and product == category.service_fee_product_id
    ):
        raise UserError(
            _(
                "The service fee is paid by the company and cannot be added "
                "to the customer bill."
            )
        )
    if not product.service_ok:
        raise UserError(_("This product cannot be added from the ZI Bondhu app."))

    line_vals = {
        "product_id": product.id,
        "quantity": qty,
        "line_type": "paid_spare_part",
    }
    if product.convenience_ok:
        if parsed_price is None:
            raise UserError(_("price_unit is required for convenience products."))
        line_vals["price_unit"] = parsed_price
    elif parsed_price is not None:
        line_vals["price_unit"] = parsed_price

    charge.write({"line_ids": [(0, 0, line_vals)]})
    new_line = charge.line_ids.filtered(
        lambda line: line.product_id.id == product.id
    ).sorted(key=lambda line: line.id)[-1:]
    return {
        "success": True,
        "service_order_id": charge.id,
        "line": _serialize_line(new_line) if new_line else False,
        "lines": [
            _serialize_line(line)
            for line in charge.line_ids.sorted(key=lambda line: line.id)
        ],
        "amount_total": charge.amount_total,
    }


def remove_friend_service_order_line(env, order_id, line_id):
    charge = _friend_owned_order(env, order_id)
    _require_customer_bill(charge)
    if charge.state != "draft":
        raise UserError(
            _("You can only remove lines on a draft service order.")
        )
    line_id = _parse_positive_int(line_id, _("line_id"))
    line = charge.line_ids.filtered(lambda sol: sol.id == line_id)
    if not line:
        raise UserError(_("Service order line not found on this record."))
    if line.is_service_fee:
        raise UserError(_("The technician service fee cannot be removed."))
    line.unlink()
    return {
        "success": True,
        "service_order_id": charge.id,
        "removed_line_id": line_id,
        "lines": [
            _serialize_line(sol)
            for sol in charge.line_ids.sorted(key=lambda sol: sol.id)
        ],
        "amount_total": charge.amount_total,
    }


def confirm_friend_ticket_billing(env, ticket_id):
    """Confirm the single service order for the visit."""
    ticket = _friend_owned_ticket(env, ticket_id)
    Order = env["friend.service.order"].sudo()
    Order.get_or_create_for_ticket(ticket, technician=env.user)
    records = Order.confirm_visit_billing(ticket)
    order = records[:1]
    return {
        "success": True,
        "ticket_id": ticket.id,
        "service_order": _serialize_order(order) if order else False,
    }


def mark_friend_service_order_paid_via_portal(
    env, order_id, portal_payment_reference, payment_date=None
):
    charge = _friend_owned_order(env, order_id)
    _require_customer_bill(charge)
    charge.action_mark_paid_via_portal(
        portal_payment_reference, payment_date=payment_date
    )
    return {
        "success": True,
        "service_order": _serialize_order(charge),
    }


def mark_friend_service_order_paid_to_technician(env, order_id):
    charge = _friend_owned_order(env, order_id)
    _require_customer_bill(charge)
    charge.action_mark_paid_to_technician()
    return {
        "success": True,
        "service_order": _serialize_order(charge),
    }


def download_friend_service_order_invoice_pdf(env, order_id):
    """Return a short-lived signed URL for the SOR invoice or company worksheet."""
    charge = _friend_owned_order(env, order_id)
    filename = (charge.name or "invoice").replace("/", "_") + ".pdf"
    media = service_order_invoice_pdf_descriptor(env, charge, uid=env.user.id)
    return {
        "success": True,
        "service_order_id": charge.id,
        "name": charge.name,
        "filename": filename,
        "mimetype": "application/pdf",
        "pdf_url": media["url"],
        "expires_at": media["expires_at"],
        "expires_in": media["expires_in"],
        "refresh": media["refresh"],
    }
