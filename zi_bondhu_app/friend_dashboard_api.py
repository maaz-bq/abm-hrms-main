# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from datetime import datetime, time, timedelta

import pytz

from odoo import fields
from odoo.exceptions import UserError
from odoo.tools.translate import _

from .friend_constants import user_is_friend

CONFIRMED_SERVICE_ORDER_STATES = (
    "confirmed",
    "pending_verification",
    "paid_to_portal",
    "paid_to_technician",
)


def _require_friend_dashboard_user(env):
    user = env.user
    check = user.sudo()
    if not (check.share and user_is_friend(check)):
        raise UserError(_("Only ZI Bondhu users can access dashboard data."))
    return user


def _user_day_datetime_bounds(env):
    """UTC naive datetimes for the start and end of the user's local today."""
    user = env.user
    today = fields.Date.context_today(user)
    tz = pytz.timezone(user.tz or "UTC")
    start_local = tz.localize(datetime.combine(today, time.min))
    end_local = start_local + timedelta(days=1)
    return (
        start_local.astimezone(pytz.UTC).replace(tzinfo=None),
        end_local.astimezone(pytz.UTC).replace(tzinfo=None),
        today,
    )


def _friend_service_income_payload(user, total):
    currency = user.company_id.currency_id
    return {
        "total_service_income": total,
        "currency_id": currency.id,
        "currency_name": currency.name,
        "currency_symbol": currency.symbol,
    }


def _friend_service_order_line_model(env):
    """Return SOR line model (sudo) when zi_bondhu_service_order is installed.

    Friends work on tickets/SORs across companies; multi-company record rules
    on service order lines would otherwise hide cross-company income.
    """
    if "friend.service.order.line" not in env:
        return None
    return env["friend.service.order.line"].sudo()


def _friend_service_income_domain(user):
    """Domain for company-paid service fee lines on confirmed SORs."""
    return [
        ("order_id.state", "in", CONFIRMED_SERVICE_ORDER_STATES),
        ("order_id.technician_id", "=", user.id),
        ("order_id.payer_type", "=", "company"),
        ("is_service_fee", "=", True),
    ]


def _friend_sum_service_income_lines(Line, domain):
    grouped = Line.read_group(domain, ["price_subtotal:sum"], [], lazy=False)
    total = grouped[0]["price_subtotal"] if grouped else 0.0
    return total or 0.0


def _friend_total_service_income(env, user):
    Line = _friend_service_order_line_model(env)
    if Line is None:
        return _friend_service_income_payload(user, 0.0)
    total = _friend_sum_service_income_lines(
        Line, _friend_service_income_domain(user)
    )
    return _friend_service_income_payload(user, total)


def _friend_today_service_income(env, user):
    """Company-paid service fee income from SORs linked to tickets closed today."""
    day_start, day_end, today = _user_day_datetime_bounds(env)
    Line = _friend_service_order_line_model(env)
    if Line is None:
        return {
            "date": fields.Date.to_string(today),
            **_friend_service_income_payload(user, 0.0),
        }
    # Filter by ticket closed_date in Python: read_group domains on related
    # ticket fields still respect helpdesk company rules on cross-company rows.
    lines = Line.search(_friend_service_income_domain(user))
    total = sum(
        line.price_subtotal
        for line in lines
        if line.order_id.ticket_id.closed_date
        and day_start <= line.order_id.ticket_id.closed_date < day_end
    )
    return {
        "date": fields.Date.to_string(today),
        **_friend_service_income_payload(user, total),
    }


def _friend_today_ticket_closings(env):
    day_start, day_end, today = _user_day_datetime_bounds(env)
    domain = [
        ("user_id", "=", env.user.id),
        ("closed_date", ">=", fields.Datetime.to_string(day_start)),
        ("closed_date", "<", fields.Datetime.to_string(day_end)),
    ]
    # Friends are assigned tickets across companies; company record rules would
    # hide those rows (same pattern as friend_helpdesk_api ticket list).
    count = env["helpdesk.ticket"].sudo().search_count(domain)
    return {
        "date": fields.Date.to_string(today),
        "count": count,
    }


def get_friend_dashboard(env):
    """Return dashboard stats for the logged-in ZI Bondhu user."""
    user = _require_friend_dashboard_user(env)
    return {
        "success": True,
        "service_income": _friend_total_service_income(env, user),
        "today_service_income": _friend_today_service_income(env, user),
        "today_ticket_closings": _friend_today_ticket_closings(env),
    }
