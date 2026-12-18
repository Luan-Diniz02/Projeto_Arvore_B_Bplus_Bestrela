# Árvores B, B+ e B\*

![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Web-Flask-000000?logo=flask&logoColor=white)
![License: MIT](https://img.shields.io/badge/License-MIT-10B981)

![Demonstração do fluxo principal: visualizador SVG, busca por intervalo e benchmark](docs/images/demo.gif)

## Sobre o Projeto

Ambiente interativo e comparativo para estudo e inspeção prática das três principais estruturas de indexação balanceada em disco e memória — **Árvore B**, **Árvore B+** e **Árvore B\*** (B-Estrela). Voltado a estudantes e engenheiros de software, permite observar em tempo real como divisões, redistribuições, fusões e encadeamento de folhas afetam a altura, a taxa de ocupação e o tempo de resposta em consultas pontuais e por intervalo.

## Funcionalidades

* **Visualizador gráfico interativo:** renderização hierárquica em SVG com células por chave, arestas curvas, encadeamento visual entre folhas na Árvore B+, destaque de nós consultados e controles de zoom.
* **Manipulação completa:** criação com ordem configurável ($m \ge 3$), inserção unitária ou em lote, busca pontual, busca por intervalo fechado `[início, fim]` e remoção com rebalanceamento automático.
* **Inspeção em tempo real:** painel de métricas (altura, nós, folhas, chaves e ocupação média), rastreamento dos eventos de cada operação, histórico e exportação/cópia da estrutura em JSON.
* **Benchmark comparativo:** execução reprodutível (com semente configurável) comparando inserção, busca pontual, consulta por intervalo, altura e ocupação entre as três estruturas.
* **Interface Web e CLI:** alternância de tema Escuro/Claro persistido no navegador e cliente de linha de comando para uso interativo ou benchmark direto no terminal.

## Capturas de Tela

| Árvore B+ · Modo Escuro (Range Query `[6, 20]`) | Árvore B\* · Modo Claro (Ocupação 93,8%) |
|---|---|
| ![Visualizador B+ Dark](docs/images/visualizer_bplus_dark.png) | ![Visualizador B* Light](docs/images/visualizer_bstar_light.png) |

| Benchmark Comparativo (1.000 chaves · Ordem 5) | |
|---|---|
| ![Benchmark Comparativo Dark](docs/images/benchmark_dark.png) | Capturas e GIF gerados automaticamente a partir da aplicação real via [`scripts/capture_demo.py`](scripts/capture_demo.py). |

## Arquitetura e Destaques Técnicos

**Stack principal:** Python 3.10+ (núcleo algorítmico, CLI e testes com `unittest`), Flask (API REST e serving web), JavaScript/SVG puro (renderização sem frameworks pesados) e Playwright + Pillow (automação de evidências visuais).

* **Convenção unificada de ordem (Knuth, $m \ge 3$):** `BTree`, `BPlusTree` e `BStarTree` compartilham o mesmo limite de $m$ filhos e $m - 1$ chaves por nó, garantindo comparações equivalentes no benchmark.
* **Implementação fiel da Árvore B\*:** antes de dividir um nó cheio, tenta redistribuir chaves com irmãos adjacentes; quando o irmão também está cheio, executa **split 2-para-3** (e rebalanceamento/merge **3-para-2** na remoção), preservando ocupação mínima próxima de 2/3 fora da raiz.
* **Encadeamento real de folhas na B+:** buscas por intervalo descem apenas até o limite inferior e percorrem os ponteiros `next` sequencialmente, evitando revisitar nós internos.
* **Contratos explícitos e rastreabilidade:** `insert()` e `delete()` retornam `bool` (rejeitando duplicatas e ordens inválidas); cada operação popula `last_trace` (ex.: `visit`, `split`, `redistribute`, `split_2_to_3`, `leaf_scan`, `merge_3_to_2`) e `get_metrics()`.
* **Verificação de invariantes e fuzzing:** a suíte em `tests/` valida automaticamente profundidade uniforme das folhas, ordenação global, limites mínimo/máximo de chaves, integridade de ponteiros pai-filho e encadeamento da B+ em operações aleatórias, além de cobrir os contratos HTTP da API.

### Benchmark Medido

Resultados obtidos via `python cli/main.py --benchmark --size 1000 --order 5 --seed 42` (1.000 chaves embaralhadas, ordem $m=5$, 50 consultas por intervalo):

| Estrutura | Inserção (ms) | Busca Pontual (ms) | Range Query (ms) | Altura | Nós | Ocupação Média |
|---|---:|---:|---:|---:|---:|---:|
| **Árvore B** | 3.003 | 2.420 | 1.620 | 6 | 370 | 67.57% |
| **Árvore B+** | 2.773 | 2.260 | **0.848** | 6 | 470 | 71.49% |
| **Árvore B\*** | 3.642 | 1.991 | 1.197 | **5** | **298** | **83.89%** |

<details>
<summary>Endpoints da API REST (12 rotas)</summary>

| Método | Rota | Descrição |
|---|---|---|
| `GET` | `/api/trees/status` | Estado, ordem e métricas das árvores (`b`, `bplus`, `bstar`). |
| `POST` | `/api/tree/create` | Cria ou reseta uma árvore (`{"tree_type": "b\|bplus\|bstar", "order": 4}`). |
| `GET` | `/api/tree/<type>` | Estrutura serializada, representação textual, folhas e métricas. |
| `POST` | `/api/tree/<type>/insert` | Insere um inteiro (`{"value": 42}`); retorna `409` se duplicado. |
| `POST` | `/api/tree/<type>/bulk-insert` | Insere lote de até 1.000 inteiros (`{"values": [10, 20, 5]}`). |
| `GET` | `/api/tree/<type>/search/<value>` | Busca um inteiro (inclui negativos) e retorna o `trace`. |
| `GET` | `/api/tree/<type>/range?start=A&end=B` | Consulta por intervalo fechado `[A, B]` com resultados e `trace`. |
| `DELETE` | `/api/tree/<type>/value/<value>` | Remove um inteiro (inclui negativos); retorna `404` se inexistente. |
| `GET` | `/api/tree/<type>/leaves` | Lista as chaves das folhas em ordem. |
| `GET` / `DELETE` | `/api/tree/<type>/history` | Consulta ou limpa o histórico de operações. |
| `GET` | `/api/tree/<type>/export` | Exporta estrutura completa, métricas e histórico em JSON. |
| `POST` | `/api/benchmark` | Executa benchmark comparativo (`size`, `order`, `range_queries`, `seed`). |

</details>

## Como Executar

**Pré-requisito:** Python 3.10+

```bash
pip install -r requirements.txt
```

**Aplicação Web** (acessível em `http://127.0.0.1:5000/`):
```bash
python frontend/web_app/arvore_web.py
```
> Variáveis de ambiente opcionais: `HOST` (`127.0.0.1`), `PORT` (`5000`) e `FLASK_DEBUG=1`.

**Linha de Comando (CLI):**
```bash
# Modo interativo
python cli/main.py

# Benchmark comparativo direto no terminal
python cli/main.py --benchmark --size 1000 --order 5 --seed 42
```

**Testes Automatizados:**
```bash
python -m unittest discover -s tests -p "test_*.py" -v
```

## Licença

Distribuído sob a licença **MIT**. Veja [`LICENSE`](LICENSE).
