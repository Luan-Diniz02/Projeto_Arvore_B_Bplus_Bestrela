"""Suíte de testes automatizados (unittest) com verificação de invariantes das árvores B, B+ e B*."""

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

from backend import (  # noqa: E402
    BPlusTree,
    BPlusTreeNode,
    BStarTree,
    BStarTreeNode,
    BTree,
    BTreeNode,
    run_benchmark,
)


def assert_btree_invariants(test: unittest.TestCase, tree: BTree) -> List[int]:
    """Valida todos os invariantes estruturais de uma Árvore B e retorna suas chaves em ordem."""
    leaf_depths: set[int] = set()
    ordered_keys: List[int] = []

    def walk(node: BTreeNode, depth: int, low: float, high: float) -> None:
        for idx, key in enumerate(node.keys):
            test.assertGreater(key, low)
            test.assertLess(key, high)
            if idx > 0:
                test.assertGreater(key, node.keys[idx - 1])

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


def assert_bstartree_invariants(test: unittest.TestCase, tree: BStarTree) -> List[int]:
    """Valida invariantes da Árvore B* (incluindo ocupação mínima ~2/3 fora da raiz)."""
    leaf_depths: set[int] = set()
    ordered_keys: List[int] = []

    def walk(node: BStarTreeNode, depth: int, low: float, high: float) -> None:
        for idx, key in enumerate(node.keys):
            test.assertGreater(key, low)
            test.assertLess(key, high)
            if idx > 0:
                test.assertGreater(key, node.keys[idx - 1])

        if node is tree.root:
            test.assertLessEqual(len(node.keys), tree.max_root_keys)
            test.assertIsNone(node.parent)
        else:
            test.assertLessEqual(len(node.keys), tree.max_keys)
            test.assertGreaterEqual(len(node.keys), tree.min_keys)
            test.assertIsNotNone(node.parent)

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


class TestBTree(unittest.TestCase):
    """Testes unitários e de invariantes para a Árvore B."""

    def test_invalid_order_raises(self):
        for invalid in (-1, 0, 1, 2, True, False, "3", 3.5):
            with self.assertRaises(ValueError):
                BTree(order=invalid)  # type: ignore[arg-type]

    def test_insert_search_range_and_duplicates(self):
        tree = BTree(order=3)
        values = [10, 20, 5, 6, 12, 30, 7, 17]
        report = tree.insert_many(values + [10, 20])
        self.assertEqual(report["inserted"], values)
        self.assertEqual(report["duplicates"], [10, 20])

        for value in values:
            self.assertTrue(tree.search(value))
        self.assertFalse(tree.search(999))
        self.assertEqual(tree.range_search(6, 17), [6, 7, 10, 12, 17])
        self.assertEqual(tree.range_search(20, 5), [])
        self.assertEqual(assert_btree_invariants(self, tree), sorted(values))

        metrics = tree.get_metrics()
        self.assertEqual(metrics["key_count"], len(values))
        self.assertGreater(metrics["fill_factor"], 0.0)

    def test_delete_and_edge_cases(self):
        tree = BTree(order=3)
        self.assertFalse(tree.search(10))
        self.assertFalse(tree.delete(10))

        values = [10, 20, 5, 6, 12, 30, 7, 17]
        tree.insert_many(values)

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
                tree.insert_many(values)
                self.assertEqual(assert_btree_invariants(self, tree), sorted(values))

                to_delete = values[::2]
                for value in to_delete:
                    self.assertTrue(tree.delete(value))
                    assert_btree_invariants(self, tree)

                expected = sorted(set(values) - set(to_delete))
                self.assertEqual(assert_btree_invariants(self, tree), expected)

    def test_random_fuzz_operations(self):
        rng = random.Random(42)
        for order in (3, 4, 5):
            tree = BTree(order=order)
            present: set[int] = set()
            for _ in range(300):
                val = rng.randint(-100, 100)
                if rng.random() < 0.65:
                    self.assertEqual(tree.insert(val), val not in present)
                    present.add(val)
                else:
                    self.assertEqual(tree.delete(val), val in present)
                    present.discard(val)
                self.assertEqual(assert_btree_invariants(self, tree), sorted(present))


class TestBPlusTree(unittest.TestCase):
    """Testes unitários e de invariantes para a Árvore B+."""

    def test_invalid_order_raises(self):
        for invalid in (-1, 0, 1, 2, True, False, "4"):
            with self.assertRaises(ValueError):
                BPlusTree(order=invalid)  # type: ignore[arg-type]

    def test_insert_search_range_and_duplicates(self):
        tree = BPlusTree(order=3)
        values = [10, 20, 5, 6, 12, 30, 7, 17]
        report = tree.insert_many(values + [10])
        self.assertEqual(report["inserted"], values)
        self.assertEqual(report["duplicates"], [10])

        for value in values:
            self.assertTrue(tree.search(value))
        self.assertEqual(tree.range_search(6, 20), [6, 7, 10, 12, 17, 20])
        self.assertEqual(assert_bplustree_invariants(self, tree), sorted(values))

    def test_random_fuzz_operations(self):
        rng = random.Random(1337)
        for order in (3, 4, 5):
            tree = BPlusTree(order=order)
            present: set[int] = set()
            for _ in range(300):
                val = rng.randint(-100, 100)
                if rng.random() < 0.65:
                    self.assertEqual(tree.insert(val), val not in present)
                    present.add(val)
                else:
                    self.assertEqual(tree.delete(val), val in present)
                    present.discard(val)
                self.assertEqual(
                    assert_bplustree_invariants(self, tree), sorted(present)
                )


class TestBStarTree(unittest.TestCase):
    """Testes unitários, de invariantes 2/3, redistribuição e split 2-para-3 para Árvore B*."""

    def test_invalid_order_raises(self):
        for invalid in (-1, 0, 1, 2, True, False, "5"):
            with self.assertRaises(ValueError):
                BStarTree(order=invalid)  # type: ignore[arg-type]

    def test_redistribution_and_split_2_to_3_occur(self):
        tree = BStarTree(order=4)
        events_seen: set[str] = set()
        for value in range(1, 40):
            self.assertTrue(tree.insert(value))
            for evt in tree.last_trace:
                events_seen.add(evt["event"])
            assert_bstartree_invariants(self, tree)

        self.assertIn("redistribute", events_seen)
        self.assertIn("split_2_to_3", events_seen)
        self.assertEqual(tree.range_search(10, 15), [10, 11, 12, 13, 14, 15])

    def test_large_dataset_multiple_orders(self):
        for order in (3, 4, 5, 6):
            with self.subTest(order=order):
                tree = BStarTree(order=order)
                values = list(range(-20, 80))
                tree.insert_many(values)
                self.assertEqual(assert_bstartree_invariants(self, tree), sorted(values))

                to_delete = values[::2]
                for value in to_delete:
                    self.assertTrue(tree.delete(value))
                    assert_bstartree_invariants(self, tree)

                expected = sorted(set(values) - set(to_delete))
                self.assertEqual(assert_bstartree_invariants(self, tree), expected)

    def test_random_fuzz_operations(self):
        rng = random.Random(2026)
        for order in (3, 4, 5, 6):
            tree = BStarTree(order=order)
            present: set[int] = set()
            for _ in range(300):
                val = rng.randint(-100, 100)
                if rng.random() < 0.65:
                    self.assertEqual(tree.insert(val), val not in present)
                    present.add(val)
                else:
                    self.assertEqual(tree.delete(val), val in present)
                    present.discard(val)
                self.assertEqual(
                    assert_bstartree_invariants(self, tree), sorted(present)
                )


class TestBenchmark(unittest.TestCase):
    """Testes para o motor de benchmark comparativo."""

    def test_run_benchmark_returns_all_three_trees(self):
        report = run_benchmark(size=100, order=5, seed=42, range_queries=10)
        self.assertEqual(report["config"]["size"], 100)
        self.assertEqual(len(report["results"]), 3)
        types = [item["tree_type"] for item in report["results"]]
        self.assertEqual(types, ["b", "bplus", "bstar"])
        for item in report["results"]:
            self.assertEqual(item["found_count"], 100)
            self.assertEqual(item["key_count"], 100)
            self.assertGreater(item["fill_factor"], 0.0)

    def test_benchmark_validation(self):
        with self.assertRaises(ValueError):
            run_benchmark(size=5)
        with self.assertRaises(ValueError):
            run_benchmark(order=2)


if __name__ == "__main__":
    unittest.main()
