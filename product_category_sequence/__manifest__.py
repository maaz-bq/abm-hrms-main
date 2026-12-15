{
    "name": "Product Category Sequence",
    "summary": "Drag-and-drop ordering for product categories",
    "version": "18.0.1.0.0",
    "license": "LGPL-3",
    "category": "Inventory/Inventory",
    "author": "Binary Quest Limited",
    "depends": ["product"],
    "data": [
        "views/product_category_views.xml",
    ],
    "post_init_hook": "post_init_hook",
    "installable": True,
    "application": False,
}
