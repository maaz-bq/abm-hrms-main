def post_init_hook(env):
    """Assign initial sequence values to existing categories."""
    categories = env["product.category"].search(
        [], order="parent_path, complete_name, id"
    )
    for index, category in enumerate(categories, start=1):
        category.sequence = index * 10
