# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import odoo
import odoo.modules.registry
from odoo import SUPERUSER_ID, api, http
from odoo.exceptions import AccessDenied, AccessError, UserError
from odoo.http import request
from odoo.tools.translate import _

from ..friend_auth import (
    parse_firebase_credentials,
    resolve_friend_login,
    store_firebase_credentials,
)
from ..friend_signup import _friend_user_requires_approval, signup_friend_user


class FriendSession(http.Controller):
    """ZI Bondhu login: JSON-RPC returns session_info + FCM token storage."""

    def _signup_friend(self, db, values):
        if not http.db_filter([db]):
            raise AccessError("Database not found.")
        registry = odoo.modules.registry.Registry(db)
        with registry.cursor() as cr:
            env = api.Environment(cr, SUPERUSER_ID, {})
            result = signup_friend_user(env, values)
            cr.commit()
            return result

    def _authenticate_friend(
        self,
        db,
        login,
        password,
        firebase_device_token=None,
        firebase_device_id=None,
        phone=None,
    ):
        token, device_id = parse_firebase_credentials(
            firebase_device_token=firebase_device_token,
            firebase_device_id=firebase_device_id,
        )
        if request.db and request.db != db:
            request.env.cr.close()
        elif request.db:
            request.env.cr.rollback()
        if not http.db_filter([db]):
            raise AccessError("Database not found.")
        registry = odoo.modules.registry.Registry(db)
        with registry.cursor() as cr:
            env = api.Environment(cr, SUPERUSER_ID, {})
            login = resolve_friend_login(env, login=login, phone=phone)
        credential = {"login": login, "password": password, "type": "password"}
        try:
            auth_info = request.session.authenticate(db, credential)
        except AccessDenied as exc:
            raise AccessDenied(_("Invalid login or password.")) from exc
        uid = request.session.uid or auth_info.get("uid")
        if not uid:
            raise AccessDenied(_("Invalid login or password."))

        request.session.db = db
        registry = odoo.modules.registry.Registry(db)
        with registry.cursor() as cr:
            env = api.Environment(cr, uid, request.session.context)
            user = env["res.users"].browse(uid)
            if _friend_user_requires_approval(user):
                raise UserError(
                    _(
                        "Your ZI Bondhu account is pending administrator approval. "
                        "Please try again later."
                    )
                )
            # Always rotate / set cookie so mobile clients can reuse session_id
            # on later Friend JSON-RPC calls (even when request.db is already set).
            http.root.session_store.rotate(request.session, env)
            request.future_response.set_cookie(
                "session_id",
                request.session.sid,
                max_age=http.get_session_max_inactivity(env),
                httponly=True,
            )
            store_firebase_credentials(env, uid, token, device_id=device_id)
            return env["ir.http"].session_info()

    @http.route(
        ["/web/session/authenticate_friend", "/web/session/login_friend"],
        type="json",
        auth="none",
    )
    def authenticate_friend(
        self,
        db,
        login,
        password,
        firebase_device_token=None,
        firebase_device_id=None,
        phone=None,
    ):
        return self._authenticate_friend(
            db,
            login,
            password,
            firebase_device_token=firebase_device_token,
            firebase_device_id=firebase_device_id,
            phone=phone,
        )
