import unittest

from src.frontend.analysis_tab import _build_matrix_model, _build_pair_cards, _format_routine_preview, _format_routine_rows


class MatrixDisplayTest(unittest.TestCase):
    def test_warn_filter_prioritization_and_guidance_cell(self):
        products = [{"id": pid} for pid in "abcd"]
        pairs = {"matches": [
            {"product_ids": ["b", "c"], "rule": {"level": "caution"}},
            {"product_ids": ["c", "d"], "rule": {"level": "caution", "conditions": "도입기"}},
        ]}
        model = _build_matrix_model(products, pairs, {frozenset("ab")})
        self.assertEqual([item["id"] for item in model["products"]], list("bcda"))
        self.assertEqual(model["cells"]["a", "b"], ("미확인\n참고 안내", "guide"))
        self.assertEqual(model["cells"]["d", "c"], ("주의 · 조건 확인", "warn"))
        filtered = _build_matrix_model(products, pairs, caution_only=True)
        self.assertEqual([item["id"] for item in filtered["products"]], list("bcd"))
        self.assertEqual(filtered["cells"]["b", "d"], ("", "diag"))
        self.assertEqual(_build_matrix_model(products, {}, caution_only=True)["products"], [])

    def test_cards_preserve_long_names_and_condition_text(self):
        name = "긴 제품명 " * 10
        condition = "사용 조건을 확인하세요. " * 6
        cards = _build_pair_cards({"matches": [{
            "product_ids": ["a", "b"],
            "rule": {"level": "caution", "conditions": condition},
        }]}, {"a": name, "b": name}, {}, set())
        self.assertEqual(cards[0]["title"], f"{name} × {name}")
        self.assertEqual(cards[0]["solution"], condition)


class RoutineDisplayTest(unittest.TestCase):
    def test_undated_slots_show_their_time_and_order_without_weekday_rows(self):
        routine = {"slots": [
            {"days": [], "time": "am", "product_ids": ["a", "b"]},
            {"days": [], "time": "pm", "product_ids": ["b"]},
        ]}

        self.assertEqual(
            _format_routine_rows(routine, {"a": "제품 A", "b": "제품 B"}),
            [("요일 구분 없음", "1. 제품 A → 2. 제품 B", "1. 제품 B")],
        )

    def test_undated_slot_stays_separate_from_nonconsecutive_weekdays(self):
        routine = {"slots": [
            {"days": [], "time": "am", "product_ids": ["a"]},
            {"days": ["mon", "wed", "fri"], "time": "pm", "product_ids": ["b"]},
        ]}

        rows = _format_routine_rows(routine, {"a": "제품 A", "b": "제품 B"})
        self.assertEqual(rows[0], ("요일 구분 없음", "1. 제품 A", "배치 없음"))
        self.assertTrue(all(am == "배치 없음" for _, am, _ in rows[1:]))
        self.assertEqual([day for day, _, pm in rows[1:] if pm == "1. 제품 B"], ["월", "수", "금"])
        self.assertEqual(
            _format_routine_preview(routine, {"a": "제품 A", "b": "제품 B"}),
            ("1. 제품 A", "[월, 수, 금] 1. 제품 B"),
        )
