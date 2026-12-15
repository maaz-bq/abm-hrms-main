# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

"""Session auth helpers for ZI Bondhu Friend JSON-RPC.

Post-login Friend methods authenticate via the Odoo ``session_id`` cookie
created by ``login_friend``. They must not take ``uid`` / ``password`` in args.
"""

from odoo.exceptions import AccessDenied
from odoo.http import request
from odoo.tools.translate import _

from .friend_constants import user_is_friend
from .friend_signup import _friend_user_requires_approval

FRIEND_PUBLIC_METHODS = frozenset(
    {
        "signup_friend",
        "list_friend_companies",
        "list_friend_divisions",
        "list_friend_districts",
        "list_friend_upazilas",
        "list_friend_postcodes",
    }
)

FRIEND_LOGIN_METHODS = frozenset({"login_friend"})


def require_friend_request_env():
    """Return ``request.env`` for the logged-in approved Friend user.

    Raises ``AccessDenied`` when there is no session, the session user is not
    an approved ZI Bondhu Friend, or the account is still pending approval.
    """
    uid = request.session.uid
    if not uid:
        raise AccessDenied(
            _(
                "ZI Bondhu session required. Call login_friend first and "
                "send the session_id cookie on later requests."
            )
        )

    # Ensure the request environment runs as the session user (auth=none).
    request.update_env(user=uid)
    user = request.env.user.sudo()
    if _friend_user_requires_approval(user):
        raise AccessDenied(
            _(
                "Your ZI Bondhu account is pending administrator approval. "
                "Please try again later."
            )
        )
    if not (user.share and user_is_friend(user)):
        raise AccessDenied(_("Only ZI Bondhu users can use this method."))
    return request.env
