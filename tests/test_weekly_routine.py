import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from tkinter import ttk
from unittest.mock import patch

from src.backend.analysis import analyze_products
from src.backend.catalog import load_catalog
from src.backend.storage import add_product, set_skin_type
from src.backend.weekly_routine import build_weekly_routine, load_preferences, save_preferences
from src.frontend.app import SkinMatchApp


def product(pid, ingredient, category="serum"):
    return {"id": pid, "name": pid, "category": category, "ingredient_ids": [ingredient]}


def widgets(parent):
    for child in parent.winfo_children():
        yield child
        yield from widgets(child)


class WeeklyRoutineTest(unittest.TestCase):
    def setUp(self):
        self.catalog = load_catalog()
        self.products = [
            product("retinol", "retinol"), product("acid", "glycolic-acid"),
            product("cream-a", "glycerin", "cream"), product("cream-b", "dimethicone", "cream"),
        ]
        self.state = {"skin_type": "dry", "products": self.products}
        self.analysis = analyze_products(self.state, self.catalog)

    def build(self, preferences=None):
        return build_weekly_routine(self.products, self.analysis, self.catalog, preferences)

    def test_default_rotation_and_active_drafts(self):
        plan = self.build()
        self.assertEqual(plan, self.build({}))
        self.assertEqual(len({s["days"][0] for s in plan["slots"]}), 7)
        grouped = {
            pid: [s for s in plan["slots"] if pid in s["product_ids"]]
            for pid in ("retinol", "acid", "cream-a", "cream-b")
        }
        self.assertEqual(len(grouped["retinol"]), 1)
        self.assertEqual(grouped["retinol"][0]["time"], "pm")
        self.assertNotEqual(grouped["retinol"][0]["days"], grouped["acid"][0]["days"])
        self.assertTrue(grouped["cream-a"] and grouped["cream-b"])
        self.assertEqual(sum(len(grouped[pid]) for pid in ("cream-a", "cream-b")), 7)
        self.assertTrue(all(s["time"] == "pm" for pid in ("cream-a", "cream-b") for s in grouped[pid]))

    def test_draft_spreads_similar_actives_without_moving_fixed_days(self):
        self.products.extend([product("retinal", "retinal"), product("lactic", "lactic-acid")])
        self.analysis = analyze_products(self.state, self.catalog)
        weekdays = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")

        def day(plan, pid):
            return next(weekdays.index(s["days"][0]) for s in plan["slots"] if pid in s["product_ids"])

        plan = self.build()
        for first, second in (("retinol", "retinal"), ("acid", "lactic")):
            distance = abs(day(plan, first) - day(plan, second))
            self.assertGreater(min(distance, len(weekdays) - distance), 1)
        fixed = self.build({"retinol": {"days": ["sun"]}, "retinal": {"days": ["mon"]}})
        self.assertEqual((day(fixed, "retinol"), day(fixed, "retinal")), (6, 0))

    def test_partial_preferences_and_time_mismatch(self):
        plan = self.build({
            "retinol": {"time": "am"},
            "acid": {"days": ["mon", "thu", "sat"], "weekly_count": 2},
            "cream-a": {"included": False},
            "cream-b": {"time": "pm"},
        })
        self.assertIn("권장 시간대", plan["problems"]["retinol"])
        self.assertEqual(plan["excluded"], ["cream-a"])
        self.assertEqual(sum("acid" in s["product_ids"] for s in plan["slots"]), 2)
        regular = [s for s in plan["slots"] if "cream-b" in s["product_ids"]]
        self.assertEqual(len(regular), 7)
        self.assertTrue(all(s["time"] == "pm" for s in regular))

    def test_conditional_caution_is_display_only_and_conflict_is_hard(self):
        products = [product("one", "glycolic-acid"), product("two", "lactic-acid")]
        state = dict(self.state, products=products)
        requests = {p["id"]: {"days": ["mon"], "time": "pm"} for p in products}
        analysis = analyze_products(state, self.catalog)
        self.assertIn("conditions", analysis["pairs"]["matches"][0]["rule"])
        plan = build_weekly_routine(products, analysis, self.catalog, requests)
        self.assertEqual(plan["slots"][0]["product_ids"], ["one", "two"])
        rule = analysis["pairs"]["matches"][0]["rule"]
        del rule["conditions"]
        rule["level"] = "conflict"
        plan = build_weekly_routine(products, analysis, self.catalog, requests)
        self.assertEqual(len(plan["slots"][0]["product_ids"]), 1)
        self.assertIn("충돌", next(iter(plan["problems"].values())))

    def test_preference_round_trip_preserves_existing_save(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "my_products.json"
            path.write_bytes(b'{"skin_type":"dry","products":[]}')
            before = path.read_bytes()
            self.assertEqual(load_preferences(path), {})
            save_preferences({"acid": {"time": "pm", "weekly_count": 2}}, path)
            self.assertEqual(load_preferences(path)["acid"]["weekly_count"], 2)
            with self.assertRaises(ValueError):
                save_preferences({"acid": {"weekly_count": 8}}, path)
            self.assertEqual(load_preferences(path)["acid"]["weekly_count"], 2)
            self.assertEqual(path.read_bytes(), before)

    def test_fixed_weekday_finds_compatible_times_for_all_four_products(self):
        products = [product(pid, "glycerin") for pid in "abcd"]
        analysis = {"skin": {"product_fits": []}, "pairs": {"matches": [
            {"product_ids": list(pair), "rule": {"level": "conflict"}}
            for pair in ("ac", "cd", "db")
        ]}}
        plan = build_weekly_routine(
            products, analysis, self.catalog, {pid: {"days": ["mon"]} for pid in "abcd"},
        )
        self.assertEqual(plan["problems"], {})
        self.assertEqual({tuple(s["product_ids"]) for s in plan["slots"]}, {("a", "d"), ("b", "c")})


class WeeklyGuiTest(unittest.TestCase):
    def test_weekly_cards_save_reset_and_restore(self):
        try:
            root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"tkinter display unavailable: {error}")
        self.addCleanup(root.destroy)
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / "my_products.json"
        catalog = load_catalog()
        state = set_skin_type({"skin_type": None, "products": []}, "dry", save_path=path)
        state = add_product(state, product("긴 이름 레티놀 세럼 제품", "retinol"), catalog, save_path=path)
        before = path.read_bytes()
        app = SkinMatchApp(root, save_path=path)
        analysis = app.notebook.nametowidget(app.notebook.tabs()[1])
        app.notebook.select(analysis)
        root.update()

        def click(label):
            control = next(
                w for w in widgets(analysis) if isinstance(w, (tk.Button, ttk.Button))
                and w.cget("text") == label
            )
            control.invoke()
            root.update()

        click("분석하기")
        routine_button = next(
            w for w in widgets(analysis) if isinstance(w, tk.Button) and "루틴" in w.cget("text")
        )
        routine_button.invoke()
        root.update()
        self.assertTrue(any(w.cget("text") == "일요일" for w in widgets(analysis) if isinstance(w, tk.Label)))
        click("루틴 설정")
        dialog = next(w for w in widgets(analysis) if isinstance(w, tk.Toplevel))
        boxes = [w for w in widgets(dialog) if isinstance(w, ttk.Combobox)]
        boxes[1].current(1)
        with patch("src.backend.storage.os.replace", side_effect=OSError("test replace failure")), patch(
            "src.frontend.weekly_view.messagebox.showerror"
        ) as warning:
            click("이 제품 설정 저장")
        warning.assert_called_once()
        self.assertTrue(dialog.winfo_exists())
        self.assertEqual(load_preferences(path), {})
        self.assertEqual(path.read_bytes(), before)
        click("이 제품 설정 저장")
        self.assertEqual(load_preferences(path)[state["products"][0]["id"]]["time"], "am")
        self.assertTrue(any("선호 시간대가" in w.cget("text") for w in widgets(analysis) if isinstance(w, tk.Label)))
        app.start()
        analysis = app.notebook.nametowidget(app.notebook.tabs()[1])
        app.notebook.select(analysis)
        root.update()
        click("분석하기")
        routine_button = next(
            w for w in widgets(analysis) if isinstance(w, tk.Button) and "루틴" in w.cget("text")
        )
        routine_button.invoke()
        root.update()
        self.assertTrue(any("선호 시간대가" in w.cget("text") for w in widgets(analysis) if isinstance(w, tk.Label)))
        click("루틴 설정")
        click("기본 추천으로 초기화")
        self.assertEqual(load_preferences(path), {})
        self.assertEqual(path.read_bytes(), before)
