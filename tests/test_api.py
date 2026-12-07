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
        for bad_order in (0, 2, True, "abc"):
            res = self.client.post(
                "/api/tree/create", json={"tree_type": "b", "order": bad_order}
            )
            self.assertEqual(res.status_code, 400)

        res_type = self.client.post(
            "/api/tree/create", json={"tree_type": "invalid", "order": 3}
        )
        self.assertEqual(res_type.status_code, 400)

    def test_full_crud_flow_with_negative_numbers_and_history(self):
        for tree_type in ("b", "bplus"):
            with self.subTest(tree_type=tree_type):
                # Antes de criar deve retornar 400
                self.assertEqual(self.client.get(f"/api/tree/{tree_type}").status_code, 400)

                # Criar
                res = self.client.post(
                    "/api/tree/create", json={"tree_type": tree_type, "order": 3}
                )
                self.assertEqual(res.status_code, 200)

                # Inserir positivo e negativo
                self.assertEqual(
                    self.client.post(
                        f"/api/tree/{tree_type}/insert", json={"value": 10}
                    ).status_code,
                    200,
                )
                self.assertEqual(
                    self.client.post(
                        f"/api/tree/{tree_type}/insert", json={"value": -5}
                    ).status_code,
                    200,
                )

                # Duplicado retorna 409
                self.assertEqual(
                    self.client.post(
                        f"/api/tree/{tree_type}/insert", json={"value": 10}
                    ).status_code,
                    409,
                )

                # Buscar negativo e inexistente
                res_search = self.client.get(f"/api/tree/{tree_type}/search/-5")
                self.assertEqual(res_search.status_code, 200)
                self.assertTrue(res_search.get_json()["found"])

                res_miss = self.client.get(f"/api/tree/{tree_type}/search/999")
                self.assertEqual(res_miss.status_code, 200)
                self.assertFalse(res_miss.get_json()["found"])

                # Excluir existente (negativo) e inexistente (404)
                res_del = self.client.delete(f"/api/tree/{tree_type}/value/-5")
                self.assertEqual(res_del.status_code, 200)

                res_del_miss = self.client.delete(f"/api/tree/{tree_type}/value/999")
                self.assertEqual(res_del_miss.status_code, 404)

                # Histórico não deve duplicar exclusão
                hist = self.client.get(f"/api/tree/{tree_type}/history").get_json()["history"]
                delete_entries = [h for h in hist if h == "Excluir: -5"]
                self.assertEqual(len(delete_entries), 1)

                # Export e leaves
                self.assertEqual(
                    self.client.get(f"/api/tree/{tree_type}/leaves").status_code, 200
                )
                self.assertEqual(
                    self.client.get(f"/api/tree/{tree_type}/export").status_code, 200
                )

                # Limpar histórico
                self.assertEqual(
                    self.client.delete(f"/api/tree/{tree_type}/history").status_code, 200
                )
                self.assertEqual(
                    self.client.get(f"/api/tree/{tree_type}/history").get_json()["history"],
                    [],
                )


if __name__ == "__main__":
    unittest.main()
