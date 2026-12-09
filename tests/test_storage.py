import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from src.backend import storage

CATALOG = {"ingredients": [
    {"id": "niacinamide", "name": "나이아신아마이드", "category": "기능성",
     "preferred_times": [{"time": "am", "source": "test"}], "skin_fit": {}},
]}


class StorageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "save" / "my_products.json"

    def tearDown(self):
        self.tmp.cleanup()

    def product(self):
        return {"name": "테스트 세럼", "category": "serum", "ingredient_ids": ["niacinamide"]}

    def test_missing_file_returns_empty_state(self):
        self.assertEqual(storage.load_user_state(self.path), storage.new_state())

    def test_add_and_reload_persists_contract_shape(self):
        state = storage.add_product(storage.new_state(), self.product(), CATALOG, self.path)
        self.assertEqual(set(state), {"skin_type", "products"})
        self.assertTrue(state["products"][0]["id"])
        self.assertEqual(storage.load_user_state(self.path), state)

    def test_set_skin_type_persists(self):
        state = storage.set_skin_type(storage.new_state(), "dry", self.path)
        self.assertEqual(storage.load_user_state(self.path), state)

    def test_korean_text_is_saved_as_utf8(self):
        storage.add_product(storage.new_state(), self.product(), CATALOG, self.path)
        self.assertIn("테스트 세럼", self.path.read_text(encoding="utf-8"))

    def test_corrupt_json_raises_value_error(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text("{깨진 JSON", encoding="utf-8")
        with self.assertRaises(ValueError):
            storage.load_user_state(self.path)

    def test_invalid_skin_type_rejected(self):
        with self.assertRaises(ValueError):
            storage.set_skin_type(storage.new_state(), "건성", self.path)

    def test_unknown_ingredient_rejected(self):
        bad = {"name": "제품", "category": "serum", "ingredient_ids": ["missing"]}
        with self.assertRaises(ValueError):
            storage.add_product(storage.new_state(), bad, CATALOG, self.path)

    def test_duplicate_ingredient_rejected(self):
        bad = {"name": "제품", "category": "serum", "ingredient_ids": ["niacinamide", "niacinamide"]}
        with self.assertRaises(ValueError):
            storage.add_product(storage.new_state(), bad, CATALOG, self.path)

    def test_empty_ingredient_rejected(self):
        bad = {"name": "제품", "category": "serum", "ingredient_ids": []}
        with self.assertRaises(ValueError):
            storage.add_product(storage.new_state(), bad, CATALOG, self.path)

    def test_remove_by_id(self):
        state = storage.add_product(storage.new_state(), self.product(), CATALOG, self.path)
        product_id = state["products"][0]["id"]
        state = storage.remove_product(state, product_id, self.path)
        self.assertEqual(state["products"], [])
        with self.assertRaises(ValueError):
            storage.remove_product(state, product_id, self.path)

    def test_original_state_is_not_modified(self):
        original = storage.new_state()
        storage.add_product(original, self.product(), CATALOG, self.path)
        self.assertEqual(original, storage.new_state())

    def test_ingredient_id_is_not_trimmed_or_normalized(self):
        bad = {"name": "제품", "category": "serum", "ingredient_ids": [" niacinamide "]}
        with self.assertRaises(ValueError):
            storage.add_product(storage.new_state(), bad, CATALOG, self.path)

    def test_invalid_utf8_is_corrupt_json(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_bytes(b"\xff\xfe")
        with self.assertRaises(ValueError):
            storage.load_user_state(self.path)

    def test_permission_error_is_not_missing_file(self):
        with patch.object(Path, "open", side_effect=PermissionError("denied")):
            with self.assertRaises(PermissionError):
                storage.load_user_state(self.path)

    def test_replace_failure_preserves_original_file(self):
        state = storage.add_product(storage.new_state(), self.product(), CATALOG, self.path)
        before = self.path.read_bytes()
        with patch.object(storage.os, "replace", side_effect=OSError("replace failed")):
            with self.assertRaises(OSError):
                storage.add_product(state, self.product(), CATALOG, self.path)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual([p.name for p in self.path.parent.iterdir()], [self.path.name])


if __name__ == "__main__":
    unittest.main()
