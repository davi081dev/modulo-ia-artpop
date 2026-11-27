import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import data_access


class DataAccessTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.directory = Path(self.temp_dir.name)
        self.data_file = self.directory / "catalogo.json"
        self.log_file = self.directory / "logs" / "data_access.jsonl"
        self.products = [
            {
                "product_id": "produto_a",
                "nome": "Peca A",
                "typology": "barro",
                "creative_pole": "Caruaru",
                "mestre_id": "mestre_a",
                "artisan_name": "Artesao A",
                "score_base": 0.8,
                "avaliacao": 4.5,
            },
            {
                "product_id": "produto_b",
                "nome": "Peca B",
                "typology": "barro",
                "creative_pole": "Bezerros",
                "mestre_id": "mestre_b",
                "artisan_name": "Artesao B",
                "score_base": 0.9,
                "avaliacao": 4.8,
            },
        ]
        self.data_file.write_text(json.dumps(self.products), encoding="utf-8")
        self.patches = [
            patch.object(data_access, "DATA_FILE", self.data_file),
            patch.object(data_access, "LOG_FILE", self.log_file),
        ]
        for patcher in self.patches:
            patcher.start()
            self.addCleanup(patcher.stop)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_search_logs_returned_records_and_reads_updated_data(self) -> None:
        first_result = data_access.buscar_produtos(
            typology="barro",
            exclude_product_id="produto_a",
            caller="teste",
        )
        self.assertEqual(["produto_b"], [item["product_id"] for item in first_result])

        changed_products = self.products
        changed_products[1]["score_base"] = 0.99
        self.data_file.write_text(json.dumps(changed_products), encoding="utf-8")
        updated_result = data_access.buscar_produtos(
            typology="barro",
            exclude_product_id="produto_a",
            caller="teste",
        )

        self.assertEqual(0.99, updated_result[0]["score_base"])
        entries = [
            json.loads(line)
            for line in self.log_file.read_text(encoding="utf-8").splitlines()
        ]
        self.assertEqual(2, len(entries))
        self.assertEqual(["produto_b"], entries[0]["record_ids"])
        self.assertEqual("success", entries[0]["status"])
        self.assertEqual("teste", entries[0]["caller"])

    def test_missing_product_is_logged_as_error_and_raises_clear_exception(self) -> None:
        with self.assertRaisesRegex(data_access.ProductNotFoundError, "nao encontrado"):
            data_access.buscar_produto_por_id("inexistente", caller="teste")

        entry = json.loads(self.log_file.read_text(encoding="utf-8").strip())
        self.assertEqual("error", entry["status"])
        self.assertEqual(0, entry["records_returned"])
        self.assertEqual("inexistente", entry["params"]["product_id"])

    def test_search_without_matches_returns_empty_and_logs_error(self) -> None:
        result = data_access.buscar_produtos_do_mestre(
            "mestre_inexistente", caller="teste"
        )

        self.assertEqual([], result)
        entry = json.loads(self.log_file.read_text(encoding="utf-8").strip())
        self.assertEqual("error", entry["status"])
        self.assertEqual(0, entry["records_returned"])
