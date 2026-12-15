# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

"""Portal and optional Friend API language resolution for location labels."""


def resolve_portal_lang(env, lang=None):
    """Map portal shorthand (bn/en) or full codes to an installed Odoo lang.

    Returns ``None`` when ``lang`` is omitted (caller keeps legacy behaviour).
  """
    if lang in (None, "", False):
        return None
    text = str(lang).strip()
    if not text:
        return None
    installed = dict(env["res.lang"].get_installed())
    lowered = text.lower().replace("-", "_")
    if lowered in ("en", "en_us"):
        return "en_US" if "en_US" in installed else next(iter(installed))
    if lowered in ("bn", "bn_bd", "bn_in"):
        for code in ("bn_BD", "bn_IN"):
            if code in installed:
                return code
        return "en_US" if "en_US" in installed else next(iter(installed))
    if text in installed:
        return text
    for code in installed:
        if code.lower() == lowered:
            return code
    return "en_US" if "en_US" in installed else next(iter(installed))


def location_rows(env, model, domain, lang=None, extra_field=None):
    """Return location rows sorted by displayed name (translated when lang is set)."""
    resolved_lang = resolve_portal_lang(env, lang)
    Model = env[model].sudo()
    if resolved_lang:
        records = Model.with_context(lang=resolved_lang).search(domain)
    else:
        records = Model.search(domain, order="name")

    rows = []
    for record in records:
        row = {"id": record.id, "name": record.name or ""}
        if extra_field:
            related = getattr(record, extra_field)
            row[extra_field] = related.id if related else False
        rows.append(row)

    if resolved_lang:
        rows.sort(key=lambda item: item["name"])
    return rows
