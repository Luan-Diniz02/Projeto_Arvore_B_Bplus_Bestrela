"""Interface de linha de comando para manipular e comparar Árvores B, B+ e B*."""

from __future__ import annotations

import argparse
import os
import sys
from typing import Callable, Optional

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
if PROJECT_ROOT not in sys.path:
    sys.path.append(PROJECT_ROOT)

from backend import (  # noqa: E402  # pylint: disable=wrong-import-position
    BPlusTree,
    BStarTree,
    BTree,
    run_benchmark,
)


def print_menu() -> None:
    print("\n" + "=" * 56)
    print("SISTEMA DE ÁRVORES B, B+ E B*")
    print("=" * 56)
    print("1. Árvore B")
    print("2. Árvore B+")
    print("3. Árvore B* (B-Estrela)")
    print("4. Executar Benchmark Comparativo (B vs B+ vs B*)")
    print("0. Sair")
    print("=" * 56)


def print_tree_menu(tree_type: str) -> None:
    print(f"\n{'=' * 56}")
    print(f"OPERAÇÕES DA ÁRVORE {tree_type}")
    print("=" * 56)
    print("1. Criar / Resetar Árvore")
    print("2. Inserir Valor")
    print("3. Inserir Lote (ex.: 10, 20, 5, 6)")
    print("4. Buscar Valor")
    print("5. Busca por Intervalo [início, fim]")
    print("6. Excluir Valor")
    print("7. Exibir Árvore e Métricas")
    print("8. Histórico de Operações")
    print("9. Limpar Histórico")
    print("0. Voltar")
    print("=" * 56)


def _create_tree(tree_cls, label: str):
    try:
        raw = input("Digite a ordem da árvore (mínimo 3, padrão 3): ").strip() or "3"
        order = int(raw)
        tree = tree_cls(order=order)
        print(f"✓ {label} criada com sucesso! (Ordem: {order})")
        return tree
    except ValueError as exc:
        print(f"✗ Erro: {exc}. Criando com ordem padrão 3.")
        return tree_cls(order=3)


def inserir_valor(tree) -> None:
    try:
        value = int(input("Digite o valor inteiro a ser inserido: ").strip())
        if tree.insert(value):
            print(f"✓ Valor {value} inserido com sucesso!")
        else:
            print(f"! Valor {value} já existe na árvore (duplicado ignorado).")
    except ValueError:
        print("✗ Erro: por favor, digite um número inteiro válido.")


def inserir_lote(tree) -> None:
    raw = input("Digite os inteiros separados por vírgula ou espaço: ").strip()
    if not raw:
        print("✗ Nenhum valor informado.")
        return
    tokens = raw.replace(",", " ").split()
    try:
        values = [int(tok) for tok in tokens]
    except ValueError:
        print("✗ Erro: todos os itens devem ser números inteiros.")
        return

    report = tree.insert_many(values)
    print(
        f"✓ {len(report['inserted'])} inserido(s), "
        f"{len(report['duplicates'])} duplicado(s) ignorado(s)."
    )


def buscar_valor(tree) -> None:
    try:
        value = int(input("Digite o valor a ser buscado: ").strip())
        if tree.search(value):
            print(f"✓ Valor {value} encontrado na árvore!")
        else:
            print(f"✗ Valor {value} não encontrado na árvore.")
    except ValueError:
        print("✗ Erro: por favor, digite um número inteiro válido.")


def buscar_intervalo(tree) -> None:
    try:
        start = int(input("Início do intervalo: ").strip())
        end = int(input("Fim do intervalo: ").strip())
        if start > end:
            print("✗ Erro: o início deve ser menor ou igual ao fim.")
            return
        results = tree.range_search(start, end)
        print(f"✓ {len(results)} chave(s) em [{start}, {end}]: {results}")
    except ValueError:
        print("✗ Erro: informe números inteiros válidos.")


def excluir_valor(tree) -> None:
    try:
        value = int(input("Digite o valor a ser excluído: ").strip())
        if tree.delete(value):
            print(f"✓ Valor {value} excluído com sucesso!")
        else:
            print(f"✗ Valor {value} não encontrado na árvore.")
    except ValueError:
        print("✗ Erro: por favor, digite um número inteiro válido.")


def exibir_arvore(tree, tree_type: str) -> None:
    metrics = tree.get_metrics()
    print(f"\n{'=' * 56}")
    print(f"ESTRUTURA DA ÁRVORE {tree_type} (Ordem {metrics['order']})")
    print("=" * 56)
    print(tree)
    print(
        f"Métricas -> Altura: {metrics['height']} | Nós: {metrics['node_count']} "
        f"| Folhas: {metrics['leaf_count']} | Chaves: {metrics['key_count']} "
        f"| Ocupação: {metrics['fill_factor'] * 100:.1f}%"
    )
    if isinstance(tree, BPlusTree):
        print("\nLista encadeada de folhas:")
        tree.display_leaves()


def exibir_historico(tree) -> None:
    history = tree.get_history()
    print(f"\n{'=' * 56}")
    print("HISTÓRICO DE OPERAÇÕES")
    print("=" * 56)
    if history:
        for index, operation in enumerate(history, 1):
            print(f"{index}. {operation}")
    else:
        print("Nenhuma operação registrada.")
    print("=" * 56)


def print_benchmark_table(size: int = 500, order: int = 5, seed: int = 42) -> None:
    report = run_benchmark(size=size, order=order, seed=seed)
    cfg = report["config"]
    print(
        f"\nBenchmark Comparativo — {cfg['size']} chaves | Ordem {cfg['order']} "
        f"| {cfg['range_queries']} range queries (seed={cfg['seed']})"
    )
    print("-" * 86)
    print(
        f"{'Estrutura':<14} {'Insert(ms)':>10} {'Search(ms)':>10} {'Range(ms)':>10} "
        f"{'Altura':>7} {'Nós':>6} {'Ocupação':>10}"
    )
    print("-" * 86)
    for row in report["results"]:
        print(
            f"{row['label']:<14} {row['insert_ms']:>10.3f} {row['search_ms']:>10.3f} "
            f"{row['range_search_ms']:>10.3f} {row['height']:>7d} "
            f"{row['node_count']:>6d} {row['fill_factor_pct']:>9.2f}%"
        )
    print("-" * 86)


def menu_arvore(tree_type: str, create_func: Callable) -> None:
    tree = None
    while True:
        print_tree_menu(tree_type)
        try:
            choice = input("Escolha uma opção: ").strip()
            if choice == "0":
                break
            if choice == "1":
                tree = create_func()
            elif tree is None:
                print("✗ Erro: crie uma árvore primeiro (opção 1).")
            elif choice == "2":
                inserir_valor(tree)
            elif choice == "3":
                inserir_lote(tree)
            elif choice == "4":
                buscar_valor(tree)
            elif choice == "5":
                buscar_intervalo(tree)
            elif choice == "6":
                excluir_valor(tree)
            elif choice == "7":
                exibir_arvore(tree, tree_type)
            elif choice == "8":
                exibir_historico(tree)
            elif choice == "9":
                tree.clear_history()
                print("✓ Histórico limpo com sucesso!")
            else:
                print("✗ Opção inválida. Tente novamente.")
        except KeyboardInterrupt:
            print("\n\nOperação interrompida pelo usuário.")
            break


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="CLI para manipulação e benchmark de Árvores B, B+ e B*."
    )
    parser.add_argument(
        "--benchmark",
        action="store_true",
        help="Executa o benchmark comparativo diretamente e encerra.",
    )
    parser.add_argument(
        "--size",
        type=int,
        default=500,
        help="Quantidade de chaves no benchmark (padrão: 500).",
    )
    parser.add_argument(
        "--order",
        type=int,
        default=5,
        help="Ordem m das árvores no benchmark (padrão: 5).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Semente aleatória para reprodutibilidade (padrão: 42).",
    )
    return parser.parse_args(argv)


def main(argv: Optional[list[str]] = None) -> None:
    args = parse_args(argv)
    if args.benchmark:
        print_benchmark_table(size=args.size, order=args.order, seed=args.seed)
        return

    print("Bem-vindo ao Sistema de Árvores B, B+ e B*!")
    while True:
        print_menu()
        try:
            choice = input("Escolha uma opção: ").strip()
            if choice == "0":
                print("Encerrando o programa. Até logo!")
                break
            if choice == "1":
                menu_arvore("B", lambda: _create_tree(BTree, "Árvore B"))
            elif choice == "2":
                menu_arvore("B+", lambda: _create_tree(BPlusTree, "Árvore B+"))
            elif choice == "3":
                menu_arvore("B*", lambda: _create_tree(BStarTree, "Árvore B*"))
            elif choice == "4":
                print_benchmark_table()
            else:
                print("✗ Opção inválida. Tente novamente.")
        except KeyboardInterrupt:
            print("\n\nPrograma interrompido pelo usuário. Até logo!")
            break


if __name__ == "__main__":
    main()
