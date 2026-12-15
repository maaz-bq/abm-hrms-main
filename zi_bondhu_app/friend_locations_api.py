# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo import SUPERUSER_ID, api
from odoo.modules.registry import Registry

from .friend_portal_lang import location_rows, resolve_portal_lang


def _list_locations(db, model, domain, lang=None, extra_field=None):
    registry = Registry(db)
    with registry.cursor() as cr:
        env = api.Environment(cr, SUPERUSER_ID, {})
        return location_rows(env, model, domain, lang=lang, extra_field=extra_field)


def list_friend_divisions(db, lang=None):
    return _list_locations(db, "division", [], lang=lang)


def list_friend_districts(db, division_id=None, lang=None):
    domain = []
    if division_id:
        domain.append(("division_id", "=", int(division_id)))
    return _list_locations(
        db, "district", domain, lang=lang, extra_field="division_id"
    )


def list_friend_upazilas(db, district_id=None, lang=None):
    domain = []
    if district_id:
        domain.append(("district_id", "=", int(district_id)))
    return _list_locations(
        db, "district.thana", domain, lang=lang, extra_field="district_id"
    )


def list_friend_postcodes(db, thana_id=None, lang=None):
    domain = []
    if thana_id:
        domain.append(("thana_id", "=", int(thana_id)))
    return _list_locations(
        db, "postcode", domain, lang=lang, extra_field="thana_id"
    )


def list_friend_companies(db, lang=None):
    """Return active companies for Bondhu signup (public, no auth)."""
    registry = Registry(db)
    with registry.cursor() as cr:
        env = api.Environment(cr, SUPERUSER_ID, {})
        resolved = resolve_portal_lang(env, lang)
        if resolved:
            env = env(context=dict(env.context, lang=resolved))
        companies = env["res.company"].search(
            [("active", "=", True)], order="sequence, name, id"
        )
        return [{"id": company.id, "name": company.name} for company in companies]
