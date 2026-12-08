"""Motor de benchmark comparativo entre Árvore B, Árvore B+ e Árvore B*."""

from __future__ import annotations

import random
import time
from typing import Any, Dict, List, Type

from .bplustree import BPlusTree
from .bstartree import BStarTree
from .btree import BTree


def _benchmark_single(
    tree_cls: Type[Any],
    tree_key: str,
    label: str,
    order: int,
    values: List[int],
    queries: List[tuple[int, int]],
) -> Dict[str, Any]:
    tree = tree_cls(order=order)

    t0 = time.perf_counter()
    for val in values:
        tree.insert(val)
    insert_ms = (time.perf_counter() - t0) * 1000.0

    t1 = time.perf_counter()
    found_count = sum(1 for val in values if tree.search(val))
    search_ms = (time.perf_counter() - t1) * 1000.0

    t2 = time.perf_counter()
    range_total_hits = 0
    for start, end in queries:
        range_total_hits += len(tree.range_search(start, end))
    range_ms = (time.perf_counter() - t2) * 1000.0

    metrics = tree.get_metrics()
    return {
        "tree_type": tree_key,
        "label": label,
        "order": order,
        "insert_ms": round(insert_ms, 3),
        "search_ms": round(search_ms, 3),
        "range_search_ms": round(range_ms, 3),
        "found_count": found_count,
        "range_hits": range_total_hits,
        "height": metrics["height"],
        "node_count": metrics["node_count"],
        "leaf_count": metrics["leaf_count"],
        "key_count": metrics["key_count"],
        "fill_factor": metrics["fill_factor"],
        "fill_factor_pct": round(metrics["fill_factor"] * 100.0, 2),
    }


def run_benchmark(
    size: int = 500,
    order: int = 5,
    seed: int = 42,
    range_queries: int = 50,
) -> Dict[str, Any]:
    """Executa benchmark comparativo reprodutível entre Árvore B, B+ e B*."""
    if isinstance(size, bool) or not isinstance(size, int) or size < 10 or size > 20000:
        raise ValueError("O tamanho do dataset deve ser um inteiro entre 10 e 20000.")
    if isinstance(order, bool) or not isinstance(order, int) or order < 3 or order > 64:
        raise ValueError("A ordem deve ser um inteiro entre 3 e 64.")
    if (
        isinstance(range_queries, bool)
        or not isinstance(range_queries, int)
        or range_queries < 1
        or range_queries > 500
    ):
        raise ValueError("A quantidade de consultas por intervalo deve estar entre 1 e 500.")

    rng = random.Random(seed)
    values = list(range(1, size + 1))
    rng.shuffle(values)

    queries: List[tuple[int, int]] = []
    span = max(5, size // 10)
    for _ in range(range_queries):
        low = rng.randint(1, max(1, size - span))
        queries.append((low, low + span))

    results = [
        _benchmark_single(BTree, "b", "Árvore B", order, values, queries),
        _benchmark_single(BPlusTree, "bplus", "Árvore B+", order, values, queries),
        _benchmark_single(BStarTree, "bstar", "Árvore B*", order, values, queries),
    ]

    return {
        "config": {
            "size": size,
            "order": order,
            "seed": seed,
            "range_queries": range_queries,
        },
        "results": results,
    }
