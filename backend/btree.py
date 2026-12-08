"""Implementação de Árvore B (convenção de ordem m de Knuth, m >= 3)."""

from __future__ import annotations

from bisect import bisect_left
from typing import Any, Dict, Iterable, List, Optional


def _validate_order(order: int) -> int:
    """Valida se a ordem informada é um inteiro >= 3 (rejeitando bool)."""
    if isinstance(order, bool) or not isinstance(order, int) or order < 3:
        raise ValueError("A ordem da árvore deve ser um inteiro maior ou igual a 3.")
    return order


class BTreeNode:
    """Nó da Árvore B."""

    def __init__(self, leaf: bool = False):
        self.keys: List[int] = []
        self.children: List[BTreeNode] = []
        self.leaf: bool = leaf
        self.parent: Optional[BTreeNode] = None

    def is_full(self, order: int) -> bool:
        """Retorna True se o nó atingiu ou excedeu o limite máximo de chaves (order - 1)."""
        return len(self.keys) >= order - 1


class BTree:
    """Árvore B balanceada parametrizada pela ordem m (máximo de m filhos e m - 1 chaves)."""

    def __init__(self, order: int = 3):
        self.order: int = _validate_order(order)
        self.max_keys: int = self.order - 1
        self.min_keys: int = (self.order + 1) // 2 - 1
        self.root: BTreeNode = BTreeNode(leaf=True)
        self.history: List[str] = []
        self.last_trace: List[Dict[str, Any]] = []

    def _record_event(self, event: str, **details: Any) -> None:
        self.last_trace.append({"event": event, **details})

    def insert(self, value: int) -> bool:
        """Insere um valor na árvore. Retorna False se o valor já existir."""
        self.last_trace = []
        if self._contains(self.root, value, trace=True):
            self.history.append(f"Inserir: {value} (duplicado ignorado)")
            self._record_event("duplicate", value=value)
            return False

        self.history.append(f"Inserir: {value}")
        leaf = self._find_leaf(self.root, value)
        idx = bisect_left(leaf.keys, value)
        leaf.keys.insert(idx, value)
        self._record_event("insert_leaf", value=value, keys=list(leaf.keys))

        if len(leaf.keys) > self.max_keys:
            self._split_node(leaf)
        return True

    def insert_many(self, values: Iterable[int]) -> Dict[str, List[int]]:
        """Insere múltiplos valores em lote e retorna inseridos e duplicados."""
        inserted: List[int] = []
        duplicates: List[int] = []
        for value in values:
            if self.insert(value):
                inserted.append(value)
            else:
                duplicates.append(value)
        return {"inserted": inserted, "duplicates": duplicates}

    def _find_leaf(self, node: BTreeNode, value: int) -> BTreeNode:
        current = node
        while not current.leaf:
            idx = bisect_left(current.keys, value)
            current = current.children[idx]
        return current

    def _split_node(self, node: BTreeNode) -> None:
        mid = len(node.keys) // 2
        promoted_key = node.keys[mid]

        right = BTreeNode(leaf=node.leaf)
        right.keys = node.keys[mid + 1 :]
        node.keys = node.keys[:mid]

        if not node.leaf:
            right.children = node.children[mid + 1 :]
            node.children = node.children[: mid + 1]
            for child in right.children:
                child.parent = right

        self._record_event(
            "split",
            promoted=promoted_key,
            left_keys=list(node.keys),
            right_keys=list(right.keys),
        )

        if node.parent is None:
            new_root = BTreeNode(leaf=False)
            new_root.keys = [promoted_key]
            new_root.children = [node, right]
            node.parent = new_root
            right.parent = new_root
            self.root = new_root
            return

        parent = node.parent
        right.parent = parent
        child_idx = parent.children.index(node)
        parent.keys.insert(child_idx, promoted_key)
        parent.children.insert(child_idx + 1, right)

        if len(parent.keys) > self.max_keys:
            self._split_node(parent)

    def _contains(self, node: BTreeNode, value: int, trace: bool = False) -> bool:
        current = node
        while True:
            if trace:
                self._record_event("visit", keys=list(current.keys), leaf=current.leaf)
            idx = bisect_left(current.keys, value)
            if idx < len(current.keys) and current.keys[idx] == value:
                return True
            if current.leaf:
                return False
            current = current.children[idx]

    def search(self, value: int, node: Optional[BTreeNode] = None) -> bool:
        """Busca um valor na árvore e retorna True se encontrado."""
        self.last_trace = []
        target = self.root if node is None else node
        found = self._contains(target, value, trace=True)
        self._record_event("search_result", value=value, found=found)
        return found

    def range_search(self, start: int, end: int) -> List[int]:
        """Retorna todas as chaves no intervalo fechado [start, end] em ordem crescente."""
        self.last_trace = []
        if start > end:
            return []

        results: List[int] = []

        def traverse(node: BTreeNode) -> None:
            self._record_event("visit", keys=list(node.keys), leaf=node.leaf)
            idx = bisect_left(node.keys, start)
            while idx < len(node.keys):
                if not node.leaf:
                    traverse(node.children[idx])
                key = node.keys[idx]
                if key > end:
                    return
                if key >= start:
                    results.append(key)
                idx += 1
            if not node.leaf:
                traverse(node.children[len(node.keys)])

        traverse(self.root)
        self._record_event("range_result", start=start, end=end, count=len(results))
        return results

    def delete(self, value: int) -> bool:
        """Remove um valor da árvore. Retorna True se removido ou False se não existir."""
        self.last_trace = []
        node, idx = self._find_node_with_key(self.root, value)
        if node is None:
            self.history.append(f"Excluir: {value} (não encontrado)")
            self._record_event("not_found", value=value)
            return False

        self.history.append(f"Excluir: {value}")

        if node.leaf:
            node.keys.pop(idx)
            target = node
        else:
            pred_node = node.children[idx]
            while not pred_node.leaf:
                pred_node = pred_node.children[-1]
            node.keys[idx] = pred_node.keys.pop()
            target = pred_node

        self._record_event("delete_key", value=value, keys=list(target.keys))

        if target is not self.root and len(target.keys) < self.min_keys:
            self._rebalance(target)

        if not self.root.leaf and len(self.root.keys) == 0 and self.root.children:
            self.root = self.root.children[0]
            self.root.parent = None

        return True

    def _find_node_with_key(
        self, node: BTreeNode, value: int
    ) -> tuple[Optional[BTreeNode], int]:
        current = node
        while True:
            self._record_event("visit", keys=list(current.keys), leaf=current.leaf)
            idx = bisect_left(current.keys, value)
            if idx < len(current.keys) and current.keys[idx] == value:
                return current, idx
            if current.leaf:
                return None, -1
            current = current.children[idx]

    def _rebalance(self, node: BTreeNode) -> None:
        parent = node.parent
        if parent is None:
            return

        node_idx = parent.children.index(node)

        if node_idx > 0:
            left_sibling = parent.children[node_idx - 1]
            if len(left_sibling.keys) > self.min_keys:
                self._borrow_from_left(node, left_sibling, parent, node_idx)
                return

        if node_idx < len(parent.children) - 1:
            right_sibling = parent.children[node_idx + 1]
            if len(right_sibling.keys) > self.min_keys:
                self._borrow_from_right(node, right_sibling, parent, node_idx)
                return

        if node_idx > 0:
            left_sibling = parent.children[node_idx - 1]
            self._merge(left_sibling, node, parent, node_idx - 1)
        else:
            right_sibling = parent.children[node_idx + 1]
            self._merge(node, right_sibling, parent, node_idx)

    def _borrow_from_left(
        self,
        node: BTreeNode,
        left_sibling: BTreeNode,
        parent: BTreeNode,
        node_idx: int,
    ) -> None:
        node.keys.insert(0, parent.keys[node_idx - 1])
        parent.keys[node_idx - 1] = left_sibling.keys.pop()

        if not node.leaf:
            moved_child = left_sibling.children.pop()
            moved_child.parent = node
            node.children.insert(0, moved_child)
        self._record_event("borrow_left", node_keys=list(node.keys))

    def _borrow_from_right(
        self,
        node: BTreeNode,
        right_sibling: BTreeNode,
        parent: BTreeNode,
        node_idx: int,
    ) -> None:
        node.keys.append(parent.keys[node_idx])
        parent.keys[node_idx] = right_sibling.keys.pop(0)

        if not node.leaf:
            moved_child = right_sibling.children.pop(0)
            moved_child.parent = node
            node.children.append(moved_child)
        self._record_event("borrow_right", node_keys=list(node.keys))

    def _merge(
        self,
        left_node: BTreeNode,
        right_node: BTreeNode,
        parent: BTreeNode,
        sep_idx: int,
    ) -> None:
        left_node.keys.append(parent.keys.pop(sep_idx))
        left_node.keys.extend(right_node.keys)

        if not left_node.leaf:
            for child in right_node.children:
                child.parent = left_node
            left_node.children.extend(right_node.children)

        parent.children.pop(sep_idx + 1)
        self._record_event("merge", merged_keys=list(left_node.keys))

        if parent is not self.root and len(parent.keys) < self.min_keys:
            self._rebalance(parent)

    def get_metrics(self) -> Dict[str, Any]:
        """Retorna métricas estruturais da árvore (altura, nós, chaves e taxa de ocupação)."""
        node_count = 0
        leaf_count = 0
        total_keys = 0
        height = 0

        def walk(node: BTreeNode, depth: int) -> None:
            nonlocal node_count, leaf_count, total_keys, height
            node_count += 1
            total_keys += len(node.keys)
            if depth > height:
                height = depth
            if node.leaf:
                leaf_count += 1
            else:
                for child in node.children:
                    walk(child, depth + 1)

        walk(self.root, 1)
        total_capacity = node_count * self.max_keys
        fill_factor = (total_keys / total_capacity) if total_capacity > 0 else 0.0
        return {
            "order": self.order,
            "height": height,
            "node_count": node_count,
            "leaf_count": leaf_count,
            "key_count": total_keys,
            "fill_factor": round(fill_factor, 4),
        }

    def get_history(self) -> List[str]:
        """Retorna cópia do histórico de operações."""
        return self.history.copy()

    def clear_history(self) -> None:
        """Limpa o histórico de operações."""
        self.history.clear()

    def display(self, node: Optional[BTreeNode] = None, level: int = 0) -> None:
        """Exibe a árvore no console."""
        if node is None:
            node = self.root

        print(f"Nível {level}: {node.keys}")
        if not node.leaf:
            for child in node.children:
                self.display(child, level + 1)

    def __str__(self) -> str:
        return self._str_helper(self.root, 0)

    def _str_helper(self, node: BTreeNode, level: int) -> str:
        result = "  " * level + f"Nível {level}: {node.keys}\n"
        if not node.leaf:
            for child in node.children:
                result += self._str_helper(child, level + 1)
        return result
