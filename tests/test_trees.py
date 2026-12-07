"""Suíte de testes automatizados (unittest) com verificação de invariantes das árvores."""

from __future__ import annotations

import os
import random
import sys
import unittest
from typing import List

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from backend import BPlusTree, BPlusTreeNode, BTree, BTreeNode  # noqa: E402


def assert_btree_invariants(test: unittest.TestCase, tree: BTree) -> List[int]:
    """Valida todos os invariantes estruturais de uma Árvore B e retorna suas chaves em ordem."""
    leaf_depths: set[int] = set()
    ordered_keys: List[int] = []

    def walk(node: BTreeNode, depth: int, low: float, high: float) -> None:
        # Chaves ordenadas e dentro dos limites do nó pai
        for idx, key in enumerate(node.keys):
            test.assertGreater(key, low)
            test.assertLess(key, high)
            if idx > 0:
                test.assertGreater(key, node.keys[idx - 1])

        # Limites de ocupação
        test.assertLessEqual(len(node.keys), tree.max_keys)
        if node is not tree.root:
            test.assertGreaterEqual(len(node.keys), tree.min_keys)
            test.assertIsNotNone(node.parent)
        else:
            test.assertIsNone(node.parent)

        if node.leaf:
            test.assertEqual(len(node.children), 0)
            leaf_depths.add(depth)
            ordered_keys.extend(node.keys)
        else:
            test.assertEqual(len(node.children), len(node.keys) + 1)
            for idx, child in enumerate(node.children):
                test.assertIs(child.parent, node)
                child_low = low if idx == 0 else node.keys[idx - 1]
                child_high = high if idx == len(node.keys) else node.keys[idx]
                walk(child, depth + 1, child_low, child_high)
                if idx < len(node.keys):
                    ordered_keys.append(node.keys[idx])

    walk(tree.root, 0, float("-inf"), float("inf"))
    test.assertEqual(len(leaf_depths), 1, "Todas as folhas devem estar no mesmo nível.")
    return ordered_keys


def assert_bplustree_invariants(test: unittest.TestCase, tree: BPlusTree) -> List[int]:
    """Valida todos os invariantes estruturais de uma Árvore B+ e retorna chaves das folhas."""
    leaf_depths: set[int] = set()
    visited_leaves: List[BPlusTreeNode] = []

    def walk(node: BPlusTreeNode, depth: int, low: float, high: float) -> None:
        for idx, key in enumerate(node.keys):
            if idx > 0:
                test.assertGreater(key, node.keys[idx - 1])
            test.assertGreaterEqual(key, low)
            test.assertLess(key, high)

        test.assertLessEqual(len(node.keys), tree.max_keys)
        if node is not tree.root:
            min_expected = tree.min_leaf_keys if node.leaf else tree.min_internal_keys
            test.assertGreaterEqual(len(node.keys), min_expected)
            test.assertIsNotNone(node.parent)
        else:
            test.assertIsNone(node.parent)

        if node.leaf:
            test.assertEqual(len(node.children), 0)
            leaf_depths.add(depth)
            visited_leaves.append(node)
        else:
            test.assertEqual(len(node.children), len(node.keys) + 1)
            for idx, child in enumerate(node.children):
                test.assertIs(child.parent, node)
                child_low = low if idx == 0 else node.keys[idx - 1]
                child_high = high if idx == len(node.keys) else node.keys[idx]
                walk(child, depth + 1, child_low, child_high)

    walk(tree.root, 0, float("-inf"), float("inf"))
    test.assertEqual(len(leaf_depths), 1, "Todas as folhas devem estar no mesmo nível.")

    # Verifica encadeamento sequencial das folhas
    chained_keys: List[int] = []
    current = visited_leaves[0]
    for idx, expected_leaf in enumerate(visited_leaves):
        test.assertIs(current, expected_leaf)
        chained_keys.extend(current.keys)
        current = current.next
        if idx == len(visited_leaves) - 1:
            test.assertIsNone(current)

    test.assertEqual(chained_keys, sorted(chained_keys))
    test.assertEqual(len(chained_keys), len(set(chained_keys)))
    return chained_keys


class TestBTree(unittest.TestCase):
    """Testes unitários e de invariantes para a Árvore B."""

    def test_invalid_order_raises(self):
        for invalid in (-1, 0, 1, 2, True, False, "3", 3.5):
            with self.assertRaises(ValueError):
                BTree(order=invalid)  # type: ignore[arg-type]

    def test_insert_search_and_duplicates(self):
        tree = BTree(order=3)
        values = [10, 20, 5, 6, 12, 30, 7, 17]
        for value in values:
            self.assertTrue(tree.insert(value))

        # Duplicado deve retornar False e não corromper a árvore
        self.assertFalse(tree.insert(10))

        for value in values:
            self.assertTrue(tree.search(value))
        self.assertFalse(tree.search(999))
        self.assertEqual(assert_btree_invariants(self, tree), sorted(values))

    def test_delete_and_edge_cases(self):
        tree = BTree(order=3)
        self.assertFalse(tree.search(10))
        self.assertFalse(tree.delete(10))

        values = [10, 20, 5, 6, 12, 30, 7, 17]
        for value in values:
            tree.insert(value)

        for value in (6, 12, 20):
            self.assertTrue(tree.delete(value))
            self.assertFalse(tree.search(value))
            assert_btree_invariants(self, tree)

        self.assertFalse(tree.delete(999))
        remaining = sorted(set(values) - {6, 12, 20})
        self.assertEqual(assert_btree_invariants(self, tree), remaining)

    def test_large_dataset_multiple_orders(self):
        for order in (3, 4, 5, 6):
            with self.subTest(order=order):
                tree = BTree(order=order)
                values = list(range(-25, 75))
                for value in values:
                    self.assertTrue(tree.insert(value))
                self.assertEqual(assert_btree_invariants(self, tree), sorted(values))

                to_delete = values[::2]
                for value in to_delete:
                    self.assertTrue(tree.delete(value))
                    assert_btree_invariants(self, tree)

                expected = sorted(set(values) - set(to_delete))
                self.assertEqual(assert_btree_invariants(self, tree), expected)
                for value in expected:
                    self.assertTrue(tree.search(value))
                for value in to_delete:
                    self.assertFalse(tree.search(value))

    def test_random_fuzz_operations(self):
        rng = random.Random(42)
        for order in (3, 4, 5):
            tree = BTree(order=order)
            present: set[int] = set()
            for _ in range(300):
                val = rng.randint(-100, 100)
                if rng.random() < 0.65:
                    inserted = tree.insert(val)
                    self.assertEqual(inserted, val not in present)
                    present.add(val)
                else:
                    deleted = tree.delete(val)
                    self.assertEqual(deleted, val in present)
                    present.discard(val)
                self.assertEqual(assert_btree_invariants(self, tree), sorted(present))

    def test_history_tracking(self):
        tree = BTree(order=3)
        tree.insert(10)
        tree.insert(20)
        tree.insert(5)
        tree.delete(10)
        self.assertEqual(len(tree.get_history()), 4)
        tree.clear_history()
        self.assertEqual(tree.get_history(), [])


class TestBPlusTree(unittest.TestCase):
    """Testes unitários e de invariantes para a Árvore B+."""

    def test_invalid_order_raises(self):
        for invalid in (-1, 0, 1, 2, True, False, "4"):
            with self.assertRaises(ValueError):
                BPlusTree(order=invalid)  # type: ignore[arg-type]

    def test_insert_search_and_duplicates(self):
        tree = BPlusTree(order=3)
        values = [10, 20, 5, 6, 12, 30, 7, 17]
        for value in values:
            self.assertTrue(tree.insert(value))

        self.assertFalse(tree.insert(10))

        for value in values:
            self.assertTrue(tree.search(value))
        self.assertFalse(tree.search(-1))
        self.assertEqual(assert_bplustree_invariants(self, tree), sorted(values))

    def test_delete_and_rebalancing(self):
        tree = BPlusTree(order=3)
        self.assertFalse(tree.delete(10))

        values = [10, 20, 5, 6, 12, 30, 7, 17]
        for value in values:
            tree.insert(value)

        for value in (6, 12, 20, 5, 30):
            self.assertTrue(tree.delete(value))
            self.assertFalse(tree.search(value))
            assert_bplustree_invariants(self, tree)

        remaining = sorted(set(values) - {6, 12, 20, 5, 30})
        self.assertEqual(assert_bplustree_invariants(self, tree), remaining)

    def test_large_dataset_multiple_orders(self):
        for order in (3, 4, 5, 6):
            with self.subTest(order=order):
                tree = BPlusTree(order=order)
                values = list(range(-20, 80))
                for value in values:
                    self.assertTrue(tree.insert(value))
                self.assertEqual(assert_bplustree_invariants(self, tree), sorted(values))

                to_delete = values[::2]
                for value in to_delete:
                    self.assertTrue(tree.delete(value))
                    assert_bplustree_invariants(self, tree)

                expected = sorted(set(values) - set(to_delete))
                self.assertEqual(assert_bplustree_invariants(self, tree), expected)

    def test_random_fuzz_operations(self):
        rng = random.Random(1337)
        for order in (3, 4, 5):
            tree = BPlusTree(order=order)
            present: set[int] = set()
            for _ in range(300):
                val = rng.randint(-100, 100)
                if rng.random() < 0.65:
                    inserted = tree.insert(val)
                    self.assertEqual(inserted, val not in present)
                    present.add(val)
                else:
                    deleted = tree.delete(val)
                    self.assertEqual(deleted, val in present)
                    present.discard(val)
                self.assertEqual(
                    assert_bplustree_invariants(self, tree), sorted(present)
                )


if __name__ == "__main__":
    unittest.main()
