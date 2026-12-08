"""Implementação de Árvore B* (B-Estrela) com redistribuição e split 2-para-3."""

from __future__ import annotations

import math
from bisect import bisect_left
from typing import Any, Dict, Iterable, List, Optional


def _validate_order(order: int) -> int:
    """Valida se a ordem informada é um inteiro >= 3 (rejeitando bool)."""
    if isinstance(order, bool) or not isinstance(order, int) or order < 3:
        raise ValueError("A ordem da árvore deve ser um inteiro maior ou igual a 3.")
    return order


class BStarTreeNode:
    """Nó da Árvore B*."""

    def __init__(self, leaf: bool = False):
        self.keys: List[int] = []
        self.children: List[BStarTreeNode] = []
        self.leaf: bool = leaf
        self.parent: Optional[BStarTreeNode] = None


class BStarTree:
    """Árvore B* de ordem m >= 3 com ocupação mínima ~2/3, redistribuição e split 2-para-3."""

    def __init__(self, order: int = 3):
        self.order: int = _validate_order(order)
        self.max_keys: int = self.order - 1
        self.min_keys: int = math.ceil((2 * self.order - 1) / 3) - 1
        self.max_root_keys: int = max(self.max_keys, 2 * self.min_keys)
        self.root: BStarTreeNode = BStarTreeNode(leaf=True)
        self.history: List[str] = []
        self.last_trace: List[Dict[str, Any]] = []

    def _record_event(self, event: str, **details: Any) -> None:
        self.last_trace.append({"event": event, **details})

    def insert(self, value: int) -> bool:
        """Insere um valor na árvore B*. Retorna False se o valor já existir."""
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

        limit = self.max_root_keys if leaf is self.root else self.max_keys
        if len(leaf.keys) > limit:
            self._handle_overflow(leaf)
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

    def _find_leaf(self, node: BStarTreeNode, value: int) -> BStarTreeNode:
        current = node
        while not current.leaf:
            idx = bisect_left(current.keys, value)
            current = current.children[idx]
        return current

    def _handle_overflow(self, node: BStarTreeNode) -> None:
        # Caso 1: Raiz cheia -> split 1-para-2
        if node.parent is None:
            self._split_root(node)
            return

        parent = node.parent
        node_idx = parent.children.index(node)

        # Caso 2: Tenta redistribuir com irmão direito se tiver espaço
        if node_idx < len(parent.children) - 1:
            right_sibling = parent.children[node_idx + 1]
            if len(right_sibling.keys) < self.max_keys:
                self._redistribute_pair(node, right_sibling, parent, node_idx)
                return

        # Caso 3: Tenta redistribuir com irmão esquerdo se tiver espaço
        if node_idx > 0:
            left_sibling = parent.children[node_idx - 1]
            if len(left_sibling.keys) < self.max_keys:
                self._redistribute_pair(left_sibling, node, parent, node_idx - 1)
                return

        # Caso 4: Irmão adjacente também está cheio -> split 2-para-3
        if node_idx < len(parent.children) - 1:
            right_sibling = parent.children[node_idx + 1]
            self._split_two_to_three(node, right_sibling, parent, node_idx)
        else:
            left_sibling = parent.children[node_idx - 1]
            self._split_two_to_three(left_sibling, node, parent, node_idx - 1)

    def _split_root(self, root: BStarTreeNode) -> None:
        mid = len(root.keys) // 2
        promoted_key = root.keys[mid]

        right = BStarTreeNode(leaf=root.leaf)
        right.keys = root.keys[mid + 1 :]
        root.keys = root.keys[:mid]

        if not root.leaf:
            right.children = root.children[mid + 1 :]
            root.children = root.children[: mid + 1]
            for child in right.children:
                child.parent = right

        new_root = BStarTreeNode(leaf=False)
        new_root.keys = [promoted_key]
        new_root.children = [root, right]
        root.parent = new_root
        right.parent = new_root
        self.root = new_root
        self._record_event(
            "split_root",
            promoted=promoted_key,
            left_keys=list(root.keys),
            right_keys=list(right.keys),
        )

    def _redistribute_pair(
        self,
        left: BStarTreeNode,
        right: BStarTreeNode,
        parent: BStarTreeNode,
        sep_idx: int,
    ) -> None:
        combined_keys = left.keys + [parent.keys[sep_idx]] + right.keys
        mid = len(combined_keys) // 2

        left.keys = combined_keys[:mid]
        parent.keys[sep_idx] = combined_keys[mid]
        right.keys = combined_keys[mid + 1 :]

        if not left.leaf:
            combined_children = left.children + right.children
            left.children = combined_children[: mid + 1]
            right.children = combined_children[mid + 1 :]
            for child in left.children:
                child.parent = left
            for child in right.children:
                child.parent = right

        self._record_event(
            "redistribute",
            separator=parent.keys[sep_idx],
            left_keys=list(left.keys),
            right_keys=list(right.keys),
        )

    def _split_two_to_three(
        self,
        left: BStarTreeNode,
        right: BStarTreeNode,
        parent: BStarTreeNode,
        sep_idx: int,
    ) -> None:
        combined_keys = left.keys + [parent.keys[sep_idx]] + right.keys
        total_remaining = len(combined_keys) - 2
        n1 = total_remaining // 3
        n2 = (total_remaining - n1) // 2

        sep1 = combined_keys[n1]
        sep2 = combined_keys[n1 + 1 + n2]

        middle = BStarTreeNode(leaf=left.leaf)
        middle.parent = parent

        left.keys = combined_keys[:n1]
        middle.keys = combined_keys[n1 + 1 : n1 + 1 + n2]
        right.keys = combined_keys[n1 + 1 + n2 + 1 :]

        if not left.leaf:
            combined_children = left.children + right.children
            left.children = combined_children[: n1 + 1]
            middle.children = combined_children[n1 + 1 : n1 + 1 + n2 + 1]
            right.children = combined_children[n1 + 1 + n2 + 1 :]
            for child in left.children:
                child.parent = left
            for child in middle.children:
                child.parent = middle
            for child in right.children:
                child.parent = right

        parent.keys[sep_idx : sep_idx + 1] = [sep1, sep2]
        parent.children.insert(sep_idx + 1, middle)
        self._record_event(
            "split_2_to_3",
            promoted=[sep1, sep2],
            nodes=[list(left.keys), list(middle.keys), list(right.keys)],
        )

        limit = self.max_root_keys if parent is self.root else self.max_keys
        if len(parent.keys) > limit:
            self._handle_overflow(parent)

    def _contains(self, node: BStarTreeNode, value: int, trace: bool = False) -> bool:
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

    def search(self, value: int) -> bool:
        """Busca um valor na árvore B* e retorna True se encontrado."""
        self.last_trace = []
        found = self._contains(self.root, value, trace=True)
        self._record_event("search_result", value=value, found=found)
        return found

    def range_search(self, start: int, end: int) -> List[int]:
        """Retorna todas as chaves no intervalo fechado [start, end] em ordem crescente."""
        self.last_trace = []
        if start > end:
            return []

        results: List[int] = []

        def traverse(node: BStarTreeNode) -> None:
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
        """Remove um valor da árvore B*. Retorna True se removido ou False se não existir."""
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
            self._handle_underflow(target)

        if not self.root.leaf and len(self.root.keys) == 0 and self.root.children:
            self.root = self.root.children[0]
            self.root.parent = None

        return True

    def _find_node_with_key(
        self, node: BStarTreeNode, value: int
    ) -> tuple[Optional[BStarTreeNode], int]:
        current = node
        while True:
            self._record_event("visit", keys=list(current.keys), leaf=current.leaf)
            idx = bisect_left(current.keys, value)
            if idx < len(current.keys) and current.keys[idx] == value:
                return current, idx
            if current.leaf:
                return None, -1
            current = current.children[idx]

    def _handle_underflow(self, node: BStarTreeNode) -> None:
        parent = node.parent
        if parent is None:
            return

        node_idx = parent.children.index(node)

        # Tenta emprestar do irmão esquerdo
        if node_idx > 0:
            left_sibling = parent.children[node_idx - 1]
            if len(left_sibling.keys) > self.min_keys:
                self._borrow_from_left(node, left_sibling, parent, node_idx)
                return

        # Tenta emprestar do irmão direito
        if node_idx < len(parent.children) - 1:
            right_sibling = parent.children[node_idx + 1]
            if len(right_sibling.keys) > self.min_keys:
                self._borrow_from_right(node, right_sibling, parent, node_idx)
                return

        # Se o pai tem 3 ou mais filhos, redistribui 3 nós ou faz merge 3-para-2
        if len(parent.children) >= 3:
            if node_idx == 0:
                left_idx = 0
            elif node_idx == len(parent.children) - 1:
                left_idx = node_idx - 2
            else:
                left_idx = node_idx - 1
            self._rebalance_three_nodes(parent, left_idx)
            return

        # Pai tem apenas 2 filhos (ocorre na raiz ou em nós internos com ordem 3)
        left = parent.children[0]
        right = parent.children[1]
        left.keys.append(parent.keys.pop(0))
        left.keys.extend(right.keys)
        if not left.leaf:
            for child in right.children:
                child.parent = left
            left.children.extend(right.children)
        parent.children.pop(1)

        if parent is self.root:
            left.parent = None
            self.root = left
            self._record_event("merge_root", keys=list(left.keys))
        else:
            self._record_event("merge", keys=list(left.keys))
            if len(parent.keys) < self.min_keys:
                self._handle_underflow(parent)

    def _borrow_from_left(
        self,
        node: BStarTreeNode,
        left_sibling: BStarTreeNode,
        parent: BStarTreeNode,
        node_idx: int,
    ) -> None:
        node.keys.insert(0, parent.keys[node_idx - 1])
        parent.keys[node_idx - 1] = left_sibling.keys.pop()
        if not node.leaf:
            moved = left_sibling.children.pop()
            moved.parent = node
            node.children.insert(0, moved)
        self._record_event("borrow_left", node_keys=list(node.keys))

    def _borrow_from_right(
        self,
        node: BStarTreeNode,
        right_sibling: BStarTreeNode,
        parent: BStarTreeNode,
        node_idx: int,
    ) -> None:
        node.keys.append(parent.keys[node_idx])
        parent.keys[node_idx] = right_sibling.keys.pop(0)
        if not node.leaf:
            moved = right_sibling.children.pop(0)
            moved.parent = node
            node.children.append(moved)
        self._record_event("borrow_right", node_keys=list(node.keys))

    def _rebalance_three_nodes(self, parent: BStarTreeNode, left_idx: int) -> None:
        n1 = parent.children[left_idx]
        n2 = parent.children[left_idx + 1]
        n3 = parent.children[left_idx + 2]

        combined_keys = (
            n1.keys
            + [parent.keys[left_idx]]
            + n2.keys
            + [parent.keys[left_idx + 1]]
            + n3.keys
        )

        # Se não cabe em 2 nós (sem exceder max_keys), redistribui igualmente entre os 3 nós
        if len(combined_keys) > 2 * self.max_keys + 1:
            remaining = len(combined_keys) - 2
            s1 = remaining // 3
            s2 = (remaining - s1) // 2

            sep1 = combined_keys[s1]
            sep2 = combined_keys[s1 + 1 + s2]

            n1.keys = combined_keys[:s1]
            n2.keys = combined_keys[s1 + 1 : s1 + 1 + s2]
            n3.keys = combined_keys[s1 + 1 + s2 + 1 :]

            if not n1.leaf:
                combined_children = n1.children + n2.children + n3.children
                n1.children = combined_children[: s1 + 1]
                n2.children = combined_children[s1 + 1 : s1 + 1 + s2 + 1]
                n3.children = combined_children[s1 + 1 + s2 + 1 :]
                for child in n1.children:
                    child.parent = n1
                for child in n2.children:
                    child.parent = n2
                for child in n3.children:
                    child.parent = n3

            parent.keys[left_idx] = sep1
            parent.keys[left_idx + 1] = sep2
            self._record_event(
                "redistribute_3",
                separators=[sep1, sep2],
                nodes=[list(n1.keys), list(n2.keys), list(n3.keys)],
            )
            return

        # Caso contrário, faz merge 3-para-2 preservando ocupação ~2/3
        mid = len(combined_keys) // 2

        n1.keys = combined_keys[:mid]
        new_sep = combined_keys[mid]
        n3.keys = combined_keys[mid + 1 :]

        if not n1.leaf:
            combined_children = n1.children + n2.children + n3.children
            n1.children = combined_children[: mid + 1]
            n3.children = combined_children[mid + 1 :]
            for child in n1.children:
                child.parent = n1
            for child in n3.children:
                child.parent = n3

        parent.keys[left_idx : left_idx + 2] = [new_sep]
        parent.children.pop(left_idx + 1)
        self._record_event(
            "merge_3_to_2",
            separator=new_sep,
            left_keys=list(n1.keys),
            right_keys=list(n3.keys),
        )

        if parent is not self.root and len(parent.keys) < self.min_keys:
            self._handle_underflow(parent)

    def get_metrics(self) -> Dict[str, Any]:
        """Retorna métricas estruturais da árvore (altura, nós, chaves e taxa de ocupação)."""
        node_count = 0
        leaf_count = 0
        total_keys = 0
        total_capacity = 0
        height = 0

        def walk(node: BStarTreeNode, depth: int) -> None:
            nonlocal node_count, leaf_count, total_keys, total_capacity, height
            node_count += 1
            total_keys += len(node.keys)
            capacity = self.max_root_keys if node is self.root else self.max_keys
            total_capacity += capacity
            if depth > height:
                height = depth
            if node.leaf:
                leaf_count += 1
            else:
                for child in node.children:
                    walk(child, depth + 1)

        walk(self.root, 1)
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

    def display(self, node: Optional[BStarTreeNode] = None, level: int = 0) -> None:
        """Exibe a árvore no console."""
        if node is None:
            node = self.root
        print(f"Nível {level}: {node.keys}")
        if not node.leaf:
            for child in node.children:
                self.display(child, level + 1)

    def __str__(self) -> str:
        return self._str_helper(self.root, 0)

    def _str_helper(self, node: BStarTreeNode, level: int) -> str:
        result = "  " * level + f"Nível {level}: {node.keys}\n"
        if not node.leaf:
            for child in node.children:
                result += self._str_helper(child, level + 1)
        return result
