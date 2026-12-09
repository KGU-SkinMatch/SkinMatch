import json
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from tkinter import ttk
from unittest.mock import patch

from src.backend.analysis import analyze_products
from src.backend.catalog import load_catalog
from src.backend.guidance import find_guidance, load_guidance
from src.backend.routine import build_routine
from src.backend.simulation import simulate_purchase
from src.backend.storage import add_product, load_user_state, set_skin_type
from src.frontend.app import SkinMatchApp
from src.frontend.vanity_tab import _RoundButton
from src.backend.weekly_routine import load_preferences, save_preferences


def product(identifier, *ingredients):
    return {"id": identifier, "name": identifier, "category": "serum", "ingredient_ids": list(ingredients)}


class GuidanceTest(unittest.TestCase):
    def setUp(self):
        self.catalog = load_catalog()
        self.guidance = load_guidance(self.catalog)

    def test_real_data_counts_and_types(self):
        self.assertEqual(len(self.guidance), 31)
        self.assertEqual(sum("conditions" in rule for rule in self.catalog["rules"]), 8)
        self.assertEqual(sum(len(i["skin_fit"]) for i in self.catalog["ingredients"]), 13)
        times = [(i["id"], t["time"]) for i in self.catalog["ingredients"] for t in i["preferred_times"]]
        self.assertEqual(times, [("retinol", "pm"), ("retinal", "pm")])

    def test_reference_scopes_and_duplicate_rules(self):
        state = {"skin_type": "dehydrated_oily", "products": []}
        self.assertEqual(len(find_guidance(state, self.guidance)), 3)
        state["products"] = [
            product("A", "retinol", "glycolic-acid"),
            product("B", "hyaluronic-acid"),
            product("C", "dimethicone", "hyaluronic-acid"),
            product("D", "lactic-acid"),
        ]
        result = find_guidance(state, self.guidance)
        by_id = {m["entry"]["id"]: m["product_ids"] for m in result}
        self.assertEqual(by_id["hyaluronic-acid-dimethicone"], ["C"])
        self.assertNotIn("glycolic-lactic-intro", by_id)
        self.assertIn("retinol-lactic-mask", by_id)
        candidate_matches = find_guidance(state, self.guidance, candidate=product("E", "glycerin"))
        self.assertTrue(all(not m["product_ids"] or "E" in m["product_ids"] for m in candidate_matches))
        self.assertNotIn("hyaluronic-acid-dimethicone", {m["entry"]["id"] for m in candidate_matches})

    def test_guidance_rejects_bad_scope_and_unknown_ingredient(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "guidance.json"
            for update, message in (
                ({"ingredient_ids": ["not-registered", "retinol"]}, "unknown ingredient ID"),
                ({"scope": "within_product"}, "covered_by_rule"),
                ({"sources": [{"title": "source", "url": "http://example.com"}]}, "HTTPS URL"),
            ):
                with self.subTest(update=update):
                    path.write_text(json.dumps([dict(self.guidance[0], **update)]), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, message):
                        load_guidance(self.catalog, Path(directory))

    def test_condition_round_trip_without_purchase_or_routine_constraint(self):
        old = dict(self.catalog, rules=[r for r in self.catalog["rules"] if "conditions" not in r])
        state = {"skin_type": "oily", "products": [product("A", "glycolic-acid")]}
        candidate = product("B", "lactic-acid")
        combined = dict(state, products=state["products"] + [candidate])
        analysis = analyze_products(combined, self.catalog)
        match = analysis["pairs"]["matches"][0]
        self.assertIn("conditions", match["rule"])
        self.assertEqual(match["rule"], self.catalog["rules"][4])
        self.assertEqual(
            build_routine(combined["products"], analysis, self.catalog),
            build_routine(combined["products"], analyze_products(combined, old), old),
        )
        self.assertEqual(simulate_purchase(state, candidate, self.catalog)["summary"], "insufficient_data")
        mixed = simulate_purchase(state, product("C", "lactic-acid", "retinol"), self.catalog)
        self.assertEqual(mixed["summary"], "conditional")
        self.assertEqual(sum("conditions" in m["rule"] for m in mixed["pairs"]["matches"]), 1)


def widgets(parent):
    for child in parent.winfo_children():
        yield child
        yield from widgets(child)


class GuidanceGuiTest(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"tkinter display unavailable: {error}")
        self.addCleanup(self.root.destroy)
        self.root.withdraw()
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "my_products.json"

    def click(self, parent, label):
        button = next(w for w in widgets(parent) if isinstance(w, tk.Button) and w.cget("text") == label)
        self.assertNotEqual(str(button.cget("state")), "disabled")
        button.invoke()
        self.root.update()

    def text(self, parent):
        return "\n".join(
            w.cget("text") for w in widgets(parent) if isinstance(w, (tk.Label, tk.Button))
        )

    def test_real_tabs_surface_conditions_and_invalidate_preview(self):
        catalog = load_catalog()
        state = set_skin_type({"skin_type": None, "products": []}, "dehydrated_oily", save_path=self.path)
        for item in (product("피부 관리 A", "glycolic-acid"), product("피부 관리 B", "lactic-acid")):
            state = add_product(state, item, catalog, save_path=self.path)
        before = self.path.read_bytes()
        app = SkinMatchApp(self.root, save_path=self.path)
        self.root.deiconify()
        self.root.update()
        vanity, analysis, purchase = (app.notebook.nametowidget(name) for name in app.notebook.tabs())
        app.notebook.select(analysis)
        self.click(analysis, "분석하기")
        self.assertIn("주의 · 조건 확인", self.text(analysis))
        self.assertIn("가벼운 보습제 선택", self.text(analysis))
        filter_button = next(
            w for w in widgets(analysis) if isinstance(w, ttk.Button) and w.cget("text") == "주의 조합만"
        )
        filter_button.invoke()
        self.root.update()
        self.assertIn("조합 판정 목록 (1건", self.text(analysis))
        self.assertIn("주의 · 조건 확인", self.text(analysis))
        app.notebook.select(purchase)
        name, search = [w for w in widgets(purchase) if type(w) is tk.Entry]
        name.insert(0, "비타민 C 후보")
        next(w for w in widgets(purchase) if isinstance(w, ttk.Combobox)).current(1)
        search.insert(0, "아스코르브산")
        self.root.update()
        self.click(purchase, "☐ 아스코르브산")
        self.click(purchase, "시뮬레이션")
        contents = self.text(purchase)
        self.assertIn("판단 근거 부족", contents)
        self.assertIn("사용 조건 확인 1건", contents)
        self.assertIn("아스코르브산 세럼", contents)
        self.click(purchase, "전체 상세 보기")
        details = next(w for w in widgets(self.root) if isinstance(w, tk.Toplevel))
        detail_text = next(w for w in widgets(details) if isinstance(w, tk.Text)).get("1.0", "end")
        self.assertIn("적용 조건:", detail_text)
        self.assertIn("https://health.clevelandclinic.org/glycolic-acid", detail_text)
        self.assertNotIn("글라이콜릭산과 비타민 C 세럼 도입", detail_text)
        details.destroy()
        self.assertEqual(self.path.read_bytes(), before)
        name.insert("end", " 수정")
        self.root.update()
        self.assertNotIn("사용 조건 확인 1건", self.text(purchase))
        self.click(purchase, "시뮬레이션")
        with patch("src.backend.storage.os.replace", side_effect=OSError("test replace failure")):
            self.click(purchase, "구매 확정")
        self.assertEqual(self.path.read_bytes(), before)
        self.assertIn("사용 조건 확인 1건", self.text(purchase))

        removed = state["products"][1]["id"]
        save_preferences({removed: {"time": "pm"}}, self.path)
        app.notebook.select(vanity)
        self.root.update()
        card = next(w for w in widgets(vanity) if getattr(w, "product_id", None) == removed)
        card.event_generate("<Button-1>")
        self.root.update()
        delete = next(w for w in widgets(vanity) if isinstance(w, _RoundButton) and w.text == "선택 삭제")
        self.assertTrue(delete.enabled)
        with patch("src.frontend.vanity_tab.messagebox.askyesno", return_value=True):
            with patch("src.backend.storage.os.replace", side_effect=OSError("test replace failure")):
                delete.invoke()
            self.assertEqual(self.path.read_bytes(), before)
            self.assertIn("사용 조건 확인 1건", self.text(purchase))
            delete.invoke()
        self.root.update()
        self.assertNotIn(removed, [p["id"] for p in app.app_state.get_state()["products"]])
        self.assertNotIn("사용 조건 확인 1건", self.text(purchase))
        self.assertNotIn("조합 판정 목록", self.text(analysis))
        self.assertEqual(load_preferences(self.path), {removed: {"time": "pm"}})
        app.notebook.select(purchase)
        self.click(purchase, "시뮬레이션")
        self.click(purchase, "구매 확정")
        self.assertEqual(len(load_user_state(save_path=self.path)["products"]), 2)

    def test_missing_guidance_does_not_stop_app(self):
        with patch("src.frontend.app.load_guidance", side_effect=FileNotFoundError), patch(
            "src.frontend.app.messagebox.showwarning"
        ) as warning:
            app = SkinMatchApp(self.root, save_path=self.path)
        self.assertEqual(len(app.notebook.tabs()), 3)
        warning.assert_called_once()
