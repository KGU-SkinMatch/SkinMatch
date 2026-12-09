import unittest

from src.frontend.analysis_tab import _format_routine_preview, _format_routine_rows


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
