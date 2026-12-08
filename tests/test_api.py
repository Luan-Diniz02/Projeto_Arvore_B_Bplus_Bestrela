"""Testes de integração da API Flask (frontend/web_app/arvore_web.py)."""

from __future__ import annotations

import os
import sys
import unittest

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from frontend.web_app import arvore_web  # noqa: E402


class TestWebAPI(unittest.TestCase):
    """Valida contratos HTTP, códigos de status e fluxos principais da API."""

    def setUp(self):
        arvore_web.app.config["TESTING"] = True
        self.client = arvore_web.app.test_client()
        for managed in arvore_web.TREES.values():
            managed.instance = None
            managed.created = False

    def test_index_returns_html(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"<!DOCTYPE html>", res.data)

    def test_status_endpoint(self):
        res = self.client.get("/api/trees/status")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(set(data.keys()), {"b", "bplus", "bstar"})
        self.assertFalse(data["b"]["created"])

    def test_malformed_and_non_object_json_returns_400(self):
        res = self.client.post(
            "/api/tree/create", data="not-json", content_type="application/json"
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn("error", res.get_json())

        res_list = self.client.post("/api/tree/create", json=[1, 2, 3])
        self.assertEqual(res_list.status_code, 400)
        self.assertIn("error", res_list.get_json())

    def test_create_validation(self):
        for bad_order in (0, 2, 50, True, "abc"):
            res = self.client.post(
                "/api/tree/create", json={"tree_type": "b", "order": bad_order}
            )
            self.assertEqual(res.status_code, 400)

        res_type = self.client.post(
            "/api/tree/create", json={"tree_type": "invalid", "order": 3}
        )
        self.assertEqual(res_type.status_code, 400)

    def test_full_crud_bulk_and_range_flow_all_trees(self):
        for tree_type in ("b", "bplus", "bstar"):
            with self.subTest(tree_type=tree_type):
                self.assertEqual(
                    self.client.get(f"/api/tree/{tree_type}").status_code, 400
                )

                res = self.client.post(
                    "/api/tree/create", json={"tree_type": tree_type, "order": 4}
                )
                self.assertEqual(res.status_code, 200)
                self.assertIn("metrics", res.get_json())

                # Bulk insert com duplicado e negativo
                res_bulk = self.client.post(
                    f"/api/tree/{tree_type}/bulk-insert",
                    json={"values": [10, 20, -5, 15, 10, 30]},
                )
                self.assertEqual(res_bulk.status_code, 200)
                bulk_data = res_bulk.get_json()
                self.assertEqual(bulk_data["inserted"], [10, 20, -5, 15, 30])
                self.assertEqual(bulk_data["duplicates"], [10])

                # Inserir duplicado unitário retorna 409
                self.assertEqual(
                    self.client.post(
                        f"/api/tree/{tree_type}/insert", json={"value": 10}
                    ).status_code,
                    409,
                )

                # Busca pontual negativa
                res_search = self.client.get(f"/api/tree/{tree_type}/search/-5")
                self.assertEqual(res_search.status_code, 200)
                self.assertTrue(res_search.get_json()["found"])
                self.assertIsInstance(res_search.get_json()["trace"], list)

                # Busca por intervalo
                res_range = self.client.get(
                    f"/api/tree/{tree_type}/range?start=-5&end=15"
                )
                self.assertEqual(res_range.status_code, 200)
                self.assertEqual(res_range.get_json()["results"], [-5, 10, 15])

                # Intervalo invertido retorna 400
                self.assertEqual(
                    self.client.get(
                        f"/api/tree/{tree_type}/range?start=20&end=5"
                    ).status_code,
                    400,
                )

                # Excluir existente e inexistente
                self.assertEqual(
                    self.client.delete(f"/api/tree/{tree_type}/value/-5").status_code,
                    200,
                )
                self.assertEqual(
                    self.client.delete(f"/api/tree/{tree_type}/value/999").status_code,
                    404,
                )

                # Histórico sem duplicação
                hist = self.client.get(f"/api/tree/{tree_type}/history").get_json()[
                    "history"
                ]
                self.assertEqual(len([h for h in hist if h == "Excluir: -5"]), 1)

                # Estrutura, folhas e export
                tree_data = self.client.get(f"/api/tree/{tree_type}").get_json()
                self.assertIn("serialized", tree_data)
                self.assertIn("metrics", tree_data)
                self.assertEqual(
                    self.client.get(f"/api/tree/{tree_type}/leaves").status_code, 200
                )
                self.assertEqual(
                    self.client.get(f"/api/tree/{tree_type}/export").status_code, 200
                )

    def test_benchmark_endpoint(self):
        res = self.client.post(
            "/api/benchmark",
            json={"size": 120, "order": 5, "seed": 42, "range_queries": 10},
        )
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(len(data["results"]), 3)

        res_bad = self.client.post("/api/benchmark", json={"size": 2, "order": 5})
        self.assertEqual(res_bad.status_code, 400)


if __name__ == "__main__":
    unittest.main()
