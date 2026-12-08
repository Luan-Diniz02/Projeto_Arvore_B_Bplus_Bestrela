"""Aplicação web Flask para visualização, manipulação e benchmark de Árvores B, B+ e B*."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from flask import Flask, jsonify, render_template, request

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.append(str(PROJECT_ROOT))

from backend import (  # noqa: E402  # pylint: disable=wrong-import-position
    BPlusTree,
    BPlusTreeNode,
    BStarTree,
    BTree,
    run_benchmark,
)


def _serialize_node(node: Any) -> Dict[str, Any]:
    data: Dict[str, Any] = {
        "keys": list(node.keys),
        "leaf": node.leaf,
    }
    if isinstance(node, BPlusTreeNode) and node.leaf and node.next:
        data["next_keys"] = list(node.next.keys)
    if not node.leaf:
        data["children"] = [_serialize_node(child) for child in node.children]
    return data


def _collect_leaves_recursive(node: Any) -> List[List[int]]:
    if node.leaf:
        return [list(node.keys)] if node.keys else []
    leaves: List[List[int]] = []
    for child in node.children:
        leaves.extend(_collect_leaves_recursive(child))
    return leaves


def _collect_bplustree_leaves(tree: BPlusTree) -> List[List[int]]:
    leaves: List[List[int]] = []
    node = tree.root
    while node and not node.leaf:
        node = node.children[0]
    while node:
        if node.keys:
            leaves.append(list(node.keys))
        node = node.next
    return leaves


def _parse_json_object() -> Tuple[Optional[Dict[str, Any]], Optional[Tuple[Any, int]]]:
    """Faz parse seguro do corpo JSON garantindo que seja um objeto (dict)."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return None, (
            jsonify({"error": "Corpo da requisição deve ser um objeto JSON válido."}),
            400,
        )
    return payload, None


def _parse_int(raw: Any) -> Optional[int]:
    """Converte um valor para int rejeitando booleanos."""
    if isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return raw
    if isinstance(raw, str):
        try:
            return int(raw.strip())
        except ValueError:
            return None
    return None


@dataclass
class ManagedTree:
    """Wrapper de estado de uma árvore gerenciada pela aplicação web."""

    label: str
    type_key: str
    instance: Optional[Any] = None
    created: bool = False

    def reset(self, order: int) -> None:
        if self.type_key == "b":
            self.instance = BTree(order=order)
        elif self.type_key == "bplus":
            self.instance = BPlusTree(order=order)
        else:
            self.instance = BStarTree(order=order)
        self.created = True
        self.append_history(f"Criar {self.label} (ordem {order})")

    @property
    def order(self) -> Optional[int]:
        if not self.instance:
            return None
        return getattr(self.instance, "order", None)

    @property
    def history(self) -> List[str]:
        if not self.instance:
            return []
        return list(self.instance.get_history())

    def append_history(self, message: str) -> None:
        if not self.instance:
            return
        self.instance.history.append(message)


app = Flask(__name__)

TREES: Dict[str, ManagedTree] = {
    "b": ManagedTree(label="Árvore B", type_key="b"),
    "bplus": ManagedTree(label="Árvore B+", type_key="bplus"),
    "bstar": ManagedTree(label="Árvore B*", type_key="bstar"),
}


def _get_tree(tree_type: str) -> ManagedTree:
    key = tree_type.lower()
    if key not in TREES:
        raise ValueError("Tipo de árvore inválido. Use 'b', 'bplus' ou 'bstar'.")
    return TREES[key]


def _collect_leaves(tree: ManagedTree) -> List[List[int]]:
    if tree.type_key == "bplus":
        return _collect_bplustree_leaves(tree.instance)
    return _collect_leaves_recursive(tree.instance.root)


@app.route("/")
def index() -> str:
    return render_template("index.html")


@app.route("/api/trees/status")
def get_all_status():
    """Retorna o estado atual das três árvores gerenciadas."""
    status: Dict[str, Any] = {}
    for key, managed in TREES.items():
        status[key] = {
            "label": managed.label,
            "created": managed.created and managed.instance is not None,
            "order": managed.order,
            "metrics": managed.instance.get_metrics() if managed.instance else None,
        }
    return jsonify(status)


@app.route("/api/tree/create", methods=["POST"])
def create_tree():
    payload, err = _parse_json_object()
    if err:
        return err

    raw_type = payload.get("tree_type", "b")
    if not isinstance(raw_type, str):
        return jsonify({"error": "O campo 'tree_type' deve ser uma string."}), 400
    tree_type = raw_type.lower()

    order = _parse_int(payload.get("order", 3))
    if order is None or order < 3 or order > 32:
        return (
            jsonify({"error": "A ordem deve ser um inteiro entre 3 e 32."}),
            400,
        )

    try:
        tree = _get_tree(tree_type)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    tree.reset(order)
    return jsonify(
        {
            "success": True,
            "message": f"{tree.label} criada com sucesso (ordem {order}).",
            "tree_type": tree.type_key,
            "order": order,
            "metrics": tree.instance.get_metrics(),
        }
    )


@app.route("/api/tree/<tree_type>/insert", methods=["POST"])
def insert_value(tree_type: str):
    payload, err = _parse_json_object()
    if err:
        return err

    value = _parse_int(payload.get("value"))
    if value is None:
        return jsonify({"error": "Informe um valor inteiro válido para inserir."}), 400

    try:
        tree = _get_tree(tree_type)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    if not tree.instance:
        return jsonify({"error": "Crie a árvore antes de inserir valores."}), 400

    inserted = tree.instance.insert(value)
    if not inserted:
        return (
            jsonify(
                {
                    "success": False,
                    "error": f"Valor {value} já existe na {tree.label}.",
                    "trace": tree.instance.last_trace,
                }
            ),
            409,
        )

    return jsonify(
        {
            "success": True,
            "message": f"Valor {value} inserido na {tree.label}.",
            "trace": tree.instance.last_trace,
            "metrics": tree.instance.get_metrics(),
        }
    )


@app.route("/api/tree/<tree_type>/bulk-insert", methods=["POST"])
def bulk_insert(tree_type: str):
    payload, err = _parse_json_object()
    if err:
        return err

    raw_values = payload.get("values")
    if not isinstance(raw_values, list) or not raw_values:
        return (
            jsonify({"error": "Informe uma lista não vazia de inteiros em 'values'."}),
            400,
        )
    if len(raw_values) > 1000:
        return jsonify({"error": "O limite por lote é de 1000 valores."}), 400

    parsed_values: List[int] = []
    for item in raw_values:
        val = _parse_int(item)
        if val is None:
            return (
                jsonify({"error": f"Valor inválido encontrado no lote: {item!r}."}),
                400,
            )
        parsed_values.append(val)

    try:
        tree = _get_tree(tree_type)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    if not tree.instance:
        return jsonify({"error": "Crie a árvore antes de inserir valores."}), 400

    report = tree.instance.insert_many(parsed_values)
    return jsonify(
        {
            "success": True,
            "inserted": report["inserted"],
            "duplicates": report["duplicates"],
            "message": (
                f"{len(report['inserted'])} valor(es) inserido(s)"
                + (
                    f" ({len(report['duplicates'])} duplicado(s) ignorado(s))"
                    if report["duplicates"]
                    else ""
                )
                + "."
            ),
            "metrics": tree.instance.get_metrics(),
        }
    )


@app.route("/api/tree/<tree_type>/search/<int(signed=True):value>")
def search_value(tree_type: str, value: int):
    try:
        tree = _get_tree(tree_type)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    if not tree.instance:
        return jsonify({"error": "Crie a árvore antes de realizar buscas."}), 400

    found = tree.instance.search(value)
    tree.append_history(
        f"Buscar: {value} -> {'Encontrado' if found else 'Não encontrado'}"
    )
    return jsonify(
        {
            "value": value,
            "found": found,
            "trace": tree.instance.last_trace,
        }
    )


@app.route("/api/tree/<tree_type>/range")
def range_search(tree_type: str):
    start = _parse_int(request.args.get("start"))
    end = _parse_int(request.args.get("end"))
    if start is None or end is None:
        return (
            jsonify(
                {"error": "Informe os parâmetros inteiros 'start' e 'end' na URL."}
            ),
            400,
        )
    if start > end:
        return (
            jsonify({"error": "O parâmetro 'start' deve ser menor ou igual a 'end'."}),
            400,
        )

    try:
        tree = _get_tree(tree_type)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    if not tree.instance:
        return jsonify({"error": "Crie a árvore antes de realizar buscas."}), 400

    results = tree.instance.range_search(start, end)
    tree.append_history(
        f"Intervalo [{start}, {end}] -> {len(results)} resultado(s)"
    )
    return jsonify(
        {
            "start": start,
            "end": end,
            "results": results,
            "count": len(results),
            "trace": tree.instance.last_trace,
        }
    )


@app.route("/api/tree/<tree_type>/value/<int(signed=True):value>", methods=["DELETE"])
def delete_value(tree_type: str, value: int):
    try:
        tree = _get_tree(tree_type)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    if not tree.instance:
        return jsonify({"error": "Crie a árvore antes de excluir valores."}), 400

    removed = tree.instance.delete(value)
    if not removed:
        return (
            jsonify(
                {
                    "error": f"Valor {value} não encontrado na {tree.label}.",
                    "trace": tree.instance.last_trace,
                }
            ),
            404,
        )

    return jsonify(
        {
            "success": True,
            "message": f"Valor {value} removido da {tree.label}.",
            "trace": tree.instance.last_trace,
            "metrics": tree.instance.get_metrics(),
        }
    )


@app.route("/api/tree/<tree_type>")
def get_tree(tree_type: str):
    try:
        tree = _get_tree(tree_type)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    if not tree.instance:
        return jsonify({"error": "Crie a árvore antes de visualizar a estrutura."}), 400

    return jsonify(
        {
            "label": tree.label,
            "type_key": tree.type_key,
            "order": tree.instance.order,
            "string_representation": str(tree.instance),
            "serialized": _serialize_node(tree.instance.root),
            "leaves": _collect_leaves(tree),
            "metrics": tree.instance.get_metrics(),
        }
    )


@app.route("/api/tree/<tree_type>/leaves")
def get_leaves(tree_type: str):
    try:
        tree = _get_tree(tree_type)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    if not tree.instance:
        return jsonify({"error": "Crie a árvore antes de visualizar as folhas."}), 400

    return jsonify({"leaves": _collect_leaves(tree)})


@app.route("/api/tree/<tree_type>/history")
def get_history(tree_type: str):
    try:
        tree = _get_tree(tree_type)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    if not tree.instance:
        return jsonify({"error": "Crie a árvore antes de consultar o histórico."}), 400

    return jsonify({"history": tree.history})


@app.route("/api/tree/<tree_type>/history", methods=["DELETE"])
def clear_history(tree_type: str):
    try:
        tree = _get_tree(tree_type)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    if not tree.instance:
        return jsonify({"error": "Crie a árvore antes de limpar o histórico."}), 400

    tree.instance.clear_history()
    return jsonify({"success": True, "message": "Histórico limpo com sucesso."})


@app.route("/api/tree/<tree_type>/export")
def export_tree(tree_type: str):
    try:
        tree = _get_tree(tree_type)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    if not tree.instance:
        return jsonify({"error": "Crie a árvore antes de exportar a estrutura."}), 400

    return jsonify(
        {
            "label": tree.label,
            "type_key": tree.type_key,
            "order": tree.instance.order,
            "metrics": tree.instance.get_metrics(),
            "serialized": _serialize_node(tree.instance.root),
            "history": tree.history,
        }
    )


@app.route("/api/benchmark", methods=["POST"])
def benchmark_endpoint():
    payload = request.get_json(silent=True)
    if payload is None:
        payload = {}
    if not isinstance(payload, dict):
        return (
            jsonify({"error": "Corpo da requisição deve ser um objeto JSON válido."}),
            400,
        )

    size = _parse_int(payload.get("size", 500))
    order = _parse_int(payload.get("order", 5))
    seed = _parse_int(payload.get("seed", 42))
    range_queries = _parse_int(payload.get("range_queries", 50))

    if size is None or order is None or seed is None or range_queries is None:
        return jsonify({"error": "Parâmetros de benchmark devem ser inteiros."}), 400

    try:
        report = run_benchmark(
            size=size, order=order, seed=seed, range_queries=range_queries
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    return jsonify(report)


if __name__ == "__main__":
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "0") == "1"
    app.run(host=host, port=port, debug=debug)
