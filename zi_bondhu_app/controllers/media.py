# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import base64
import logging

from odoo import http
from odoo.http import request
from odoo.tools.mimetypes import guess_mimetype

from ..friend_media import (
    CATALOG_CATEGORY_IMAGE_FIELD,
    CATALOG_PRODUCT_IMAGE_FIELD,
    KIND_CATALOG_CATEGORY,
    KIND_CATALOG_PRODUCT,
    KIND_PORTAL_SIGNUP_PDF,
    KIND_PROFILE_IMAGE,
    PROFILE_IMAGE_FIELDS,
    verify_catalog_media_token,
    verify_media_token,
)
from ..friend_constants import user_is_friend
from ..friend_portal_signup_pdf import (
    portal_signup_pdf_filename,
    render_friend_portal_registration_pdf,
)

_logger = logging.getLogger(__name__)


class FriendMediaController(http.Controller):
    def _http_error(self, status, message):
        return request.make_response(
            message,
            headers=[("Content-Type", "text/plain; charset=utf-8")],
            status=status,
        )

    def _require_db(self, db):
        dbname = db or request.db
        if not dbname:
            return None, self._http_error(400, "Missing db parameter.")
        if request.db and request.db != dbname:
            return None, self._http_error(400, "Database mismatch.")
        return dbname, None

    @http.route(
        "/friend/media/profile/<string:field>",
        type="http",
        auth="public",
        methods=["GET"],
        csrf=False,
        readonly=True,
        save_session=False,
    )
    def friend_profile_media(self, field, token=None, db=None, **kwargs):
        if field not in PROFILE_IMAGE_FIELDS:
            return request.not_found()
        _dbname, error = self._require_db(db)
        if error:
            return error
        if not token:
            return self._http_error(401, "Missing token.")

        env = request.env
        try:
            uid, resource, _exp = verify_media_token(
                env,
                token,
                expected_kind=KIND_PROFILE_IMAGE,
                expected_resource=field,
            )
        except ValueError as exc:
            return self._http_error(403, str(exc))

        user = env["res.users"].sudo().browse(uid)
        if not user.exists() or not user[resource]:
            return request.not_found()

        data = base64.b64decode(user[resource])
        mimetype = guess_mimetype(data) or "application/octet-stream"
        headers = [
            ("Content-Type", mimetype),
            ("Content-Length", str(len(data))),
            ("Cache-Control", "private, max-age=60"),
        ]
        return request.make_response(data, headers=headers)

    @http.route(
        "/friend/media/portal/signup/<int:user_id>/application.pdf",
        type="http",
        auth="public",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    def friend_portal_signup_application_pdf(
        self, user_id, token=None, db=None, **kwargs
    ):
        _dbname, error = self._require_db(db)
        if error:
            return error
        if not token:
            return self._http_error(401, "Missing token.")

        env = request.env
        try:
            uid, _resource, _exp = verify_media_token(
                env,
                token,
                expected_kind=KIND_PORTAL_SIGNUP_PDF,
                expected_resource=str(user_id),
            )
        except ValueError as exc:
            return self._http_error(403, str(exc))

        if uid != user_id:
            return self._http_error(403, "Access denied.")

        user = env["res.users"].sudo().browse(user_id)
        if not user.exists() or not user_is_friend(user):
            return self._http_error(403, "Access denied.")

        try:
            pdf_content, _report_type = render_friend_portal_registration_pdf(env, user)
        except Exception:
            _logger.exception("friend portal signup application pdf render failed")
            return self._http_error(500, "Could not generate PDF.")
        if not pdf_content:
            return self._http_error(500, "Could not generate PDF.")

        filename = portal_signup_pdf_filename(user)
        headers = [
            ("Content-Type", "application/pdf"),
            ("Content-Length", str(len(pdf_content))),
            ("Content-Disposition", f'attachment; filename="{filename}"'),
            ("Cache-Control", "private, no-store"),
        ]
        return request.make_response(pdf_content, headers=headers)

    def _catalog_binary_response(self, data):
        mimetype = guess_mimetype(data) or "application/octet-stream"
        headers = [
            ("Content-Type", mimetype),
            ("Content-Length", str(len(data))),
            ("Cache-Control", "public, max-age=86400"),
        ]
        return request.make_response(data, headers=headers)

    @http.route(
        "/friend/media/product/<int:product_id>/<string:field>",
        type="http",
        auth="public",
        methods=["GET"],
        csrf=False,
        readonly=True,
        save_session=False,
    )
    def friend_product_media(self, product_id, field, token=None, db=None, **kwargs):
        if field != CATALOG_PRODUCT_IMAGE_FIELD:
            return request.not_found()
        _dbname, error = self._require_db(db)
        if error:
            return error
        if not token:
            return self._http_error(401, "Missing token.")

        env = request.env
        try:
            verify_catalog_media_token(
                env,
                token,
                expected_kind=KIND_CATALOG_PRODUCT,
                expected_res_id=product_id,
                expected_field=field,
            )
        except ValueError as exc:
            return self._http_error(403, str(exc))

        product = env["product.product"].sudo().browse(product_id)
        if (
            not product.exists()
            or not product.active
            or not product.service_ok
            or field not in product._fields
            or not product[field]
        ):
            return request.not_found()

        data = base64.b64decode(product[field])
        return self._catalog_binary_response(data)

    @http.route(
        "/friend/media/category/<int:category_id>/<string:field>",
        type="http",
        auth="public",
        methods=["GET"],
        csrf=False,
        readonly=True,
        save_session=False,
    )
    def friend_category_media(self, category_id, field, token=None, db=None, **kwargs):
        if field != CATALOG_CATEGORY_IMAGE_FIELD:
            return request.not_found()
        _dbname, error = self._require_db(db)
        if error:
            return error
        if not token:
            return self._http_error(401, "Missing token.")

        env = request.env
        try:
            verify_catalog_media_token(
                env,
                token,
                expected_kind=KIND_CATALOG_CATEGORY,
                expected_res_id=category_id,
                expected_field=field,
            )
        except ValueError as exc:
            return self._http_error(403, str(exc))

        category = env["product.category"].sudo().browse(category_id)
        if (
            not category.exists()
            or field not in category._fields
            or not category[field]
        ):
            return request.not_found()

        data = base64.b64decode(category[field])
        return self._catalog_binary_response(data)
