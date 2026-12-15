# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

"""Shared helpers for zi_bondhu_app tests."""

from contextlib import contextmanager
from uuid import uuid4

from odoo import SUPERUSER_ID, api


def unique_login(prefix):
    """Return a login address that is unique across repeated test runs."""
    return f"{prefix}.{uuid4().hex}@example.com"


def unique_phone():
    """Return a Bangladesh-style mobile number unique across repeated test runs."""
    return f"017{uuid4().int % 10**8:08d}"


def friend_env(env, user=None, allowed_company_ids=None, **context):
    """Build an Odoo 18 environment (Environment has no ``with_context``)."""
    ctx = dict(env.context)
    if allowed_company_ids is not None:
        ctx["allowed_company_ids"] = list(allowed_company_ids)
    ctx.update(context)
    if user is not None:
        return env(context=ctx, user=user)
    return env(context=ctx)


@contextmanager
def committed_env(registry):
    """Yield a superuser env on a separate cursor visible to XML-RPC handlers."""
    with registry.cursor() as cr:
        env = api.Environment(cr, SUPERUSER_ID, {})
        yield env
        cr.commit()
