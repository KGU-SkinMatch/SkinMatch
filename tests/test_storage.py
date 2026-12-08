import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.backend.storage import add_product, load_user_state, new_state, remove_product, set_skin_type


CATALOG = {"ingredients": [{"id": "retinol"}, {"id": "glycerin"}]}
PRODUCT = {"name": "같은 이름", "category": "serum", "ingredient_ids": ["retinol"]}


class StorageTests(unittest.TestCase):
    def test_missing_file_returns_empty_state(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(load_user_state(Path(directory) / "state.json"), new_state())

    def test_add_save_reload_and_duplicate_names(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            first = add_product(new_state(), PRODUCT, CATALOG, path)
            second = add_product(first, PRODUCT, CATALOG, path)
            self.assertNotEqual(first["products"][0]["id"], second["products"][1]["id"])
            self.assertEqual([p["name"] for p in second["products"]], ["같은 이름", "같은 이름"])
            self.assertEqual(load_user_state(path), second)

    def test_skin_type_and_remove(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            state = set_skin_type(new_state(), "dry", path)
            state = add_product(state, PRODUCT, CATALOG, path)
            state = remove_product(state, state["products"][0]["id"], path)
            self.assertEqual(state, {"skin_type": "dry", "products": []})
            self.assertEqual(load_user_state(path), state)

    def test_invalid_input_does_not_change_state_or_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            state = add_product(new_state(), PRODUCT, CATALOG, path)
            before = path.read_bytes()
            with self.assertRaises(ValueError):
                add_product(state, dict(PRODUCT, ingredient_ids=[]), CATALOG, path)
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(len(state["products"]), 1)

    def test_write_error_is_oserror_and_preserves_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            state = add_product(new_state(), PRODUCT, CATALOG, path)
            before = path.read_bytes()
            with patch("src.backend.storage.os.replace", side_effect=OSError("disk error")):
                with self.assertRaises(OSError):
                    add_product(state, dict(PRODUCT, name="새 제품"), CATALOG, path)
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(len(state["products"]), 1)

    def test_corrupt_json_is_value_error(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            path.write_text("{", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_user_state(path)


if __name__ == "__main__":
    unittest.main()
