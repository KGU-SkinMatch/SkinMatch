import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

from src.backend import storage
from src.backend.catalog import load_catalog
from src.frontend import app


def _state(skin_type=None, products=None):
    return {"skin_type": skin_type, "products": list(products or [])}


class LoadStartupTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "save" / "my_products.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_first_run_without_save_file_is_empty_state(self):
        result = app.load_startup(save_path=self.path)
        self.assertTrue(result.ok)
        self.assertEqual(result.state, storage.new_state())
        self.assertTrue(result.catalog["ingredients"])
        self.assertFalse(self.path.exists())

    def test_saved_state_is_restored(self):
        catalog = load_catalog()
        draft = {"name": "가상 세럼", "category": "serum", "ingredient_ids": ["glycerin"]}
        saved = storage.add_product(storage.set_skin_type(storage.new_state(), "dry", self.path),
                                    draft, catalog, self.path)
        result = app.load_startup(save_path=self.path)
        self.assertTrue(result.ok)
        self.assertEqual(result.state, saved)

    def test_damaged_save_file_is_reported_and_kept(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text("{ broken", encoding="utf-8")
        result = app.load_startup(save_path=self.path)
        self.assertEqual(result.error_kind, "state_corrupt")
        self.assertIsNone(result.state)
        self.assertEqual(self.path.read_text(encoding="utf-8"), "{ broken")

    def test_state_read_failure(self):
        def failing_loader(_path):
            raise PermissionError("가상 읽기 실패")

        result = app.load_startup(state_loader=failing_loader)
        self.assertEqual(result.error_kind, "state_read")
        self.assertIn("가상 읽기 실패", result.detail)

    def test_catalog_failure_stops_before_reading_state(self):
        calls = []

        def broken_catalog():
            raise ValueError("가상 카탈로그 오류")

        result = app.load_startup(broken_catalog, lambda path: calls.append(path) or _state())
        self.assertEqual(result.error_kind, "catalog")
        self.assertEqual(calls, [])

    def test_missing_catalog_file(self):
        def missing_catalog():
            raise FileNotFoundError("ingredients.json")

        self.assertEqual(app.load_startup(missing_catalog, lambda path: _state()).error_kind, "catalog")


class AppStateTest(unittest.TestCase):
    def test_get_state_returns_copy(self):
        shared = app.AppState(_state("dry"))
        copy_one = shared.get_state()
        copy_one["skin_type"] = "oily"
        copy_one["products"].append({"id": "x"})
        self.assertEqual(shared.get_state(), _state("dry"))

    def test_saved_state_replaces_and_refreshes_every_tab_once(self):
        shared = app.AppState(_state())
        seen = []
        for name in ("vanity", "analysis", "purchase"):
            shared.register(lambda n=name: seen.append((n, shared.get_state()["skin_type"])))
        shared.on_state_saved(_state("oily"))
        self.assertEqual(seen, [("vanity", "oily"), ("analysis", "oily"), ("purchase", "oily")])

    def test_saved_state_is_copied(self):
        shared = app.AppState(_state())
        new_state = _state("dry")
        shared.on_state_saved(new_state)
        new_state["skin_type"] = "oily"
        self.assertEqual(shared.get_state()["skin_type"], "dry")

    def test_failing_refresh_does_not_stop_other_tabs(self):
        reported = []
        shared = app.AppState(_state(), on_refresh_error=reported.extend)
        seen = []

        def broken():
            raise RuntimeError("가상 갱신 오류")

        shared.register(broken)
        shared.register(lambda: seen.append("purchase"))
        shared.on_state_saved(_state("dry"))
        self.assertEqual(seen, ["purchase"])
        self.assertEqual([str(error) for error in reported], ["가상 갱신 오류"])
        self.assertEqual(shared.get_state()["skin_type"], "dry")

    def test_no_refresh_without_save(self):
        shared = app.AppState(_state())
        seen = []
        shared.register(lambda: seen.append(1))
        shared.get_state()
        self.assertEqual(seen, [])


class BuildActionsTest(unittest.TestCase):
    def test_tab_action_names_follow_contract(self):
        actions = app.build_actions()
        self.assertEqual(set(actions["vanity"]), {"set_skin_type", "add_product", "remove_product"})
        self.assertEqual(set(actions["analysis"]), {"analyze_products", "build_routine"})
        self.assertEqual(set(actions["purchase"]), {"simulate_purchase", "add_product"})

    def test_save_path_is_passed_to_storage_functions(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "my_products.json"
            actions = app.build_actions(path)
            state = actions["vanity"]["set_skin_type"](storage.new_state(), "dry")
            self.assertEqual(storage.load_user_state(path), state)


class AppWindowTest(unittest.TestCase):
    """Builds the real window when a display is available."""

    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as error:  # no display
            self.skipTest(f"tkinter display unavailable: {error}")
        self.root.withdraw()
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "my_products.json"

    def tearDown(self):
        self.root.destroy()
        self.tmp.cleanup()

    def test_three_tabs_and_vanity_first(self):
        window = app.SkinMatchApp(self.root, save_path=self.path)
        self.root.update()
        tabs = [window.notebook.tab(tab_id, "text") for tab_id in window.notebook.tabs()]
        self.assertEqual(tabs, list(app.TAB_LABELS))
        self.assertEqual(window.notebook.index("current"), 0)

    def test_switching_tabs_does_not_refresh_or_save(self):
        window = app.SkinMatchApp(self.root, save_path=self.path)
        calls = []
        window.app_state.register(lambda: calls.append("refresh"))
        for index in (1, 2, 0):
            window.notebook.select(index)
            self.root.update()
        self.assertEqual(calls, [])
        self.assertFalse(self.path.exists())

    def test_error_screen_and_retry(self):
        self.path.write_text("{ broken", encoding="utf-8")
        window = app.SkinMatchApp(self.root, save_path=self.path)
        self.assertIsNone(window.notebook)
        self.assertEqual(window.startup.error_kind, "state_corrupt")
        self.path.unlink()
        window.start()
        self.assertIsNotNone(window.notebook)

    def test_startup_and_refresh_messages_omit_internal_exception_details(self):
        marker = "internal-test-detail"

        def failing_catalog():
            raise OSError(marker)

        window = app.SkinMatchApp(self.root, save_path=self.path, catalog_loader=failing_catalog)

        def labels(widget):
            for child in widget.winfo_children():
                if isinstance(child, tk.Label):
                    yield child.cget("text")
                yield from labels(child)

        self.assertEqual(window.startup.detail, marker)
        self.assertNotIn(marker, " ".join(labels(self.root)))
        with patch.object(app.messagebox, "showwarning") as warning:
            window._show_refresh_error([RuntimeError(marker)])
        warning.assert_called_once()
        self.assertNotIn(marker, warning.call_args.args[1])


if __name__ == "__main__":
    unittest.main()
