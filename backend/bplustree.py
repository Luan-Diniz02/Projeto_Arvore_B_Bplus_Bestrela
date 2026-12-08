"""Implementação de Árvore B+ (convenção de ordem m de Knuth, m >= 3)."""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from typing import Any, Dict, Iterable, List, Optional


def _validate_order(order: int) -> int:
    """Valida se a ordem informada é um inteiro >= 3 (rejeitando bool)."""
    if isinstance(order, bool) or not isinstance(order, int) or order < 3:
        raise ValueError("A ordem da árvore deve ser um inteiro maior ou igual a 3.")
    return order


class BPlusTreeNode:
    """Nó da Árvore B+."""

    def __init__(self, leaf: bool = False):
        self.keys: List[int] = []
        self.children: List[BPlusTreeNode] = []
        self.leaf: bool = leaf
        self.next: Optional[BPlusTreeNode] = None
        self.parent: Optional[BPlusTreeNode] = None


class BPlusTree:
    """Árvore B+ com folhas encadeadas e ordem m (máximo de m filhos e m - 1 chaves)."""

    def __init__(self, order: int = 3):
        self.order: int = _validate_order(order)
        self.max_keys: int = self.order - 1
        self.min_leaf_keys: int = self.order // 2
        self.min_internal_keys: int = (self.order + 1) // 2 - 1
        self.root: BPlusTreeNode = BPlusTreeNode(leaf=True)
        self.history: List[str] = []
        self.last_trace: List[Dict[str, Any]] = []

    def _record_event(self, event: str, **details: Any) -> None:
        self.last_trace.append({"event": event, **details})

    def insert(self, value: int) -> bool:
        """Insere um valor na árvore. Retorna False se o valor já existir."""
        self.last_trace = []
        leaf = self._find_leaf(self.root, value, trace=True)
        idx = bisect_left(leaf.keys, value)
        if idx < len(leaf.keys) and leaf.keys[idx] == value:
            self.history.append(f"Inserir: {value} (duplicado ignorado)")
            self._record_event("duplicate", value=value)
            return False

        self.history.append(f"Inserir: {value}")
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

    def _find_leaf(
        self, node: BPlusTreeNode, value: int, trace: bool = False
    ) -> BPlusTreeNode:
        current = node
        while not current.leaf:
            if trace:
                self._record_event("visit", keys=list(current.keys), leaf=False)
            idx = bisect_right(current.keys, value)
            current = current.children[idx]
        if trace:
            self._record_event("visit", keys=list(current.keys), leaf=True)
        return current

    def _split_node(self, node: BPlusTreeNode) -> None:
        mid = len(node.keys) // 2
        right = BPlusTreeNode(leaf=node.leaf)

        if node.leaf:
            right.keys = node.keys[mid:]
            node.keys = node.keys[:mid]
            right.next = node.next
            node.next = right
            promoted_key = right.keys[0]
        else:
            promoted_key = node.keys[mid]
            right.keys = node.keys[mid + 1 :]
            right.children = node.children[mid + 1 :]
            node.keys = node.keys[:mid]
            node.children = node.children[: mid + 1]
            for child in right.children:
                child.parent = right

        self._record_event(
            "split",
            leaf=node.leaf,
            promoted=promoted_key,
            left_keys=list(node.keys),
            right_keys=list(right.keys),
        )

        if node.parent is None:
            new_root = BPlusTreeNode(leaf=False)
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

    def search(self, value: int) -> bool:
        """Busca um valor na árvore e retorna True se encontrado."""
        self.last_trace = []
        leaf = self._find_leaf(self.root, value, trace=True)
        idx = bisect_left(leaf.keys, value)
        found = idx < len(leaf.keys) and leaf.keys[idx] == value
        self._record_event("search_result", value=value, found=found)
        return found

    def range_search(self, start: int, end: int) -> List[int]:
        """Retorna todas as chaves no intervalo fechado [start, end] via folhas encadeadas."""
        self.last_trace = []
        if start > end:
            return []

        results: List[int] = []
        leaf = self._find_leaf(self.root, start, trace=True)

        while leaf is not None:
            for key in leaf.keys:
                if key > end:
                    self._record_event(
                        "range_result", start=start, end=end, count=len(results)
                    )
                    return results
                if key >= start:
                    results.append(key)
            leaf = leaf.next
            if leaf is not None:
                self._record_event("leaf_scan", keys=list(leaf.keys), leaf=True)

        self._record_event("range_result", start=start, end=end, count=len(results))
        return results

    def delete(self, value: int) -> bool:
        """Remove um valor da árvore. Retorna True se removido ou False se não existir."""
        self.last_trace = []
        leaf = self._find_leaf(self.root, value, trace=True)
        idx = bisect_left(leaf.keys, value)

        if idx >= len(leaf.keys) or leaf.keys[idx] != value:
            self.history.append(f"Excluir: {value} (não encontrado)")
            self._record_event("not_found", value=value)
            return False

        self.history.append(f"Excluir: {value}")
        leaf.keys.pop(idx)
        self._record_event("delete_key", value=value, keys=list(leaf.keys))

        if leaf is not self.root:
            if idx == 0 and leaf.keys:
                self._refresh_separator(leaf, value, leaf.keys[0])
            if len(leaf.keys) < self.min_leaf_keys:
                self._rebalance(leaf)

        if not self.root.leaf and len(self.root.keys) == 0 and self.root.children:
            self.root = self.root.children[0]
            self.root.parent = None

        return True

    def _refresh_separator(
        self, node: BPlusTreeNode, old_key: int, new_key: int
    ) -> None:
        current = node.parent
        while current is not None:
            for idx, key in enumerate(current.keys):
                if key == old_key:
                    current.keys[idx] = new_key
                    return
            current = current.parent

    def _rebalance(self, node: BPlusTreeNode) -> None:
        parent = node.parent
        if parent is None:
            return

        node_idx = parent.children.index(node)
        min_keys = self.min_leaf_keys if node.leaf else self.min_internal_keys

        if node_idx > 0:
            left_sibling = parent.children[node_idx - 1]
            if len(left_sibling.keys) > min_keys:
                self._borrow_from_left(node, left_sibling, parent, node_idx)
                return

        if node_idx < len(parent.children) - 1:
            right_sibling = parent.children[node_idx + 1]
            if len(right_sibling.keys) > min_keys:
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
        node: BPlusTreeNode,
        left_sibling: BPlusTreeNode,
        parent: BPlusTreeNode,
        node_idx: int,
    ) -> None:
        if node.leaf:
            borrowed_key = left_sibling.keys.pop()
            node.keys.insert(0, borrowed_key)
            parent.keys[node_idx - 1] = node.keys[0]
        else:
            borrowed_key = left_sibling.keys.pop()
            borrowed_child = left_sibling.children.pop()
            node.keys.insert(0, parent.keys[node_idx - 1])
            parent.keys[node_idx - 1] = borrowed_key
            node.children.insert(0, borrowed_child)
            borrowed_child.parent = node
        self._record_event("borrow_left", node_keys=list(node.keys))

    def _borrow_from_right(
        self,
        node: BPlusTreeNode,
        right_sibling: BPlusTreeNode,
        parent: BPlusTreeNode,
        node_idx: int,
    ) -> None:
        if node.leaf:
            borrowed_key = right_sibling.keys.pop(0)
            node.keys.append(borrowed_key)
            parent.keys[node_idx] = right_sibling.keys[0]
        else:
            borrowed_key = right_sibling.keys.pop(0)
            borrowed_child = right_sibling.children.pop(0)
            node.keys.append(parent.keys[node_idx])
            parent.keys[node_idx] = borrowed_key
            node.children.append(borrowed_child)
            borrowed_child.parent = node
        self._record_event("borrow_right", node_keys=list(node.keys))

    def _merge(
        self,
        left_node: BPlusTreeNode,
        right_node: BPlusTreeNode,
        parent: BPlusTreeNode,
        left_idx: int,
    ) -> None:
        if left_node.leaf:
            left_node.keys.extend(right_node.keys)
            left_node.next = right_node.next
        else:
            left_node.keys.append(parent.keys[left_idx])
            left_node.keys.extend(right_node.keys)
            left_node.children.extend(right_node.children)
            for child in right_node.children:
                child.parent = left_node

        parent.keys.pop(left_idx)
        parent.children.pop(left_idx + 1)
        self._record_event("merge", merged_keys=list(left_node.keys))

        if parent is not self.root and len(parent.keys) < self.min_internal_keys:
            self._rebalance(parent)

    def get_metrics(self) -> Dict[str, Any]:
        """Retorna métricas estruturais da árvore (altura, nós, chaves únicas e ocupação)."""
        node_count = 0
        leaf_count = 0
        total_node_keys = 0
        stored_keys = 0
        height = 0

        def walk(node: BPlusTreeNode, depth: int) -> None:
            nonlocal node_count, leaf_count, total_node_keys, stored_keys, height
            node_count += 1
            total_node_keys += len(node.keys)
            if depth > height:
                height = depth
            if node.leaf:
                leaf_count += 1
                stored_keys += len(node.keys)
            else:
                for child in node.children:
                    walk(child, depth + 1)

        walk(self.root, 1)
        total_capacity = node_count * self.max_keys
        fill_factor = (total_node_keys / total_capacity) if total_capacity > 0 else 0.0
        return {
            "order": self.order,
            "height": height,
            "node_count": node_count,
            "leaf_count": leaf_count,
            "key_count": stored_keys,
            "fill_factor": round(fill_factor, 4),
        }

    def get_history(self) -> List[str]:
        """Retorna cópia do histórico de operações."""
        return self.history.copy()

    def clear_history(self) -> None:
        """Limpa o histórico de operações."""
        self.history.clear()

    def display(self, node: Optional[BPlusTreeNode] = None, level: int = 0) -> None:
        """Exibe a árvore no console."""
        if node is None:
            node = self.root

        suffix = " (Folha)" if node.leaf else ""
        print(f"Nível {level}: {node.keys}{suffix}")

        if not node.leaf:
            for child in node.children:
                self.display(child, level + 1)

    def display_leaves(self) -> None:
        """Exibe a lista encadeada de folhas da esquerda para a direita."""
        current = self.root
        while not current.leaf:
            current = current.children[0]

        print("Folhas: ", end="")
        while current:
            print(current.keys, end=" -> ")
            current = current.next
        print("None")

    def __str__(self) -> str:
        return self._str_helper(self.root, 0)

    def _str_helper(self, node: BPlusTreeNode, level: int) -> str:
        suffix = " (Folha)" if node.leaf else ""
        result = "  " * level + f"Nível {level}: {node.keys}{suffix}\n"
        if not node.leaf:
            for child in node.children:
                result += self._str_helper(child, level + 1)
        return result
