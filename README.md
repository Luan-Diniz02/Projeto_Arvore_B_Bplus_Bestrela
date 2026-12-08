# Árvores B, B+ e B\* — Implementação, Visualizador SVG e Benchmark Comparativo

Implementação completa em Python das três estruturas clássicas de indexação balanceada — **Árvore B**, **Árvore B+** e **Árvore B\*** (B-Estrela) — acompanhada de um **visualizador web interativo em SVG**, **rastreamento de eventos estruturais**, **motor de benchmark comparativo**, **CLI** e **suíte automatizada de testes com validação de invariantes**.

---

## Demonstração Visual

![Demonstração do fluxo principal: visualizador SVG, busca por intervalo e benchmark](docs/images/demo.gif)

| Visualizador B+ (Modo Escuro · Range Query `[6, 20]`) | Visualizador B\* (Modo Claro · Ocupação 93,8%) |
|---|---|
| ![Visualizador B+ Dark](docs/images/visualizer_bplus_dark.png) | ![Visualizador B* Light](docs/images/visualizer_bstar_light.png) |

### Benchmark Comparativo (B vs B+ vs B\*)
![Benchmark Comparativo Dark](docs/images/benchmark_dark.png)

> As capturas e o GIF acima são gerados automaticamente a partir da aplicação real usando [`scripts/capture_demo.py`](scripts/capture_demo.py) (Playwright + Pillow).

---

## Decisões Técnicas e Arquitetura

* **Convenção unificada de ordem (Knuth, $m \ge 3$):** todas as três árvores usam o mesmo parâmetro `order = m` (máximo de $m$ filhos e $m - 1$ chaves por nó), garantindo comparação justa no benchmark:
  * **Árvore B (`BTree`):** mínimo de $\lceil m / 2 \rceil - 1$ chaves por nó não-raiz; chaves distribuídas entre nós internos e folhas.
  * **Árvore B+ (`BPlusTree`):** dados apenas nas folhas encadeadas (`next`), nós internos exclusivamente de roteamento; buscas por intervalo percorrem folhas sequencialmente sem subir pela árvore.
  * **Árvore B\* (`BStarTree`):** redistribuição com irmão adjacente antes de dividir e **split 2-para-3** (e rebalanceamento/merge **3-para-2** na remoção), elevando a ocupação mínima fora da raiz para $\lceil (2m - 1) / 3 \rceil - 1$ (~2/3).
* **Política explícita de duplicatas e validação:** `insert()` retorna `bool` (`False` para duplicatas), `delete()` retorna `bool` (`False` para chave inexistente) e os construtores rejeitam ordens `< 3` ou tipos inválidos.
* **Rastreamento de operações (`last_trace`) e métricas (`get_metrics`):** cada operação registra eventos estruturais (`visit`, `split`, `redistribute`, `split_2_to_3`, `leaf_scan`, `borrow_left`, `borrow_right`, `merge`, `merge_3_to_2`) e métricas em tempo real (altura, nós, folhas, chaves e fator médio de ocupação).

### Resultados Reais do Benchmark

Executado via `python cli/main.py --benchmark --size 1000 --order 5 --seed 42` (1.000 chaves embaralhadas, ordem $m=5$, 50 consultas por intervalo):

| Estrutura | Inserção (ms) | Busca Pontual (ms) | Range Query (ms) | Altura | Nós | Ocupação Média |
|---|---:|---:|---:|---:|---:|---:|
| **Árvore B** | 3.003 | 2.420 | 1.620 | 6 | 370 | 67.57% |
| **Árvore B+** | 2.773 | 2.260 | **0.848** | 6 | 470 | 71.49% |
| **Árvore B\*** | 3.642 | 1.991 | 1.197 | **5** | **298** | **83.89%** |

*Os dados confirmam na prática o trade-off clássico: a **B+** lidera em consultas por intervalo graças ao encadeamento de folhas, enquanto a **B\*** reduz altura e quantidade de nós com a maior taxa de ocupação.*

---

## Estrutura do Repositório

```text
.
├── backend/
│   ├── __init__.py          # Exports públicos do núcleo
│   ├── btree.py             # Árvore B (inserção, remoção, busca, range, trace, métricas)
│   ├── bplustree.py         # Árvore B+ com folhas encadeadas e range scan sequencial
│   ├── bstartree.py         # Árvore B* com redistribuição e split 2-para-3 / merge 3-para-2
│   └── benchmark.py         # Motor de benchmark comparativo reprodutível
├── cli/
│   └── main.py              # CLI interativa e flag --benchmark
├── frontend/
│   └── web_app/
│       ├── arvore_web.py    # API REST Flask + serving do visualizador
│       ├── templates/
│       │   └── index.html   # Interface semântica (Dark/Light, SVG, Benchmark)
│       └── static/
│           ├── css/styles.css
│           └── js/app.js
├── tests/
│   ├── test_trees.py        # Testes unitários, fuzzing e validação de invariantes (B, B+, B*)
│   └── test_api.py          # Testes de integração dos endpoints Flask e status HTTP
├── scripts/
│   └── capture_demo.py      # Automação Playwright + Pillow para gerar prints e GIF
├── docs/images/             # Provas visuais geradas automaticamente
├── pyproject.toml
├── requirements.txt
└── LICENSE
```

---

## Instalação e Execução

### Pré-requisitos
* Python 3.10+

### 1. Instalar dependências

```bash
pip install -r requirements.txt
```

### 2. Executar a Aplicação Web (Visualizador SVG + Benchmark)

```bash
python frontend/web_app/arvore_web.py
```

Acesse `http://127.0.0.1:5000/` no navegador.  
Variáveis de ambiente opcionais: `HOST` (padrão `127.0.0.1`), `PORT` (padrão `5000`) e `FLASK_DEBUG=1`.

### 3. Executar via Linha de Comando (CLI)

Modo interativo:
```bash
python cli/main.py
```

Benchmark comparativo direto no terminal:
```bash
python cli/main.py --benchmark --size 1000 --order 5 --seed 42
```

### 4. Executar a Suíte de Testes Automatizados

```bash
python -m unittest discover -s tests -p "test_*.py" -v
```

---

## Endpoints da API REST

| Método | Rota | Descrição |
|---|---|---|
| `GET` | `/api/trees/status` | Retorna estado, ordem e métricas das 3 árvores (`b`, `bplus`, `bstar`). |
| `POST` | `/api/tree/create` | Cria ou reseta uma árvore (`{"tree_type": "b\|bplus\|bstar", "order": 4}`). |
| `GET` | `/api/tree/<type>` | Retorna estrutura serializada, representação textual, folhas e métricas. |
| `POST` | `/api/tree/<type>/insert` | Insere um inteiro (`{"value": 42}`); retorna `409` se duplicado. |
| `POST` | `/api/tree/<type>/bulk-insert` | Insere um lote de até 1.000 inteiros (`{"values": [10, 20, 5]}`). |
| `GET` | `/api/tree/<type>/search/<value>` | Busca um inteiro (inclui negativos) e retorna o `trace` do caminho. |
| `GET` | `/api/tree/<type>/range?start=A&end=B` | Executa busca por intervalo fechado `[A, B]` e retorna resultados + `trace`. |
| `DELETE` | `/api/tree/<type>/value/<value>` | Remove um inteiro (inclui negativos); retorna `404` se inexistente. |
| `GET` | `/api/tree/<type>/leaves` | Lista as chaves armazenadas nas folhas em ordem. |
| `GET` / `DELETE` | `/api/tree/<type>/history` | Consulta ou limpa o histórico de operações da árvore. |
| `GET` | `/api/tree/<type>/export` | Exporta estrutura completa, métricas e histórico em JSON. |
| `POST` | `/api/benchmark` | Executa benchmark comparativo (`size`, `order`, `range_queries`, `seed`). |

---

## Complexidade Assintótica

| Operação | Árvore B | Árvore B+ | Árvore B\* |
|---|---|---|---|
| Busca pontual | $O(\log n)$ | $O(\log n)$ | $O(\log n)$ |
| Busca por intervalo ($k$ itens) | $O(\log n + k)$ | $O(\log n + k)$ (folhas encadeadas) | $O(\log n + k)$ |
| Inserção | $O(\log n)$ | $O(\log n)$ | $O(\log n)$ |
| Exclusão | $O(\log n)$ | $O(\log n)$ | $O(\log n)$ |
| Espaço | $O(n)$ | $O(n)$ | $O(n)$ (ocupação mínima ~2/3) |

---

## Licença

Distribuído sob a licença **MIT**. Consulte o arquivo [`LICENSE`](LICENSE) para mais detalhes.
