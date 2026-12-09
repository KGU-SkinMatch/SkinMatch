import unittest

from src.backend.routine import build_routine

CATALOG = {"ingredients": [
    {"id": "a", "name": "A", "category": "test", "preferred_times": [
        {"time": "am", "source": "test"}, {"time": "pm", "source": "test"}], "skin_fit": {}},
    {"id": "p", "name": "P", "category": "test", "preferred_times": [
        {"time": "pm", "source": "test"}], "skin_fit": {}},
    {"id": "none", "name": "정보 없음", "category": "test", "preferred_times": [], "skin_fit": {}},
]}
PRODUCTS = [
    {"id": "p1", "name": "제품 A", "category": "serum", "ingredient_ids": ["a"]},
    {"id": "p2", "name": "제품 P", "category": "cream", "ingredient_ids": ["p"]},
]
EMPTY_ANALYSIS = {"pairs": {"matches": [], "unruled_pairs": [], "unknown_combinations": []},
                  "skin": {"product_fits": [], "recommended_ids": []}}


class RoutineTest(unittest.TestCase):
    def test_returns_contract_shape(self):
        result = build_routine(PRODUCTS, EMPTY_ANALYSIS, CATALOG)
        self.assertEqual(set(result), {"slots", "unplaced_ids", "notes"})
        self.assertEqual(result["slots"][0]["time"], "am")
        self.assertEqual(result["slots"][1]["time"], "pm")
        self.assertEqual(result["slots"][0]["days"], [])

    def test_empty_products(self):
        self.assertEqual(build_routine([], EMPTY_ANALYSIS, CATALOG)["slots"], [])

    def test_missing_time_evidence_defaults_to_both_slots(self):
        product = {"id": "p3", "name": "미정 제품", "category": "serum", "ingredient_ids": ["none"]}
        result = build_routine([product], EMPTY_ANALYSIS, CATALOG)
        self.assertEqual([slot["time"] for slot in result["slots"]], ["am", "pm"])
        self.assertTrue(any("하루 두 번 사용 권장이 아닙니다" in note for note in result["notes"]))

    def test_conflict_products_are_separated(self):
        products = [
            {"id": "p1", "name": "A", "category": "serum", "ingredient_ids": ["a"]},
            {"id": "p2", "name": "B", "category": "serum", "ingredient_ids": ["a"]},
        ]
        analysis = {"pairs": {"matches": [
            {"product_ids": ["p1", "p2"], "rule": {"pair": ["a", "p"], "level": "conflict",
             "reason": "test", "fix": "test", "source": "test"}}
        ], "unruled_pairs": [], "unknown_combinations": []}}
        result = build_routine(products, analysis, CATALOG)
        self.assertEqual(len(result["slots"]), 2)

    def test_conflict_with_fixed_time_places_both_products_in_either_input_order(self):
        flexible, fixed = PRODUCTS
        catalog = {"ingredients": [
            CATALOG["ingredients"][0],
            {"id": "p", "preferred_times": [{"time": "am", "source": "test"}]},
        ]}
        analysis = {"pairs": {"matches": [
            {"product_ids": ["p1", "p2"], "rule": {"level": "conflict"}}
        ]}}
        for products in ([flexible, fixed], [fixed, flexible]):
            with self.subTest(first=products[0]["id"]):
                result = build_routine(products, analysis, catalog)
                self.assertEqual(result["unplaced_ids"], [])
                self.assertEqual(
                    {slot["time"]: slot["product_ids"] for slot in result["slots"]},
                    {"am": ["p2"], "pm": ["p1"]},
                )

    def test_conflict_search_can_reassign_previously_placed_products(self):
        products = [
            {"id": item, "name": item, "category": "serum", "ingredient_ids": ["a"]}
            for item in ("a", "b", "c", "d")
        ]
        analysis = {"pairs": {"matches": [
            {"product_ids": list(pair), "rule": {"level": "conflict"}}
            for pair in (("a", "c"), ("c", "d"), ("d", "b"))
        ]}}
        result = build_routine(products, analysis, CATALOG)
        self.assertEqual(result["unplaced_ids"], [])
        self.assertEqual(
            {slot["time"]: slot["product_ids"] for slot in result["slots"]},
            {"am": ["b", "c"], "pm": ["a", "d"]},
        )

    def test_caution_is_not_silently_treated_as_hard_conflict(self):
        products = [
            {"id": "p1", "name": "A", "category": "serum", "ingredient_ids": ["p"]},
            {"id": "p2", "name": "B", "category": "serum", "ingredient_ids": ["p"]},
        ]
        analysis = {"pairs": {"matches": [
            {"product_ids": ["p1", "p2"], "rule": {"pair": ["a", "p"], "level": "caution",
             "reason": "test", "fix": "test", "source": "test"}}
        ], "unruled_pairs": [], "unknown_combinations": []}}
        result = build_routine(products, analysis, CATALOG)
        self.assertEqual(len(result["slots"]), 1)
        self.assertEqual(result["unplaced_ids"], [])
        self.assertTrue(any("안내만 표시" in note for note in result["notes"]))

    def test_partial_time_evidence_uses_only_confirmed_times(self):
        product = {"id": "mixed", "name": "혼합 제품", "category": "serum", "ingredient_ids": ["a", "none"]}
        result = build_routine([product], EMPTY_ANALYSIS, CATALOG)
        self.assertEqual([slot["time"] for slot in result["slots"]], ["am"])
        self.assertFalse(result["unplaced_ids"])

    def test_empty_ingredient_list_is_reported_not_type_error(self):
        product = {"id": "empty", "name": "빈 제품", "category": "serum", "ingredient_ids": []}
        result = build_routine([product], EMPTY_ANALYSIS, CATALOG)
        self.assertEqual(result["unplaced_ids"], ["empty"])

    def test_retinol_salicylic_caution_is_separated_when_possible(self):
        catalog = {"ingredients": [
            {"id": "retinol", "preferred_times": [{"time": "am", "source": "test"}, {"time": "pm", "source": "test"}]},
            {"id": "salicylic-acid", "preferred_times": [{"time": "am", "source": "test"}, {"time": "pm", "source": "test"}]},
        ]}
        products = [
            {"id": "r", "name": "레티놀", "category": "serum", "ingredient_ids": ["retinol"]},
            {"id": "s", "name": "살리실산", "category": "serum", "ingredient_ids": ["salicylic-acid"]},
        ]
        analysis = {"pairs": {"matches": [{"product_ids": ["r", "s"], "rule": {"pair": ["retinol", "salicylic-acid"], "level": "caution", "reason": "test", "fix": "test", "source": "test"}}]}}
        result = build_routine(products, analysis, catalog)
        self.assertEqual(len(result["slots"]), 2)

    def test_glycolic_retinol_caution_does_not_assign_days(self):
        catalog = {"ingredients": [
            {"id": "glycolic-acid", "preferred_times": [{"time": "am", "source": "test"}]},
            {"id": "retinol", "preferred_times": [{"time": "am", "source": "test"}]},
        ]}
        products = [
            {"id": "g", "name": "글라이콜릭", "category": "serum", "ingredient_ids": ["glycolic-acid"]},
            {"id": "r", "name": "레티놀", "category": "serum", "ingredient_ids": ["retinol"]},
        ]
        analysis = {"pairs": {"matches": [{"product_ids": ["g", "r"], "rule": {"pair": ["glycolic-acid", "retinol"], "level": "caution", "reason": "test", "fix": "test", "source": "test"}}]}}
        result = build_routine(products, analysis, catalog)
        self.assertEqual(result["slots"][0]["days"], [])
        self.assertTrue(any("요일·빈도 근거가 없어" in note for note in result["notes"]))


if __name__ == "__main__":
    unittest.main()
