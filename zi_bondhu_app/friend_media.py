# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

"""Signed short-lived media URLs for ZI Bondhu app downloads."""

import base64
import hashlib
import hmac
import secrets
import time
from datetime import datetime, timezone
from urllib.parse import urlencode

KIND_PROFILE_IMAGE = "profile_image"
KIND_PORTAL_SIGNUP_PDF = "portal_signup_pdf"
KIND_SERVICE_ORDER_PDF = "service_order_pdf"
KIND_CATALOG_PRODUCT = "catalog_product"
KIND_CATALOG_CATEGORY = "catalog_category"

CATALOG_PRODUCT_IMAGE_FIELD = "image_128"
CATALOG_CATEGORY_IMAGE_FIELD = "image_128"

# Profile photo uses Odoo's 256px variant (lighter for mobile).
# NID fields have no resized siblings — returned at stored size.
PROFILE_IMAGE_FIELDS = (
    "image_256",
    "friend_nid_front",
    "friend_nid_back",
    "friend_nominee_nid_front",
    "friend_nominee_nid_back",
)

DEFAULT_MEDIA_TTL_SECONDS = 900
ICP_TOKEN_SECRET = "friend_app.media_token_secret"
ICP_TOKEN_TTL = "friend_app.media_token_ttl"


def media_token_ttl(env):
    raw = (
        env["ir.config_parameter"]
        .sudo()
        .get_param(ICP_TOKEN_TTL, str(DEFAULT_MEDIA_TTL_SECONDS))
    )
    try:
        ttl = int(raw)
    except (TypeError, ValueError):
        ttl = DEFAULT_MEDIA_TTL_SECONDS
    return max(60, ttl)


def _media_token_secret(env):
    icp = env["ir.config_parameter"].sudo()
    secret = icp.get_param(ICP_TOKEN_SECRET)
    if not secret:
        secret = secrets.token_urlsafe(32)
        icp.set_param(ICP_TOKEN_SECRET, secret)
    return secret


def _b64encode(raw):
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64decode(raw):
    padding = "=" * (-len(raw) % 4)
    return base64.urlsafe_b64decode(raw + padding)


def mint_media_token(env, *, uid, kind, resource, ttl=None):
    """Return (token, expires_at_unix, expires_in_seconds)."""
    ttl = int(ttl if ttl is not None else media_token_ttl(env))
    exp = int(time.time()) + ttl
    payload = f"{int(uid)}:{kind}:{resource}:{exp}"
    secret = _media_token_secret(env).encode("utf-8")
    signature = hmac.new(
        secret, payload.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    token = _b64encode(f"{payload}:{signature}".encode("utf-8"))
    return token, exp, ttl


def verify_media_token(env, token, *, expected_kind, expected_resource=None):
    """Validate token; return (uid, resource, exp) or raise ValueError."""
    if not token or not isinstance(token, str):
        raise ValueError("missing token")
    try:
        decoded = _b64decode(token.strip()).decode("utf-8")
    except (ValueError, UnicodeDecodeError) as exc:
        raise ValueError("invalid token encoding") from exc

    parts = decoded.rsplit(":", 1)
    if len(parts) != 2:
        raise ValueError("invalid token shape")
    payload, signature = parts
    secret = _media_token_secret(env).encode("utf-8")
    expected_sig = hmac.new(
        secret, payload.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(expected_sig, signature):
        raise ValueError("invalid token signature")

    payload_parts = payload.split(":", 3)
    if len(payload_parts) != 4:
        raise ValueError("invalid token payload")
    uid_raw, kind, resource, exp_raw = payload_parts
    try:
        uid = int(uid_raw)
        exp = int(exp_raw)
    except ValueError as exc:
        raise ValueError("invalid token ids") from exc

    if kind != expected_kind:
        raise ValueError("token kind mismatch")
    if expected_resource is not None and resource != str(expected_resource):
        raise ValueError("token resource mismatch")
    if exp < int(time.time()):
        raise ValueError("token expired")
    return uid, resource, exp


def _web_base_url(env):
    return (
        env["ir.config_parameter"].sudo().get_param("web.base.url") or ""
    ).rstrip("/")


def build_media_url(env, path, token, absolute=True):
    """Build a signed media URL.

    Portal pages should use ``absolute=False`` so downloads follow the browser
    host (IP / domain) instead of ``web.base.url``, which is often wrong on
    staging servers.
    """
    query = urlencode({"db": env.cr.dbname, "token": token})
    relative = f"{path}?{query}"
    if not absolute:
        return relative
    base = _web_base_url(env)
    return f"{base}{relative}" if base else relative


def build_media_descriptor(
    env, *, path, uid, kind, resource, refresh, ttl=None, absolute=True
):
    token, exp, expires_in = mint_media_token(
        env, uid=uid, kind=kind, resource=resource, ttl=ttl
    )
    expires_at = datetime.fromtimestamp(exp, tz=timezone.utc).isoformat()
    return {
        "url": build_media_url(env, path, token, absolute=absolute),
        "expires_at": expires_at,
        "expires_in": expires_in,
        "refresh": refresh,
    }


def profile_image_descriptor(env, user, field_name):
    if field_name not in PROFILE_IMAGE_FIELDS:
        return False
    if not user[field_name]:
        return False
    return build_media_descriptor(
        env,
        path=f"/friend/media/profile/{field_name}",
        uid=user.id,
        kind=KIND_PROFILE_IMAGE,
        resource=field_name,
        refresh="get_friend_profile",
    )


def portal_signup_pdf_descriptor(env, user, ttl=None):
    if ttl is None:
        from .friend_portal_signup_pdf import portal_signup_pdf_ttl

        ttl = portal_signup_pdf_ttl(env)
    return build_media_descriptor(
        env,
        path=f"/friend/media/portal/signup/{user.id}/application.pdf",
        uid=user.id,
        kind=KIND_PORTAL_SIGNUP_PDF,
        resource=str(user.id),
        refresh="bondhu_portal_signup_pdf",
        ttl=ttl,
        absolute=False,
    )


def service_order_invoice_pdf_descriptor(env, charge, uid=None):
    """Signed URL for Friend app download of a service order invoice PDF."""
    uid = int(uid if uid is not None else env.user.id)
    return build_media_descriptor(
        env,
        path=f"/friend/media/service-order/{charge.id}/invoice.pdf",
        uid=uid,
        kind=KIND_SERVICE_ORDER_PDF,
        resource=str(charge.id),
        refresh="download_friend_service_order_invoice_pdf",
    )


def mint_catalog_media_token(env, *, kind, res_id, field):
    """Permanent catalog token (no expiry) for public product/category images."""
    payload = f"{kind}:{int(res_id)}:{field}"
    secret = _media_token_secret(env).encode("utf-8")
    signature = hmac.new(
        secret, payload.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return _b64encode(f"{payload}:{signature}".encode("utf-8"))


def verify_catalog_media_token(
    env, token, *, expected_kind, expected_res_id, expected_field
):
    """Validate a permanent catalog token; return (res_id, field)."""
    if not token or not isinstance(token, str):
        raise ValueError("missing token")
    try:
        decoded = _b64decode(token.strip()).decode("utf-8")
    except (ValueError, UnicodeDecodeError) as exc:
        raise ValueError("invalid token encoding") from exc

    parts = decoded.rsplit(":", 1)
    if len(parts) != 2:
        raise ValueError("invalid token shape")
    payload, signature = parts
    secret = _media_token_secret(env).encode("utf-8")
    expected_sig = hmac.new(
        secret, payload.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(expected_sig, signature):
        raise ValueError("invalid token signature")

    payload_parts = payload.split(":", 2)
    if len(payload_parts) != 3:
        raise ValueError("invalid token payload")
    kind, res_id_raw, field = payload_parts
    try:
        res_id = int(res_id_raw)
    except ValueError as exc:
        raise ValueError("invalid token ids") from exc

    if kind != expected_kind:
        raise ValueError("token kind mismatch")
    if res_id != int(expected_res_id):
        raise ValueError("token resource mismatch")
    if field != expected_field:
        raise ValueError("token field mismatch")
    return res_id, field


def catalog_image_descriptor(env, *, path, kind, res_id, field):
    token = mint_catalog_media_token(
        env, kind=kind, res_id=res_id, field=field
    )
    return {"url": build_media_url(env, path, token)}


def product_image_descriptor(env, product, field=CATALOG_PRODUCT_IMAGE_FIELD):
    if field not in product._fields or not product[field]:
        return False
    return catalog_image_descriptor(
        env,
        path=f"/friend/media/product/{product.id}/{field}",
        kind=KIND_CATALOG_PRODUCT,
        res_id=product.id,
        field=field,
    )


def category_image_descriptor(env, category, field=CATALOG_CATEGORY_IMAGE_FIELD):
    if field not in category._fields or not category[field]:
        return False
    return catalog_image_descriptor(
        env,
        path=f"/friend/media/category/{category.id}/{field}",
        kind=KIND_CATALOG_CATEGORY,
        res_id=category.id,
        field=field,
    )
