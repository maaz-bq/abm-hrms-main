# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import logging

from odoo import http
from odoo.http import request

from odoo.addons.zi_bondhu_app.friend_constants import user_is_friend
from odoo.addons.zi_bondhu_app.friend_media import (
    KIND_SERVICE_ORDER_PDF,
    verify_media_token,
)

_logger = logging.getLogger(__name__)

SERVICE_ORDER_INVOICE_REPORT = (
    "zi_bondhu_service_order.action_report_friend_service_order_invoice"
)


class FriendServiceOrderMediaController(http.Controller):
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
        "/friend/media/service-order/<int:order_id>/invoice.pdf",
        type="http",
        auth="public",
        methods=["GET"],
        csrf=False,
        readonly=True,
        save_session=False,
    )
    def friend_service_order_invoice_pdf(
        self, order_id, token=None, db=None, **kwargs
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
                expected_kind=KIND_SERVICE_ORDER_PDF,
                expected_resource=str(order_id),
            )
        except ValueError as exc:
            return self._http_error(403, str(exc))

        user = env["res.users"].sudo().browse(uid)
        if not user.exists() or not user_is_friend(user):
            return self._http_error(403, "Access denied.")

        order = env["friend.service.order"].sudo().browse(order_id)
        if not order.exists():
            return request.not_found()
        if order.technician_id.id != uid:
            return self._http_error(403, "Access denied.")

        try:
            report = env.ref(SERVICE_ORDER_INVOICE_REPORT).sudo()
            pdf_content, _report_type = report._render_qweb_pdf(
                report.report_name, res_ids=order.ids
            )
        except Exception:
            _logger.exception("friend service order invoice pdf render failed")
            return self._http_error(500, "Could not generate PDF.")
        if not pdf_content:
            return self._http_error(500, "Could not generate PDF.")

        filename = (order.name or "invoice").replace("/", "_") + ".pdf"
        headers = [
            ("Content-Type", "application/pdf"),
            ("Content-Length", str(len(pdf_content))),
            ("Content-Disposition", f'attachment; filename="{filename}"'),
            ("Cache-Control", "private, no-store"),
        ]
        return request.make_response(pdf_content, headers=headers)
