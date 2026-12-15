from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestProductCategorySequence(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Category = cls.env["product.category"]

    def test_categories_ordered_by_sequence(self):
        first = self.Category.create({"name": "Seq A", "sequence": 10})
        second = self.Category.create({"name": "Seq B", "sequence": 20})
        third = self.Category.create({"name": "Seq C", "sequence": 30})

        ordered = self.Category.search(
            [("id", "in", (first | second | third).ids)]
        )
        self.assertEqual(ordered.ids, [first.id, second.id, third.id])

    def test_sibling_categories_keep_parent_order(self):
        parent = self.Category.create({"name": "Parent", "sequence": 10})
        child_a = self.Category.create(
            {"name": "Child A", "parent_id": parent.id, "sequence": 10}
        )
        child_b = self.Category.create(
            {"name": "Child B", "parent_id": parent.id, "sequence": 20}
        )

        children = self.Category.search(
            [("parent_id", "=", parent.id)], order="sequence, complete_name"
        )
        self.assertEqual(children.ids, [child_a.id, child_b.id])
