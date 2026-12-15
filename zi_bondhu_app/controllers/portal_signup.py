# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import json
import logging
import uuid

from odoo import http
from odoo.exceptions import UserError
from odoo.http import request
from odoo.modules.module import load_manifest
from odoo.tools.translate import _

from ..friend_signup import signup_friend_user
from ..friend_portal_lang import location_rows, resolve_portal_lang
from ..friend_portal_signup_pdf import attach_portal_signup_pdf

_logger = logging.getLogger(__name__)


def _portal_asset_version():
    """Module version query-string so browsers refresh portal JS/CSS after upgrades."""
    try:
        return load_manifest("zi_bondhu_app").get("version") or "1"
    except Exception:  # pragma: no cover - defensive
        return "1"


class BondhuPortalSignup(http.Controller):
    """Public web registration for ZI Bondhu (Friend) technicians."""

    def _json_response(self, payload, status=200):
        return request.make_json_response(payload, status=status)

    def _location_json(self, builder):
        """Run a location/company listing callback; never leak stack traces to the portal."""
        try:
            return self._json_response(builder())
        except Exception:
            _logger.exception("bondhu portal location listing failed")
            return self._json_response(
                {"success": False, "error": _("Could not load locations.")},
                status=500,
            )

    def _web_device_id(self, payload):
        device_id = (payload.get("firebase_device_id") or "").strip()
        if device_id:
            return device_id
        return "web-portal-%s" % uuid.uuid4().hex

    def _portal_render_values(self, page_title):
        return {
            "page_title": page_title,
            "asset_version": _portal_asset_version(),
        }

    @http.route(
        "/bondhu/register",
        type="http",
        auth="public",
        methods=["GET"],
        csrf=False,
        sitemap=True,
    )
    def register_page(self, **kwargs):
        return request.render(
            "zi_bondhu_app.bondhu_register_page",
            self._portal_render_values(_("Become a ZI Bondhu")),
        )

    @http.route(
        "/bondhu/register/success",
        type="http",
        auth="public",
        methods=["GET"],
        csrf=False,
    )
    def register_success_page(self, **kwargs):
        return request.render(
            "zi_bondhu_app.bondhu_register_success_page",
            self._portal_render_values(_("Welcome, Bondhu!")),
        )

    @http.route(
        [
            "/bondhu/register/data/companies",
            "/bondhu/register/api/companies",
        ],
        type="http",
        auth="public",
        methods=["GET"],
        csrf=False,
    )
    def api_companies(self, lang=None, **kwargs):
        def _rows():
            env = request.env
            resolved = resolve_portal_lang(env, lang)
            if resolved:
                env = env(context=dict(env.context, lang=resolved))
            companies = env["res.company"].sudo().search(
                [("active", "=", True)], order="sequence, name, id"
            )
            return [{"id": company.id, "name": company.name} for company in companies]

        return self._location_json(_rows)

    @http.route(
        [
            "/bondhu/register/data/divisions",
            "/bondhu/register/api/divisions",
        ],
        type="http",
        auth="public",
        methods=["GET"],
        csrf=False,
    )
    def api_divisions(self, lang=None, **kwargs):
        return self._location_json(
            lambda: location_rows(request.env, "division", [], lang=lang)
        )

    @http.route(
        [
            "/bondhu/register/data/districts",
            "/bondhu/register/api/districts",
        ],
        type="http",
        auth="public",
        methods=["GET"],
        csrf=False,
    )
    def api_districts(self, division_id=None, lang=None, **kwargs):
        def _rows():
            domain = []
            if division_id:
                domain.append(("division_id", "=", int(division_id)))
            return location_rows(
                request.env,
                "district",
                domain,
                lang=lang,
                extra_field="division_id",
            )

        return self._location_json(_rows)

    @http.route(
        [
            "/bondhu/register/data/upazilas",
            "/bondhu/register/api/upazilas",
        ],
        type="http",
        auth="public",
        methods=["GET"],
        csrf=False,
    )
    def api_upazilas(self, district_id=None, lang=None, **kwargs):
        def _rows():
            domain = []
            if district_id:
                domain.append(("district_id", "=", int(district_id)))
            return location_rows(
                request.env,
                "district.thana",
                domain,
                lang=lang,
                extra_field="district_id",
            )

        return self._location_json(_rows)

    @http.route(
        [
            "/bondhu/register/data/postcodes",
            "/bondhu/register/api/postcodes",
        ],
        type="http",
        auth="public",
        methods=["GET"],
        csrf=False,
    )
    def api_postcodes(self, thana_id=None, lang=None, **kwargs):
        def _rows():
            domain = []
            if thana_id:
                domain.append(("thana_id", "=", int(thana_id)))
            return location_rows(
                request.env,
                "postcode",
                domain,
                lang=lang,
                extra_field="thana_id",
            )

        return self._location_json(_rows)

    @http.route(
        "/bondhu/register/submit",
        type="http",
        auth="public",
        methods=["POST"],
        csrf=False,
    )
    def submit_registration(self, **kwargs):
        try:
            raw = request.httprequest.data
            payload = json.loads(raw.decode("utf-8") if raw else "{}")
        except (ValueError, UnicodeDecodeError):
            return self._json_response(
                {"success": False, "error": _("Invalid request body.")},
                status=400,
            )

        if not isinstance(payload, dict):
            return self._json_response(
                {"success": False, "error": _("Invalid request body.")},
                status=400,
            )

        payload["firebase_device_id"] = self._web_device_id(payload)
        payload.setdefault("firebase_device_token", payload["firebase_device_id"])

        try:
            # Public route: signup reads location masters and creates users with sudo.
            result = signup_friend_user(request.env(su=True), payload)
            user = request.env["res.users"].sudo().browse(result.get("uid"))
            attach_portal_signup_pdf(request.env, user, result)
        except UserError as exc:
            return self._json_response(
                {"success": False, "error": str(exc.args[0])},
                status=400,
            )
        except Exception as exc:
            _logger.exception("bondhu portal signup failed")
            return self._json_response(
                {"success": False, "error": _("Registration failed. Please try again.")},
                status=500,
            )

        return self._json_response(result)
