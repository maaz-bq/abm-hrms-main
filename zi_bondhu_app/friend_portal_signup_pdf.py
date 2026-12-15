# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

"""PDF application copy for the public Bondhu registration portal."""

import re

from odoo.tools.translate import _

from .friend_constants import user_is_friend
from .friend_media import portal_signup_pdf_descriptor
from .friend_portal_validation import portal_pdf_render_lang

PORTAL_SIGNUP_PDF_REPORT = "zi_bondhu_app.action_report_friend_portal_registration"
PORTAL_SIGNUP_PDF_REPORT_NAME = "zi_bondhu_app.report_friend_portal_registration_document"

ICP_PORTAL_SIGNUP_PDF_TTL = "friend_app.portal_signup_pdf_ttl"
DEFAULT_PORTAL_SIGNUP_PDF_TTL_SECONDS = 86400


def portal_signup_pdf_ttl(env):
    raw = (
        env["ir.config_parameter"]
        .sudo()
        .get_param(ICP_PORTAL_SIGNUP_PDF_TTL, str(DEFAULT_PORTAL_SIGNUP_PDF_TTL_SECONDS))
    )
    try:
        ttl = int(raw)
    except (TypeError, ValueError):
        ttl = DEFAULT_PORTAL_SIGNUP_PDF_TTL_SECONDS
    return max(300, ttl)


def portal_signup_pdf_filename(user):
    slug = re.sub(r"[^\w\-]+", "-", (user.name or "").strip()).strip("-")
    if not slug:
        slug = str(user.id)
    return f"ZI-Bondhu-Application-{slug}.pdf"


def friend_roles_label(user):
    labels = []
    if user.is_technician:
        labels.append(_("Technician"))
    if user.is_plumber:
        labels.append(_("Plumber"))
    return ", ".join(labels) if labels else "-"


def portal_registration_brand_company(env, user):
    """Company record whose logo is shown on the registration PDF header."""
    user = user.sudo()
    candidates = []
    if user.company_id:
        company = user.company_id
        while company:
            candidates.append(company)
            company = company.parent_id
    candidates.extend(user.company_ids)
    candidates.append(env.company.sudo())
    main_company = env.ref("base.main_company", raise_if_not_found=False)
    if main_company:
        candidates.append(main_company.sudo())

    seen = set()
    for company in candidates:
        if not company or company.id in seen:
            continue
        seen.add(company.id)
        company = company.sudo()
        if company.logo:
            return company
    return user.company_id.sudo() if user.company_id else env.company.sudo()


def attach_portal_signup_pdf(env, user, payload):
    """Add signed application PDF URL metadata to a signup JSON payload."""
    if not user.exists() or not user_is_friend(user):
        return payload
    media = portal_signup_pdf_descriptor(env, user)
    payload["application_pdf_url"] = media["url"]
    payload["application_pdf_filename"] = portal_signup_pdf_filename(user)
    payload["application_pdf_expires_at"] = media["expires_at"]
    payload["application_pdf_expires_in"] = media["expires_in"]
    payload["application_pdf_mimetype"] = "application/pdf"
    return payload


def render_friend_portal_registration_pdf(env, users):
    """Render the shared Bondhu registration PDF (English labels and locations)."""
    lang = portal_pdf_render_lang(env)
    report = env.ref(PORTAL_SIGNUP_PDF_REPORT).sudo().with_context(lang=lang)
    users = users.sudo().with_context(lang=lang)
    return report._render_qweb_pdf(PORTAL_SIGNUP_PDF_REPORT_NAME, res_ids=users.ids)
