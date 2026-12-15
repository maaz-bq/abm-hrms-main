# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from .friend_constants import FRIEND_USER_DOMAIN


def post_init_hook(env):
    group = env.ref(
        "zi_bondhu_app.group_friend_helpdesk_technician",
        raise_if_not_found=False,
    )
    if not group:
        return
    users = env["res.users"].sudo().search(FRIEND_USER_DOMAIN)
    for user in users:
        if group not in user.groups_id:
            user.write({"groups_id": [(4, group.id)]})
