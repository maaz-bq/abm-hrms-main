# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo.exceptions import UserError
from odoo.tools import is_html_empty
from odoo.tools.translate import _

from .friend_constants import (
    HELPDESK_STAGE_DONE_XMLID,
    HELPDESK_STAGE_EXCLUDED_FROM_ACTIVE_LIST_XMLIDS,
    HELPDESK_STAGE_PAYMENT_REQUESTED_XMLID,
    user_is_friend,
)

DONE_STAGE_XMLID = HELPDESK_STAGE_DONE_XMLID
PAYMENT_REQUESTED_STAGE_XMLID = HELPDESK_STAGE_PAYMENT_REQUESTED_XMLID
IN_PROGRESS_STAGE_XMLID = "helpdesk_mgmt.helpdesk_ticket_stage_in_progress"


def _require_friend_list_user(env):
    user = env.user
    check = user.sudo()
    if not (check.share and user_is_friend(check)):
        raise UserError(_("Only ZI Bondhu users can list helpdesk tickets."))
    return user


def _parse_list_pagination(limit, offset):
    parsed_limit = None
    if limit not in (None, "", False):
        try:
            parsed_limit = int(limit)
        except (TypeError, ValueError) as exc:
            raise UserError(_("limit must be a positive integer.")) from exc
        if parsed_limit <= 0:
            raise UserError(_("limit must be a positive integer."))
    if offset in (None, "", False):
        offset = 0
    else:
        try:
            offset = int(offset)
        except (TypeError, ValueError) as exc:
            raise UserError(_("offset must be zero or a positive integer.")) from exc
    if offset < 0:
        raise UserError(_("offset must be zero or a positive integer."))
    return parsed_limit, offset


def _build_friend_ticket_location_domain(env, user):
    """Unassigned ticket location domain aligned with FCM recipient selection."""
    upazila_id = user.upazila_id.id if user.upazila_id else False
    district_id = user.district_id.id if user.district_id else False
    covered_upazila_ids = env[
        "helpdesk.fcm.service"
    ].friend_upazila_ids_with_fcm_recipients()

    district_fallback = [
        "&",
        ("district_id", "=", district_id),
        "|",
        ("upazila_id", "=", False),
        ("upazila_id", "not in", covered_upazila_ids or [0]),
    ]

    if upazila_id and district_id:
        return ["|", ("upazila_id", "=", upazila_id)] + district_fallback
    if upazila_id:
        return [("upazila_id", "=", upazila_id)]
    if district_id:
        return district_fallback
    return [("id", "=", False)]


def _build_friend_ticket_visibility_domain(env):
    """Assigned to the user, or unassigned using FCM location matching."""
    user = env.user
    location_domain = _build_friend_ticket_location_domain(env, user)
    return [
        "|",
        ("user_id", "=", user.id),
        "&",
        ("user_id", "=", False),
    ] + location_domain


def _friend_helpdesk_stage_ids(env, xmlids):
    stages = env["helpdesk.ticket.stage"]
    for xmlid in xmlids:
        stage = env.ref(xmlid, raise_if_not_found=False)
        if stage:
            stages |= stage
    return stages.ids


def _resolve_friend_api_lang(env, lang=None):
    """Return a valid lang code for Friend API reads (default: user language)."""
    if lang not in (None, "", False):
        lang = str(lang).strip()
        installed = dict(env["res.lang"].get_installed())
        if lang not in installed:
            raise UserError(_("Language '%s' is not installed.", lang))
        return lang
    return env.user.lang or "en_US"


def _friend_helpdesk_stage_row(stage):
    return {
        "id": stage.id,
        "name": stage.name,
        "sequence": stage.sequence,
        "unattended": bool(stage.unattended),
        "closed": bool(stage.closed),
        "close_from_portal": bool(stage.close_from_portal),
        "fold": bool(stage.fold),
    }


def list_friend_helpdesk_ticket_stages(env, lang=None):
    """Return active helpdesk ticket stages for the ZI Bondhu (translated names)."""
    user = _require_friend_list_user(env)
    lang = _resolve_friend_api_lang(env, lang)
    company = user.company_id
    stages = (
        env["helpdesk.ticket.stage"]
        .with_context(lang=lang)
        .search(
            [
                ("active", "=", True),
                "|",
                ("company_id", "=", False),
                ("company_id", "=", company.id),
            ],
            order="sequence, id",
        )
    )
    return {
        "success": True,
        "lang": lang,
        "stages": [_friend_helpdesk_stage_row(stage) for stage in stages],
    }


def _friend_partner_full_address(partner):
    if not partner:
        return False
    if partner.street:
        return partner.street
    parts = [
        part
        for part in (
            partner.street2,
            partner.city,
            partner.zip,
            partner.country_id.name if partner.country_id else False,
        )
        if part
    ]
    return ", ".join(parts) if parts else False


def _friend_ticket_partner_sudo(ticket):
    """Portal technicians may not read res.partner on ticket contacts."""
    if not ticket.partner_id:
        return ticket.env["res.partner"]
    return ticket.env["res.partner"].sudo().browse(ticket.partner_id.id)


def _friend_ticket_product_sudo(ticket):
    """Portal technicians may not read all product.product records."""
    ticket_model = ticket.env["helpdesk.ticket"]
    if "product_id" not in ticket_model._fields or not ticket.product_id:
        return ticket.env["product.product"]
    return ticket.env["product.product"].sudo().browse(ticket.product_id.id)


def _friend_ticket_category_sudo(ticket):
    """Portal technicians may not read helpdesk.ticket.category (company rules)."""
    if not ticket.category_id:
        return ticket.env["helpdesk.ticket.category"]
    return ticket.env["helpdesk.ticket.category"].sudo().browse(ticket.category_id.id)


def _serialize_friend_ticket_list_item(ticket, lang=None):
    lang = lang or ticket.env.user.lang or "en_US"
    partner = _friend_ticket_partner_sudo(ticket)
    product = _friend_ticket_product_sudo(ticket)
    if product:
        product = product.with_context(lang=lang)
    category = _friend_ticket_category_sudo(ticket)
    if category:
        category = category.with_context(lang=lang)
    stage = ticket.stage_id
    if stage:
        stage = stage.with_context(lang=lang)
    ticket_model = ticket.env["helpdesk.ticket"]
    item = {
        "id": ticket.id,
        "name": ticket.name or False,
        "number": ticket.number or False,
        "description": ticket.description or False,
        "technician_note": ticket.technician_note or False,
        "contact_person_number": ticket.contact_person_number or False,
        "partner_id": partner.id if partner else False,
        "partner_name": partner.name if partner else ticket.partner_name or False,
        "customer_name": partner.name if partner else ticket.partner_name or False,
        "full_address": _friend_partner_full_address(partner),
        "product_id": product.id if product else False,
        "product_name": product.display_name if product else False,
        "product_type": ticket.product_type or False,
        "model_name": ticket.model_name or False,
        "is_product_broken": ticket.is_product_broken,
        "is_without_barcode": ticket.is_without_barcode,
        "product_serial_number": ticket.product_serial_number or False,
        "service_order_ids": ticket.service_order_ids.ids
        if "service_order_ids" in ticket_model._fields
        else [],
        "service_orders": [
            {
                "id": order.id,
                "payer_type": order.payer_type,
                "state": order.state,
                "amount_total": order.amount_total,
            }
            for order in ticket.service_order_ids
        ]
        if "service_order_ids" in ticket_model._fields
        else [],
        "service_fee_paid_by_company": bool(
            category.service_fee_applicable and category.service_fee_paid_by_company
        )
        if category
        else False,
        "stage_id": stage.id if stage else False,
        "stage_name": stage.name if stage else False,
        "category_id": category.id if category else False,
        "service_type": category.name if category else False,
        "service_fee_applicable": category.service_fee_applicable
        if category
        else False,
        "service_fee_product_id": category.service_fee_product_id.id
        if category and category.service_fee_applicable
        else False,
        "upazila_id": ticket.upazila_id.id if ticket.upazila_id else False,
        "upazila_name": ticket.upazila_id.name if ticket.upazila_id else False,
        "user_id": ticket.user_id.id if ticket.user_id else False,
        "user_name": ticket.user_id.name if ticket.user_id else False,
    }
    if "crm_ticket_number" in ticket_model._fields:
        item["crm_ticket_number"] = ticket.crm_ticket_number or False
    return item


def _search_friend_helpdesk_tickets(env, domain, limit, offset, lang=None):
    # sudo: global helpdesk company record rules hide tickets when the Friend
    # user's allowed companies differ from the ticket company. Visibility is
    # enforced by `domain` (assignee + location + stage), not by company.
    ticket_model = env["helpdesk.ticket"].sudo()
    total_count = ticket_model.search_count(domain)
    search_kwargs = {"order": "create_date desc, id desc", "offset": offset}
    if limit is not None:
        search_kwargs["limit"] = limit
    tickets = ticket_model.search(domain, **search_kwargs)
    lang = _resolve_friend_api_lang(env, lang)
    return {
        "success": True,
        "lang": lang,
        "count": total_count,
        "limit": limit if limit is not None else False,
        "offset": offset,
        "tickets": [
            _serialize_friend_ticket_list_item(ticket, lang=lang)
            for ticket in tickets
        ],
    }


def list_friend_helpdesk_tickets(env, limit=None, offset=None, lang=None):
    """List active helpdesk tickets visible to the ZI Bondhu user."""
    _require_friend_list_user(env)
    limit, offset = _parse_list_pagination(limit, offset)
    excluded_stage_ids = _friend_helpdesk_stage_ids(
        env, HELPDESK_STAGE_EXCLUDED_FROM_ACTIVE_LIST_XMLIDS
    )
    domain = _build_friend_ticket_visibility_domain(env)
    if excluded_stage_ids:
        domain = domain + [("stage_id", "not in", excluded_stage_ids)]
    return _search_friend_helpdesk_tickets(
        env, domain, limit, offset, lang=lang
    )


def list_friend_helpdesk_tickets_done(env, limit=None, offset=None, lang=None):
    """List completed helpdesk tickets visible to the ZI Bondhu user."""
    _require_friend_list_user(env)
    limit, offset = _parse_list_pagination(limit, offset)
    done_stage = env.ref(DONE_STAGE_XMLID, raise_if_not_found=False)
    if not done_stage:
        raise UserError(_("Done helpdesk stage is not configured."))
    domain = _build_friend_ticket_visibility_domain(env) + [
        ("stage_id", "=", done_stage.id)
    ]
    return _search_friend_helpdesk_tickets(
        env, domain, limit, offset, lang=lang
    )


def _normalize_product_serial_number(value):
    if value in (None, "", False):
        return False
    return str(value).strip() or False


def _parse_boolean(value, field_name):
    if isinstance(value, bool):
        return value
    if value in (None, "", False):
        return False
    if isinstance(value, int):
        return bool(value)
    if isinstance(value, str):
        key = value.strip().lower()
        if key in {"true", "1", "yes", "y"}:
            return True
        if key in {"false", "0", "no", "n"}:
            return False
    raise UserError(_("Invalid boolean for %s: %s") % (field_name, value))


def _get_assigned_friend_ticket(env, ticket_id):
    user = env.user
    check = user.sudo()
    if not (check.share and user_is_friend(check)):
        raise UserError(_("Only ZI Bondhu users can update helpdesk tickets."))

    try:
        ticket_id = int(ticket_id)
    except (TypeError, ValueError) as exc:
        raise UserError(_("ticket_id must be a numeric id.")) from exc
    if ticket_id <= 0:
        raise UserError(_("ticket_id must be a positive integer."))

    ticket = env["helpdesk.ticket"].sudo().browse(ticket_id)
    if not ticket.exists():
        raise UserError(_("Helpdesk ticket not found."))
    if ticket.user_id != user:
        raise UserError(_("You are not allowed to update this helpdesk ticket."))
    return ticket


def assign_friend_ticket_to_me(env, ticket_id):
    """Claim an unassigned visible ticket for the logged-in Friend user."""
    user = _require_friend_list_user(env)
    try:
        ticket_id = int(ticket_id)
    except (TypeError, ValueError) as exc:
        raise UserError(_("ticket_id must be a numeric id.")) from exc
    if ticket_id <= 0:
        raise UserError(_("ticket_id must be a positive integer."))

    ticket = env["helpdesk.ticket"].sudo().browse(ticket_id)
    if not ticket.exists():
        raise UserError(_("Helpdesk ticket not found."))

    # Reuse model rules (visibility + already-assigned checks).
    env["helpdesk.ticket"].browse(ticket.id).assign_to_me()
    ticket.invalidate_recordset()
    ticket = env["helpdesk.ticket"].sudo().browse(ticket_id)

    return {
        "success": True,
        "action": "assigned",
        "ticket_id": ticket.id,
        "number": ticket.number,
        "user_id": ticket.user_id.id,
        "stage_id": ticket.stage_id.id,
        "stage_name": ticket.stage_id.name,
        "assigned_to": user.name,
    }


def update_friend_ticket_product_serial_number(env, ticket_id, product_serial_number):
    """Store product_serial_number and start service (In Progress stage)."""
    ticket = _get_assigned_friend_ticket(env, ticket_id)
    serial = _normalize_product_serial_number(product_serial_number)
    vals = {"product_serial_number": serial}
    in_progress = env.ref(IN_PROGRESS_STAGE_XMLID, raise_if_not_found=False)
    if serial and in_progress:
        vals["stage_id"] = in_progress.id
        vals["is_without_barcode"] = False
    ticket.sudo().write(vals)

    return {
        "success": True,
        "ticket_id": ticket.id,
        "number": ticket.number,
        "product_serial_number": ticket.product_serial_number or False,
        "is_without_barcode": ticket.is_without_barcode,
        "stage_id": ticket.stage_id.id,
        "stage_name": ticket.stage_id.name,
    }


def update_friend_ticket_is_product_broken(env, ticket_id, is_product_broken):
    """Store is_product_broken on a helpdesk ticket assigned to the user."""
    ticket = _get_assigned_friend_ticket(env, ticket_id)
    broken = _parse_boolean(is_product_broken, "is_product_broken")
    ticket.sudo().write({"is_product_broken": broken})

    return {
        "success": True,
        "ticket_id": ticket.id,
        "number": ticket.number,
        "is_product_broken": ticket.is_product_broken,
    }


def update_friend_ticket_is_without_barcode(env, ticket_id, is_without_barcode):
    """Store is_without_barcode and start service when marked without barcode."""
    ticket = _get_assigned_friend_ticket(env, ticket_id)
    without_barcode = _parse_boolean(is_without_barcode, "is_without_barcode")
    vals = {"is_without_barcode": without_barcode}
    in_progress = env.ref(IN_PROGRESS_STAGE_XMLID, raise_if_not_found=False)
    if without_barcode and in_progress:
        vals["stage_id"] = in_progress.id
    ticket.sudo().write(vals)

    return {
        "success": True,
        "ticket_id": ticket.id,
        "number": ticket.number,
        "is_without_barcode": ticket.is_without_barcode,
        "stage_id": ticket.stage_id.id,
        "stage_name": ticket.stage_id.name,
    }


def close_friend_ticket(env, ticket_id):
    """Close a helpdesk ticket assigned to the logged-in Friend user."""
    ticket = _get_assigned_friend_ticket(env, ticket_id)
    done_stage = env.ref(DONE_STAGE_XMLID, raise_if_not_found=False)
    if not done_stage:
        raise UserError(_("Done helpdesk stage is not configured."))
    if ticket.stage_id == done_stage:
        return {
            "success": True,
            "action": "already_closed",
            "ticket_id": ticket.id,
            "number": ticket.number,
            "stage_id": done_stage.id,
            "stage_name": done_stage.name,
            "closed": True,
        }

    ticket.sudo().write({"stage_id": done_stage.id})

    return {
        "success": True,
        "action": "closed",
        "ticket_id": ticket.id,
        "number": ticket.number,
        "stage_id": done_stage.id,
        "stage_name": done_stage.name,
        "closed": True,
    }


def set_friend_ticket_payment_requested(env, ticket_id):
    """Move an assigned ticket to Payment Requested and return payment link."""
    ticket = _get_assigned_friend_ticket(env, ticket_id)
    payment_stage = env.ref(PAYMENT_REQUESTED_STAGE_XMLID, raise_if_not_found=False)
    if not payment_stage:
        raise UserError(_("Payment Requested helpdesk stage is not configured."))

    already = ticket.stage_id == payment_stage
    if not already:
        ticket.sudo().write({"stage_id": payment_stage.id})

    ticket_sudo = ticket.sudo()
    sms_payment_link = False
    sms_payment_amount = 0.0
    if "sms_payment_link" in ticket_sudo._fields:
        sms_payment_link = ticket_sudo.sms_payment_link or False
    if "sms_payment_amount" in ticket_sudo._fields:
        sms_payment_amount = ticket_sudo.sms_payment_amount or 0.0

    return {
        "success": True,
        "action": (
            "already_payment_requested" if already else "payment_requested"
        ),
        "ticket_id": ticket.id,
        "number": ticket.number,
        "stage_id": payment_stage.id,
        "stage_name": payment_stage.name,
        "sms_payment_link": sms_payment_link,
        "sms_payment_amount": sms_payment_amount,
    }


def _normalize_technician_note(value):
    if value in (None, "", False):
        return False
    text = str(value).strip()
    if not text or is_html_empty(text):
        return False
    return text


def post_friend_ticket_log_note(env, ticket_id, note):
    """Store rich-text technician_note on an assigned helpdesk ticket."""
    ticket = _get_assigned_friend_ticket(env, ticket_id)
    technician_note = _normalize_technician_note(note)
    if not technician_note:
        raise UserError(_("note is required."))

    ticket.sudo().write({"technician_note": technician_note})
    return {
        "success": True,
        "ticket_id": ticket.id,
        "number": ticket.number,
        "technician_note": ticket.technician_note or False,
    }
