(() => {
    const API_BASE = '/api/tree';
    const PRESET_VALUES = [10, 20, 5, 6, 12, 30, 7, 17, 25, 3, 15, 22, 28, 35, 1];
    const TREE_LABELS = { b: 'Árvore B', bplus: 'Árvore B+', bstar: 'Árvore B*' };

    let currentTree = 'b';
    let zoomLevel = 1;
    let lastTrace = [];
    let highlightKeys = new Set();

    const treeState = {
        b: { created: false, order: null },
        bplus: { created: false, order: null },
        bstar: { created: false, order: null },
    };

    // DOM refs
    const treeSvg = document.getElementById('treeSvg');
    const emptyState = document.getElementById('emptyState');
    const legendLink = document.getElementById('legendLink');
    const zoomLabel = document.getElementById('zoomLabel');
    const orderInput = document.getElementById('orderInput');
    const insertInput = document.getElementById('insertInput');
    const keyInput = document.getElementById('keyInput');
    const rangeStart = document.getElementById('rangeStart');
    const rangeEnd = document.getElementById('rangeEnd');

    // Theme persistence (dark mode default)
    function applyTheme(theme) {
        document.documentElement.setAttribute('data-theme', theme);
        localStorage.setItem('btree-theme', theme);
        const icon = document.getElementById('themeIcon');
        const label = document.getElementById('themeLabel');
        if (theme === 'dark') {
            icon.textContent = '☀️';
            label.textContent = 'Claro';
        } else {
            icon.textContent = '🌙';
            label.textContent = 'Escuro';
        }
    }

    const savedTheme = localStorage.getItem('btree-theme') || 'dark';
    applyTheme(savedTheme);

    document.getElementById('themeToggle').addEventListener('click', () => {
        const current = document.documentElement.getAttribute('data-theme');
        applyTheme(current === 'dark' ? 'light' : 'dark');
    });

    // View tabs (Visualizer vs Benchmark)
    document.querySelectorAll('.tab-btn').forEach((btn) => {
        btn.addEventListener('click', () => {
            const view = btn.dataset.view;
            document.querySelectorAll('.tab-btn').forEach((b) => {
                b.classList.toggle('active', b === btn);
                b.setAttribute('aria-selected', String(b === btn));
            });
            document.getElementById('viewVisualizer').classList.toggle('hidden', view !== 'visualizer');
            document.getElementById('viewBenchmark').classList.toggle('hidden', view !== 'benchmark');
        });
    });

    // Inspector tabs
    document.querySelectorAll('.inspector-tab').forEach((tab) => {
        tab.addEventListener('click', () => {
            const panel = tab.dataset.panel;
            document.querySelectorAll('.inspector-tab').forEach((t) => t.classList.toggle('active', t === tab));
            document.getElementById('panelTrace').classList.toggle('hidden', panel !== 'trace');
            document.getElementById('panelLeaves').classList.toggle('hidden', panel !== 'leaves');
            document.getElementById('panelHistory').classList.toggle('hidden', panel !== 'history');
        });
    });

    // Tree type selector
    document.querySelectorAll('.tree-pill').forEach((pill) => {
        pill.addEventListener('click', async () => {
            currentTree = pill.dataset.tree;
            highlightKeys = new Set();
            lastTrace = [];
            document.querySelectorAll('.tree-pill').forEach((p) => p.classList.toggle('active', p === pill));
            legendLink.classList.toggle('hidden', currentTree !== 'bplus');
            if (treeState[currentTree].created) {
                await refreshTreeView();
            } else {
                renderEmpty();
                renderMetrics(null);
                renderTrace([]);
                renderLeaves([]);
                renderHistory([]);
            }
        });
    });

    // Toast notifications
    function showToast(message, type = 'info') {
        const container = document.getElementById('toastContainer');
        const el = document.createElement('div');
        el.className = `toast toast-${type}`;
        el.textContent = message;
        container.appendChild(el);
        setTimeout(() => el.remove(), 3600);
    }

    async function apiRequest(url, options = {}) {
        const response = await fetch(url, options);
        const data = await response.json();
        if (!response.ok) {
            throw new Error(data.error || `Erro HTTP ${response.status}`);
        }
        return data;
    }

    function renderMetrics(metrics) {
        const label = TREE_LABELS[currentTree];
        if (!metrics) {
            document.getElementById('metricTree').textContent = `${label} · m=—`;
            document.getElementById('metricHeight').textContent = '—';
            document.getElementById('metricNodes').textContent = '—';
            document.getElementById('metricKeys').textContent = '—';
            document.getElementById('metricFill').textContent = '—';
            return;
        }
        document.getElementById('metricTree').textContent = `${label} · m=${metrics.order}`;
        document.getElementById('metricHeight').textContent = String(metrics.height);
        document.getElementById('metricNodes').textContent = `${metrics.node_count} / ${metrics.leaf_count}`;
        document.getElementById('metricKeys').textContent = String(metrics.key_count);
        document.getElementById('metricFill').textContent = `${(metrics.fill_factor * 100).toFixed(1)}%`;
    }

    function renderTrace(trace) {
        const container = document.getElementById('panelTrace');
        container.replaceChildren();
        if (!trace || !trace.length) {
            const empty = document.createElement('div');
            empty.textContent = 'Execute uma operação (inserir, buscar, intervalo ou excluir) para inspecionar os eventos estruturais.';
            container.appendChild(empty);
            return;
        }
        trace.forEach((evt) => {
            const row = document.createElement('div');
            row.className = 'log-item';

            const badge = document.createElement('span');
            badge.className = 'badge';
            if (evt.event.includes('split') || evt.event.includes('redistribute') || evt.event.includes('merge')) {
                badge.classList.add('badge-split');
            } else if (evt.event.includes('result') || evt.event === 'insert_leaf') {
                badge.classList.add('badge-success');
            }
            badge.textContent = evt.event;

            const details = Object.entries(evt)
                .filter(([k]) => k !== 'event')
                .map(([k, v]) => `${k}=${JSON.stringify(v)}`)
                .join(' · ');

            const text = document.createElement('span');
            text.textContent = details;

            row.appendChild(badge);
            row.appendChild(text);
            container.appendChild(row);
        });
    }

    function renderLeaves(leaves) {
        const container = document.getElementById('panelLeaves');
        container.replaceChildren();
        if (!leaves || !leaves.length) {
            const empty = document.createElement('div');
            empty.textContent = 'Nenhuma folha com chaves no momento.';
            container.appendChild(empty);
            return;
        }
        const chain = document.createElement('div');
        chain.className = 'log-item';
        chain.textContent = leaves.map((leaf) => `[${leaf.join(', ')}]`).join(currentTree === 'bplus' ? '  →  ' : '  |  ');
        container.appendChild(chain);
    }

    function renderHistory(history) {
        const container = document.getElementById('panelHistory');
        container.replaceChildren();
        if (!history || !history.length) {
            const empty = document.createElement('div');
            empty.textContent = 'Nenhuma operação registrada ainda.';
            container.appendChild(empty);
            return;
        }
        history.slice().reverse().forEach((entry, idx) => {
            const row = document.createElement('div');
            row.className = 'log-item';
            row.textContent = `#${history.length - idx}  ${entry}`;
            container.appendChild(row);
        });
    }

    function renderEmpty() {
        treeSvg.classList.add('hidden');
        emptyState.classList.remove('hidden');
    }

    // SVG Hierarchical Tree Layout & Renderer
    function renderTreeSVG(root) {
        if (!root) {
            renderEmpty();
            return;
        }
        emptyState.classList.add('hidden');
        treeSvg.classList.remove('hidden');
        treeSvg.replaceChildren();

        const CELL_W = 38;
        const NODE_H = 36;
        const H_GAP = 22;
        const V_GAP = 72;
        const PAD = 32;

        function nodeWidth(node) {
            return Math.max(1, node.keys.length) * CELL_W;
        }

        // Compute subtree widths bottom-up
        function measure(node) {
            const ownW = nodeWidth(node);
            if (!node.children || !node.children.length) {
                node._w = ownW;
                return ownW;
            }
            const childrenW = node.children.reduce((acc, c) => acc + measure(c), 0)
                + H_GAP * (node.children.length - 1);
            node._w = Math.max(ownW, childrenW);
            return node._w;
        }

        let maxY = 0;
        const leafNodes = [];

        function assignCoords(node, leftX, depth) {
            const w = nodeWidth(node);
            node._x = leftX + (node._w - w) / 2;
            node._y = PAD + depth * (NODE_H + V_GAP);
            node._boxW = w;
            maxY = Math.max(maxY, node._y + NODE_H);

            if (node.leaf || !node.children || !node.children.length) {
                leafNodes.push(node);
                return;
            }
            const childrenTotalW = node.children.reduce((acc, c) => acc + c._w, 0)
                + H_GAP * (node.children.length - 1);
            let cursor = leftX + (node._w - childrenTotalW) / 2;
            node.children.forEach((child) => {
                assignCoords(child, cursor, depth + 1);
                cursor += child._w + H_GAP;
            });
        }

        const totalW = measure(root) + PAD * 2;
        assignCoords(root, PAD, 0);
        const totalH = maxY + PAD + 16;

        treeSvg.setAttribute('width', String(totalW));
        treeSvg.setAttribute('height', String(totalH));
        treeSvg.setAttribute('viewBox', `0 0 ${totalW} ${totalH}`);
        treeSvg.style.transform = `scale(${zoomLevel})`;

        const SVG_NS = 'http://www.w3.org/2000/svg';
        const mk = (tag, attrs = {}) => {
            const el = document.createElementNS(SVG_NS, tag);
            Object.entries(attrs).forEach(([k, v]) => el.setAttribute(k, String(v)));
            return el;
        };

        // Arrowhead marker for B+ leaf chain
        const defs = mk('defs');
        const marker = mk('marker', {
            id: 'leafArrow',
            viewBox: '0 0 10 10',
            refX: 8,
            refY: 5,
            markerWidth: 6,
            markerHeight: 6,
            orient: 'auto-start-reverse',
        });
        marker.appendChild(mk('path', { d: 'M 0 1 L 10 5 L 0 9 z', fill: 'var(--leaf-link-color)' }));
        defs.appendChild(marker);
        treeSvg.appendChild(defs);

        const edgesGroup = mk('g');
        const nodesGroup = mk('g');
        treeSvg.appendChild(edgesGroup);
        treeSvg.appendChild(nodesGroup);

        function drawEdges(node) {
            if (!node.children) return;
            const childCount = node.children.length;
            node.children.forEach((child, idx) => {
                const startX = node._x + (idx * node._boxW) / Math.max(1, childCount - 1 || 1);
                const anchorX = childCount === 1 ? node._x + node._boxW / 2 : startX;
                const startY = node._y + NODE_H;
                const endX = child._x + child._boxW / 2;
                const endY = child._y;
                const midY = (startY + endY) / 2;

                edgesGroup.appendChild(mk('path', {
                    d: `M ${anchorX} ${startY} C ${anchorX} ${midY}, ${endX} ${midY}, ${endX} ${endY}`,
                    class: 'svg-edge',
                }));
                drawEdges(child);
            });
        }

        drawEdges(root);

        // B+ linked leaf pointers
        if (currentTree === 'bplus' && leafNodes.length > 1) {
            for (let i = 0; i < leafNodes.length - 1; i++) {
                const a = leafNodes[i];
                const b = leafNodes[i + 1];
                const y = a._y + NODE_H / 2;
                edgesGroup.appendChild(mk('line', {
                    x1: a._x + a._boxW + 2,
                    y1: y,
                    x2: b._x - 4,
                    y2: y,
                    class: 'svg-leaf-link',
                    'marker-end': 'url(#leafArrow)',
                }));
            }
        }

        function drawNodes(node) {
            const hasHighlight = node.keys.some((k) => highlightKeys.has(k));
            let boxClass = 'svg-node-box ';
            if (hasHighlight) {
                boxClass += 'svg-node-highlight';
            } else {
                boxClass += node.leaf ? 'svg-node-leaf' : 'svg-node-internal';
            }

            nodesGroup.appendChild(mk('rect', {
                x: node._x,
                y: node._y,
                width: node._boxW,
                height: NODE_H,
                class: boxClass,
            }));

            if (!node.keys.length) {
                const emptyText = mk('text', {
                    x: node._x + node._boxW / 2,
                    y: node._y + NODE_H / 2,
                    class: 'svg-key-text',
                });
                emptyText.textContent = '∅';
                nodesGroup.appendChild(emptyText);
            } else {
                node.keys.forEach((key, idx) => {
                    if (idx > 0) {
                        nodesGroup.appendChild(mk('line', {
                            x1: node._x + idx * CELL_W,
                            y1: node._y + 4,
                            x2: node._x + idx * CELL_W,
                            y2: node._y + NODE_H - 4,
                            class: 'svg-cell-divider',
                        }));
                    }
                    const txt = mk('text', {
                        x: node._x + idx * CELL_W + CELL_W / 2,
                        y: node._y + NODE_H / 2,
                        class: highlightKeys.has(key) ? 'svg-key-text svg-key-hit' : 'svg-key-text',
                    });
                    txt.textContent = String(key);
                    nodesGroup.appendChild(txt);
                });
            }

            if (node.children) {
                node.children.forEach(drawNodes);
            }
        }

        drawNodes(root);
    }

    async function refreshTreeView() {
        try {
            const [treeData, histData] = await Promise.all([
                apiRequest(`${API_BASE}/${currentTree}`),
                apiRequest(`${API_BASE}/${currentTree}/history`),
            ]);
            treeState[currentTree] = { created: true, order: treeData.order };
            orderInput.value = treeData.order;
            renderMetrics(treeData.metrics);
            renderTreeSVG(treeData.serialized);
            renderLeaves(treeData.leaves);
            renderHistory(histData.history);
            renderTrace(lastTrace);
        } catch (err) {
            renderEmpty();
            renderMetrics(null);
        }
    }

    // Create / Reset tree
    document.getElementById('formCreate').addEventListener('submit', async (e) => {
        e.preventDefault();
        const order = parseInt(orderInput.value, 10);
        try {
            const data = await apiRequest(`${API_BASE}/create`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ tree_type: currentTree, order }),
            });
            treeState[currentTree] = { created: true, order };
            highlightKeys = new Set();
            lastTrace = [];
            showToast(data.message, 'success');
            await refreshTreeView();
        } catch (err) {
            showToast(err.message, 'error');
        }
    });

    // Quick preset
    document.getElementById('btnPreset').addEventListener('click', async () => {
        const order = parseInt(orderInput.value, 10) || 4;
        try {
            await apiRequest(`${API_BASE}/create`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ tree_type: currentTree, order }),
            });
            const bulk = await apiRequest(`${API_BASE}/${currentTree}/bulk-insert`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ values: PRESET_VALUES }),
            });
            treeState[currentTree] = { created: true, order };
            highlightKeys = new Set();
            lastTrace = [{ event: 'bulk_insert', count: bulk.inserted.length, values: PRESET_VALUES }];
            showToast(`Exemplo carregado na ${TREE_LABELS[currentTree]} (${bulk.inserted.length} chaves).`, 'success');
            await refreshTreeView();
        } catch (err) {
            showToast(err.message, 'error');
        }
    });

    // Insert single or bulk
    document.getElementById('formInsert').addEventListener('submit', async (e) => {
        e.preventDefault();
        const raw = insertInput.value.trim();
        if (!raw) return;

        const tokens = raw.replace(/,/g, ' ').split(/\s+/).filter(Boolean);
        const values = tokens.map((t) => Number(t));
        if (values.some((v) => !Number.isInteger(v))) {
            showToast('Informe apenas números inteiros separados por vírgula ou espaço.', 'error');
            return;
        }

        try {
            if (!treeState[currentTree].created) {
                const order = parseInt(orderInput.value, 10) || 4;
                await apiRequest(`${API_BASE}/create`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ tree_type: currentTree, order }),
                });
                treeState[currentTree] = { created: true, order };
            }

            if (values.length === 1) {
                const data = await apiRequest(`${API_BASE}/${currentTree}/insert`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ value: values[0] }),
                });
                highlightKeys = new Set([values[0]]);
                lastTrace = data.trace || [];
                showToast(data.message, 'success');
            } else {
                const data = await apiRequest(`${API_BASE}/${currentTree}/bulk-insert`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ values }),
                });
                highlightKeys = new Set(data.inserted);
                lastTrace = [{ event: 'bulk_insert', inserted: data.inserted.length, duplicates: data.duplicates.length }];
                showToast(data.message, 'success');
            }

            insertInput.value = '';
            await refreshTreeView();
        } catch (err) {
            showToast(err.message, 'error');
        }
    });

    // Search
    document.getElementById('btnSearch').addEventListener('click', async () => {
        const val = parseInt(keyInput.value, 10);
        if (Number.isNaN(val)) {
            showToast('Informe um número inteiro para buscar.', 'error');
            return;
        }
        try {
            const data = await apiRequest(`${API_BASE}/${currentTree}/search/${val}`);
            lastTrace = data.trace || [];
            highlightKeys = data.found ? new Set([val]) : new Set();
            showToast(
                data.found ? `Valor ${val} encontrado na ${TREE_LABELS[currentTree]}!` : `Valor ${val} não encontrado.`,
                data.found ? 'success' : 'info'
            );
            await refreshTreeView();
        } catch (err) {
            showToast(err.message, 'error');
        }
    });

    // Delete
    document.getElementById('btnDelete').addEventListener('click', async () => {
        const val = parseInt(keyInput.value, 10);
        if (Number.isNaN(val)) {
            showToast('Informe um número inteiro para excluir.', 'error');
            return;
        }
        try {
            const data = await apiRequest(`${API_BASE}/${currentTree}/value/${val}`, { method: 'DELETE' });
            lastTrace = data.trace || [];
            highlightKeys = new Set();
            showToast(data.message, 'success');
            keyInput.value = '';
            await refreshTreeView();
        } catch (err) {
            showToast(err.message, 'error');
        }
    });

    // Range search
    document.getElementById('formRange').addEventListener('submit', async (e) => {
        e.preventDefault();
        const start = parseInt(rangeStart.value, 10);
        const end = parseInt(rangeEnd.value, 10);
        if (Number.isNaN(start) || Number.isNaN(end)) {
            showToast('Informe início e fim inteiros para a busca por intervalo.', 'error');
            return;
        }
        try {
            const data = await apiRequest(`${API_BASE}/${currentTree}/range?start=${start}&end=${end}`);
            lastTrace = data.trace || [];
            highlightKeys = new Set(data.results);
            showToast(`Intervalo [${start}, ${end}]: ${data.count} chave(s) encontrada(s).`, 'success');
            await refreshTreeView();
        } catch (err) {
            showToast(err.message, 'error');
        }
    });

    // Clear history
    document.getElementById('btnClearHistory').addEventListener('click', async () => {
        if (!treeState[currentTree].created) return;
        try {
            await apiRequest(`${API_BASE}/${currentTree}/history`, { method: 'DELETE' });
            showToast('Histórico limpo.', 'info');
            await refreshTreeView();
        } catch (err) {
            showToast(err.message, 'error');
        }
    });

    // Copy & Export JSON
    document.getElementById('btnCopyJson').addEventListener('click', async () => {
        try {
            const data = await apiRequest(`${API_BASE}/${currentTree}/export`);
            await navigator.clipboard.writeText(JSON.stringify(data, null, 2));
            showToast('JSON copiado para a área de transferência!', 'success');
        } catch (err) {
            showToast(err.message, 'error');
        }
    });

    document.getElementById('btnExportJson').addEventListener('click', async () => {
        try {
            const data = await apiRequest(`${API_BASE}/${currentTree}/export`);
            const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `arvore_${currentTree}.json`;
            a.click();
            URL.revokeObjectURL(url);
            showToast('Arquivo JSON exportado.', 'success');
        } catch (err) {
            showToast(err.message, 'error');
        }
    });

    // Zoom controls
    function updateZoom(next) {
        zoomLevel = Math.min(1.8, Math.max(0.5, Number(next.toFixed(2))));
        zoomLabel.textContent = `${Math.round(zoomLevel * 100)}%`;
        treeSvg.style.transform = `scale(${zoomLevel})`;
    }
    document.getElementById('btnZoomIn').addEventListener('click', () => updateZoom(zoomLevel + 0.15));
    document.getElementById('btnZoomOut').addEventListener('click', () => updateZoom(zoomLevel - 0.15));
    document.getElementById('btnZoomReset').addEventListener('click', () => updateZoom(1));

    // Benchmark runner
    function renderBarChart(containerId, items, valueKey, suffix) {
        const container = document.getElementById(containerId);
        container.replaceChildren();
        const maxVal = Math.max(...items.map((i) => i[valueKey]), 0.001);

        items.forEach((item) => {
            const row = document.createElement('div');
            row.className = 'bar-row';

            const label = document.createElement('span');
            label.textContent = item.label;

            const track = document.createElement('div');
            track.className = 'bar-track';

            const fill = document.createElement('div');
            fill.className = `bar-fill bar-${item.tree_type}`;
            fill.style.width = `${Math.max(4, (item[valueKey] / maxVal) * 100)}%`;
            track.appendChild(fill);

            const val = document.createElement('strong');
            val.textContent = `${item[valueKey]}${suffix}`;

            row.appendChild(label);
            row.appendChild(track);
            row.appendChild(val);
            container.appendChild(row);
        });
    }

    document.getElementById('formBenchmark').addEventListener('submit', async (e) => {
        e.preventDefault();
        const btn = document.getElementById('btnRunBenchmark');
        btn.disabled = true;
        btn.textContent = 'Executando...';

        try {
            const payload = {
                size: parseInt(document.getElementById('benchSize').value, 10),
                order: parseInt(document.getElementById('benchOrder').value, 10),
                range_queries: parseInt(document.getElementById('benchQueries').value, 10),
                seed: parseInt(document.getElementById('benchSeed').value, 10),
            };
            const report = await apiRequest('/api/benchmark', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload),
            });

            const tbody = document.getElementById('benchTableBody');
            tbody.replaceChildren();
            report.results.forEach((row) => {
                const tr = document.createElement('tr');
                [
                    row.label,
                    row.insert_ms.toFixed(3),
                    row.search_ms.toFixed(3),
                    row.range_search_ms.toFixed(3),
                    String(row.height),
                    String(row.node_count),
                    `${row.fill_factor_pct.toFixed(2)}%`,
                ].forEach((cell) => {
                    const td = document.createElement('td');
                    td.textContent = cell;
                    tr.appendChild(td);
                });
                tbody.appendChild(tr);
            });

            renderBarChart('chartFillFactor', report.results, 'fill_factor_pct', '%');
            renderBarChart('chartRangeTime', report.results, 'range_search_ms', ' ms');
            document.getElementById('benchmarkResults').classList.remove('hidden');
            showToast(`Benchmark concluído (${report.config.size} chaves, m=${report.config.order}).`, 'success');
        } catch (err) {
            showToast(err.message, 'error');
        } finally {
            btn.disabled = false;
            btn.textContent = 'Executar Benchmark';
        }
    });

    // Initial sync with backend state
    async function init() {
        try {
            const status = await apiRequest('/api/trees/status');
            Object.entries(status).forEach(([key, info]) => {
                treeState[key] = { created: info.created, order: info.order };
            });
            if (treeState[currentTree].created) {
                await refreshTreeView();
            } else {
                renderTrace([]);
                renderLeaves([]);
                renderHistory([]);
            }
        } catch (_) {
            renderEmpty();
        }
    }

    init();
})();
