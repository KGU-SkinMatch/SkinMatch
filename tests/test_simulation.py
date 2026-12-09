import sys
import types
import unittest
from unittest.mock import patch

from src.backend.simulation import simulate_purchase

CATALOG = {"ingredients": [
    {"id": "a", "name": "A", "category": "test",
     "preferred_times": [{"time": "am", "source": "test"}],
     "skin_fit": {"dry": {"status": "neutral", "reason": "test", "source": "test"}}}
]}
STATE = {"skin_type": "dry", "products": []}
CANDIDATE = {"name": "후보 제품", "category": "serum", "ingredient_ids": ["a"]}


def fake_analyze(state, catalog):
    candidate = state["products"][-1] if state["products"] else None
    fits = [] if candidate is None else [{"product_id": candidate["id"], "status": "no_flag", "reasons": []}]
    return {
        "pairs": {"matches": [], "unruled_pairs": [], "unknown_combinations": []},
        "skin": {"product_fits": fits, "recommended_ids": []},
    }


class SimulationTest(unittest.TestCase):
    def test_result_matches_contract(self):
        fake_module = types.ModuleType("src.backend.analysis")
        fake_module.analyze_products = fake_analyze
        with patch.dict(sys.modules, {"src.backend.analysis": fake_module}):
            result = simulate_purchase(STATE, CANDIDATE, CATALOG)
        self.assertEqual(set(result), {"candidate", "pairs", "skin_fit", "placements", "summary", "notes"})
        self.assertEqual(result["skin_fit"]["status"], "no_flag")
        self.assertEqual(result["summary"], "insufficient_data")
        self.assertEqual(result["placements"][0]["time"], "am")

    def test_requires_skin_type(self):
        with self.assertRaises(ValueError):
            simulate_purchase({"skin_type": None, "products": []}, CANDIDATE, CATALOG)

    def test_original_state_unchanged(self):
        fake_module = types.ModuleType("src.backend.analysis")
        fake_module.analyze_products = fake_analyze
        with patch.dict(sys.modules, {"src.backend.analysis": fake_module}):
            simulate_purchase(STATE, CANDIDATE, CATALOG)
        self.assertEqual(STATE, {"skin_type": "dry", "products": []})

    def test_same_product_name_is_allowed_because_id_is_identity(self):
        state = {"skin_type": "dry", "products": [
            {"id": "old", "name": "후보 제품", "category": "serum", "ingredient_ids": ["a"]}
        ]}
        fake_module = types.ModuleType("src.backend.analysis")
        fake_module.analyze_products = fake_analyze
        with patch.dict(sys.modules, {"src.backend.analysis": fake_module}):
            result = simulate_purchase(state, CANDIDATE, CATALOG)
        self.assertNotEqual(result["candidate"]["id"], "old")

    def test_candidate_caution_has_conditional_priority_over_unknown_skin_fit(self):
        def analyze(state, catalog):
            candidate = state["products"][-1] if state["products"] else None
            matches = [] if candidate is None else [{
                "product_ids": ["old", candidate["id"]],
                "rule": {"pair": ["a", "b"], "level": "caution", "reason": "주의", "fix": "안내", "source": "test"},
            }]
            fits = [] if candidate is None else [{"product_id": candidate["id"], "status": "unknown", "reasons": ["피부 정보 부족"]}]
            return {"pairs": {"matches": matches, "unruled_pairs": [], "unknown_combinations": []},
                    "skin": {"product_fits": fits, "recommended_ids": []}}
        fake_module = types.ModuleType("src.backend.analysis")
        fake_module.analyze_products = analyze
        with patch.dict(sys.modules, {"src.backend.analysis": fake_module}):
            result = simulate_purchase(STATE, CANDIDATE, CATALOG)
        self.assertEqual(result["summary"], "conditional")

    def test_existing_product_findings_are_notes_not_candidate_pairs(self):
        state = {"skin_type": "dry", "products": [
            {"id": "old1", "name": "기존1", "category": "serum", "ingredient_ids": ["a"]},
            {"id": "old2", "name": "기존2", "category": "cream", "ingredient_ids": ["a"]},
        ]}
        def analyze(input_state, catalog):
            products = input_state["products"]
            matches = []
            if len(products) == 2 and products[0]["id"] == "old1":
                matches = [{"product_ids": ["old1", "old2"], "rule": {
                    "pair": ["a", "b"], "level": "conflict", "reason": "기존 충돌", "fix": "분리", "source": "test"}}]
            candidate = products[-1] if products else None
            fits = [] if candidate is None else [{"product_id": candidate["id"], "status": "no_flag", "reasons": []}]
            return {"pairs": {"matches": matches, "unruled_pairs": [], "unknown_combinations": []},
                    "skin": {"product_fits": fits, "recommended_ids": []}}
        fake_module = types.ModuleType("src.backend.analysis")
        fake_module.analyze_products = analyze
        with patch.dict(sys.modules, {"src.backend.analysis": fake_module}):
            result = simulate_purchase(state, CANDIDATE, CATALOG)
        self.assertEqual(result["pairs"]["matches"], [])
        self.assertTrue(any("기존 보유 제품 간 결과" in note for note in result["notes"]))

    def test_routine_notes_do_not_match_other_products_by_name(self):
        catalog = {
            "ingredients": CATALOG["ingredients"] + [
                {"id": "b", "name": "B", "category": "test",
                 "preferred_times": [], "skin_fit": {}},
            ],
            "rules": [],
        }
        for name in (CANDIDATE["name"], CANDIDATE["name"] + " 더블"):
            with self.subTest(existing_name=name):
                state = {"skin_type": "dry", "products": [
                    {"id": "old", "name": name, "category": "serum",
                     "ingredient_ids": ["b"]},
                ]}
                result = simulate_purchase(state, CANDIDATE, catalog)
                self.assertFalse(any("기본 배치" in note for note in result["notes"]))
                result = simulate_purchase(
                    state, dict(CANDIDATE, ingredient_ids=["b"]), catalog,
                )
                self.assertEqual(sum("기본 배치" in note for note in result["notes"]), 1)


if __name__ == "__main__":
    unittest.main()
