# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo.exceptions import UserError
from odoo.tools.translate import _

from .friend_constants import user_is_friend
from .friend_media import (
    CATALOG_CATEGORY_IMAGE_FIELD,
    CATALOG_PRODUCT_IMAGE_FIELD,
    category_image_descriptor,
    product_image_descriptor,
)


def _require_friend_user(env):
    if not user_is_friend(env.user):
        raise UserError(_("Only ZI Bondhu users can access the product catalog."))


def _catalog_env(env, lang=None):
    if lang in (None, "", False):
        return env
    return env(context=dict(env.context, lang=str(lang).strip()))


def _friend_catalog_options(options=None):
    """Parse optional catalog filters: lang, category_id."""
    if options in (None, "", False):
        return {"lang": None, "category_id": None}
    if not isinstance(options, dict):
        raise UserError(_("Catalog options must be a JSON object."))

    lang = options.get("lang")
    category_id = options.get("category_id")
    if category_id in (None, "", False):
        category_id = options.get("categ_id")
    if category_id not in (None, "", False):
        try:
            category_id = int(category_id)
        except (TypeError, ValueError) as exc:
            raise UserError(_("category_id must be an integer id.")) from exc
    else:
        category_id = None

    return {"lang": lang, "category_id": category_id}


def _product_catalog_domain(search=None, category_id=None):
    domain = [
        ("active", "=", True),
        ("service_ok", "=", True),
    ]
    if search not in (None, "", False):
        term = str(search).strip()
        if term:
            domain.extend(
                [
                    "|",
                    ("name", "ilike", term),
                    ("default_code", "ilike", term),
                ]
            )
    if category_id is not None:
        domain.append(("categ_id", "=", category_id))
    return domain


def _translated_category_label(category):
    """Build category label from translated ``name`` (not stored complete_name).

    ``product.category`` uses stored non-translated ``complete_name`` as
    ``_rec_name``, so ``display_name`` stays English even when ``lang`` is set.
    """
    parts = []
    current = category
    seen = set()
    while current and current.id not in seen:
        seen.add(current.id)
        if current.name:
            parts.append(current.name)
        current = current.parent_id
    return " / ".join(reversed(parts)) if parts else False


def _serialize_friend_product(env, product):
    category = product.categ_id
    return {
        "id": product.id,
        "name": product.display_name or False,
        "sequence": product.sequence,
        "list_price": product.lst_price,
        "categ_id": category.id if category else False,
        "categ_name": _translated_category_label(category) if category else False,
        "convenience_ok": bool(product.convenience_ok),
        CATALOG_PRODUCT_IMAGE_FIELD: product_image_descriptor(env, product),
    }


def _serialize_friend_category(env, category):
    row = {
        "id": category.id,
        "name": _translated_category_label(category),
        CATALOG_CATEGORY_IMAGE_FIELD: category_image_descriptor(env, category),
    }
    if "sequence" in category._fields:
        row["sequence"] = category.sequence
    return row


def _search_products(env, *, search=None, category_id=None):
    return (
        env["product.product"]
        .sudo()
        .search(
            _product_catalog_domain(search=search, category_id=category_id),
            order="sequence, name, id",
        )
    )


def list_friend_products(env, options=None):
    """List all matching service products for the mobile catalog."""
    _require_friend_user(env)
    opts = _friend_catalog_options(options)
    env = _catalog_env(env, opts["lang"])
    products = _search_products(env, category_id=opts["category_id"])
    result = {
        "success": True,
        "count": len(products),
        "products": [_serialize_friend_product(env, product) for product in products],
    }
    if opts["category_id"] is not None:
        result["category_id"] = opts["category_id"]
    return result


def search_friend_products(env, search, options=None):
    """Search service products by name or internal reference."""
    _require_friend_user(env)
    if search in (None, "", False):
        raise UserError(_("search is required."))
    opts = _friend_catalog_options(options)
    env = _catalog_env(env, opts["lang"])
    products = _search_products(
        env,
        search=search,
        category_id=opts["category_id"],
    )
    result = {
        "success": True,
        "count": len(products),
        "search": str(search).strip(),
        "products": [_serialize_friend_product(env, product) for product in products],
    }
    if opts["category_id"] is not None:
        result["category_id"] = opts["category_id"]
    return result


def list_friend_product_categories(env, options=None):
    """List all product categories for the mobile catalog."""
    _require_friend_user(env)
    opts = _friend_catalog_options(options)
    env = _catalog_env(env, opts["lang"])
    category_model = env["product.category"].sudo()
    order = (
        "sequence, complete_name"
        if "sequence" in category_model._fields
        else "complete_name"
    )
    categories = category_model.search([], order=order)
    return {
        "success": True,
        "count": len(categories),
        "categories": [
            _serialize_friend_category(env, category) for category in categories
        ],
    }
