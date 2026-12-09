import unittest
from copy import deepcopy

from src.backend.analysis import analyze_products
from src.backend.catalog import load_catalog


SOURCE = "Mock 전용"
EMPTY_PAIRS = {"matches": [], "unruled_pairs": [], "unknown_combinations": []}
EMPTY_SKIN = {"product_fits": [], "recommended_ids": []}


def ingredient(suffix, status=None, reason="테스트 전용 근거", skin_type="dry"):
    return {
        "id": f"demo-{suffix}",
        "name": f"테스트 전용 {suffix.upper()}",
        "category": "예시",
        "preferred_times": [],
        "skin_fit": {} if status is None else {
            skin_type: {"status": status, "reason": reason, "source": SOURCE}
        },
    }


def rule(first, second, level="conflict"):
    return {
        "pair": [f"demo-{first}", f"demo-{second}"], "level": level,
        "reason": "테스트 전용 충돌", "fix": "테스트 전용 안내", "source": SOURCE,
    }


def user_state(*products, skin_type="dry"):
    return {
        "skin_type": skin_type,
        "products": [
            {"id": identifier, "name": f"가상 제품 {identifier}", "category": "serum",
             "ingredient_ids": list(ids)}
            for identifier, ids in products
        ],
    }


def unknown(left, right, first, second):
    return {"product_ids": [left, right], "ingredient_ids": [f"demo-{first}", f"demo-{second}"]}


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        self.rule = rule("b", "a")
        self.catalog = {
            "ingredients": [
                ingredient("a", "recommended"),
                ingredient("b", "unsuitable", "가상 부적합 근거"),
                ingredient("c"),
                ingredient("e", "neutral"),
                ingredient("f", "recommended"),
            ],
            "rules": [self.rule],
        }
        self.state = user_state(
            ("p1", ["demo-a", "demo-b", "demo-c"]),
            ("p2", ["demo-b", "demo-a"]),
            ("p3", ["demo-e"]),
        )
        self.state["products"][2]["category"] = "cream"
        self.p1_fit = {
            "product_id": "p1", "status": "unsuitable",
            "reasons": ["테스트 전용 B: 가상 부적합 근거", "테스트 전용 C: 건성 판단 정보 부족"],
        }

    def test_official_mock_expected_result(self):
        expected = {
            "pairs": {
                "matches": [{"product_ids": ["p1", "p2"], "rule": self.rule}],
                "unruled_pairs": [["p1", "p3"], ["p2", "p3"]],
                "unknown_combinations": [
                    unknown("p1", "p2", "a", "a"), unknown("p1", "p2", "b", "b"),
                    unknown("p1", "p2", "c", "b"), unknown("p1", "p2", "c", "a"),
                    unknown("p1", "p3", "a", "e"), unknown("p1", "p3", "b", "e"),
                    unknown("p1", "p3", "c", "e"), unknown("p2", "p3", "b", "e"),
                    unknown("p2", "p3", "a", "e"),
                ],
            },
            "skin": {
                "product_fits": [
                    self.p1_fit,
                    {"product_id": "p2", "status": "unsuitable",
                     "reasons": ["테스트 전용 B: 가상 부적합 근거"]},
                    {"product_id": "p3", "status": "no_flag", "reasons": []},
                ],
                "recommended_ids": ["demo-f"],
            },
        }
        self.assertEqual(analyze_products(self.state, self.catalog), expected)
        self.assertEqual(
            analyze_products(dict(self.state, skin_type=None), self.catalog),
            {"pairs": expected["pairs"], "skin": EMPTY_SKIN},
        )

    def test_empty_single_and_no_skin_results(self):
        for size, skin_type, fits, recommendations in (
            (0, "dry", [], ["demo-a", "demo-f"]),
            (1, "dry", [self.p1_fit], ["demo-f"]),
            (0, None, [], []),
            (1, None, [], []),
        ):
            with self.subTest(size=size, skin_type=skin_type):
                state = dict(self.state, products=self.state["products"][:size], skin_type=skin_type)
                self.assertEqual(
                    analyze_products(state, self.catalog),
                    {"pairs": EMPTY_PAIRS,
                     "skin": {"product_fits": fits, "recommended_ids": recommendations}},
                )

    def test_order_and_repeated_rules_across_product_pairs(self):
        conflict_ae = rule("e", "a")
        conflict_ab = self.rule
        caution_at = rule("a", "f", "caution")
        self.catalog["rules"] = [caution_at, conflict_ae, conflict_ab]
        state = user_state(
            ("z", ["demo-a"]), ("m", ["demo-e", "demo-f", "demo-b"]),
            ("a", ["demo-b", "demo-a"]),
        )
        before = deepcopy((state, self.catalog))
        result = analyze_products(state, self.catalog)
        expected = [
            (["m", "a"], conflict_ab), (["m", "a"], conflict_ae),
            (["z", "a"], conflict_ab),
            (["z", "m"], conflict_ab), (["z", "m"], conflict_ae),
            (["m", "a"], caution_at), (["z", "m"], caution_at),
        ]
        self.assertEqual(result["pairs"]["matches"], [
            {"product_ids": pair, "rule": r} for pair, r in expected
        ])
        self.assertEqual(result["pairs"]["unruled_pairs"], [])
        self.assertEqual([f["product_id"] for f in result["skin"]["product_fits"]], ["z", "m", "a"])
        self.assertEqual(result["skin"]["product_fits"][0]["status"], "no_flag")
        self.assertEqual(analyze_products(state, self.catalog), result)
        result["pairs"]["matches"][0]["rule"]["pair"].reverse()
        result["pairs"]["matches"][0]["rule"]["reason"] = "변경"
        result["pairs"]["matches"][0]["product_ids"].clear()
        self.assertEqual((state, self.catalog), before)
        self.assertEqual(result["pairs"]["matches"][2]["rule"], conflict_ab)
        self.assertEqual(result["pairs"]["matches"][1]["product_ids"], ["m", "a"])

    def test_unruled_pairs_preserve_each_product_ingredient_orientation(self):
        self.catalog["rules"] = []
        state = user_state(("p2", ["demo-b", "demo-a"]), ("p1", ["demo-a", "demo-b"]))
        self.assertEqual(analyze_products(state, self.catalog)["pairs"], {
            "matches": [],
            "unruled_pairs": [["p2", "p1"]],
            "unknown_combinations": [
                unknown("p2", "p1", "b", "a"), unknown("p2", "p1", "b", "b"),
                unknown("p2", "p1", "a", "a"), unknown("p2", "p1", "a", "b"),
            ],
        })

    def test_skin_status_priority_and_reason_order(self):
        self.catalog["ingredients"] += [
            ingredient("g", "unsuitable", "또 다른 가상 근거"), ingredient("h"),
        ]
        for ids, status, reasons in (
            ("a", "no_flag", []), ("e", "no_flag", []), ("ae", "no_flag", []),
            ("ac", "unknown", ["테스트 전용 C: 건성 판단 정보 부족"]),
            ("c", "unknown", ["테스트 전용 C: 건성 판단 정보 부족"]),
            ("ba", "unsuitable", ["테스트 전용 B: 가상 부적합 근거"]),
            ("hcbg", "unsuitable", [
                "테스트 전용 B: 가상 부적합 근거", "테스트 전용 G: 또 다른 가상 근거",
                "테스트 전용 H: 건성 판단 정보 부족", "테스트 전용 C: 건성 판단 정보 부족",
            ]),
        ):
            with self.subTest(ids=ids):
                state = user_state(("p1", [f"demo-{i}" for i in ids]))
                self.assertEqual(analyze_products(state, self.catalog)["skin"]["product_fits"], [
                    {"product_id": "p1", "status": status, "reasons": reasons}
                ])

    def test_each_skin_type_selects_its_own_recommendations(self):
        labels = ("dry", "oily", "combination", "dehydrated_oily", "sensitive")
        catalog = {"ingredients": [
            ingredient(str(i), "recommended", skin_type=label) for i, label in enumerate(labels)
        ], "rules": []}
        for i, label in enumerate(labels):
            with self.subTest(label=label):
                state = user_state(("p1", [f"demo-{(i + 1) % len(labels)}"]), skin_type=label)
                skin = analyze_products(state, catalog)["skin"]
                self.assertEqual(skin["recommended_ids"], [f"demo-{i}"])
                self.assertEqual(skin["product_fits"][0]["status"], "unknown")

    def test_recommendation_order_duplicates_and_no_combination_filter(self):
        self.catalog["ingredients"].insert(0, ingredient("z", "recommended"))
        self.catalog["rules"].append(rule("z", "a"))
        held = user_state(("p1", ["demo-a"]), ("p2", ["demo-a"]))
        self.assertEqual(analyze_products(held, self.catalog)["skin"]["recommended_ids"],
                         ["demo-z", "demo-f"])
        all_held = user_state(("p1", ["demo-a", "demo-z", "demo-f"]))
        self.assertEqual(analyze_products(all_held, self.catalog)["skin"]["recommended_ids"], [])
        self.assertEqual(
            analyze_products(dict(held, skin_type="sensitive"), self.catalog)["skin"]["recommended_ids"],
            [],
        )

    def test_invalid_state_is_rejected_without_mutation(self):
        p = self.state["products"][0]
        for state, message in (
            ([], "state: expected an object"),
            ({"products": []}, "missing field 'skin_type'"),
            ({"skin_type": "dry"}, "missing field 'products'"),
            (dict(self.state, skin_type="invalid"), "unknown skin type"),
            (dict(self.state, skin_type=[]), "unknown skin type"),
            (dict(self.state, products={}), "products: expected an array"),
            (dict(self.state, products=[None]), "expected an object"),
            (dict(self.state, products=[{"id": "x"}]), "missing field 'name'"),
            (dict(self.state, products=[dict(p, category=9)]), "category: expected"),
            (dict(self.state, products=[p, p]), "duplicate product ID"),
            (dict(self.state, products=[dict(p, ingredient_ids=[])]), "nonempty array"),
            (dict(self.state, products=[dict(p, ingredient_ids="demo-a")]), "nonempty array"),
            (dict(self.state, products=[dict(p, ingredient_ids=[None])]), "nonempty string"),
            (dict(self.state, products=[dict(p, ingredient_ids=["demo-a", "demo-a"])]), "duplicate ingredient ID"),
            (user_state(("p1", ["demo-missing"]), skin_type=None), "unknown ingredient ID"),
        ):
            with self.subTest(message=message, state=state):
                before = deepcopy((state, self.catalog))
                with self.assertRaisesRegex(ValueError, message):
                    analyze_products(state, self.catalog)
                self.assertEqual((state, self.catalog), before)

    def test_invalid_catalog_is_rejected_without_mutation(self):
        ingredients = self.catalog["ingredients"]
        for catalog, message in (
            (None, "catalog: expected an object"),
            ({"ingredients": ingredients}, "missing field 'rules'"),
            (dict(self.catalog, ingredients=[]), "ingredients: expected a nonempty array"),
            (dict(self.catalog, rules={}), "rules: expected an array"),
            (dict(self.catalog, ingredients=[None]), "expected an object"),
            (dict(self.catalog, ingredients=[dict(ingredients[0], skin_fit=[])]), "skin_fit: expected an object"),
            (dict(self.catalog, ingredients=[ingredient("a", "unknown")]), "unknown fit status"),
            (dict(self.catalog, ingredients=[ingredients[0], ingredients[0]]), "duplicate ingredient ID"),
            (dict(self.catalog, rules=[dict(self.rule, pair={"demo-a": "demo-b"})]), "expected two ingredient IDs"),
            (dict(self.catalog, rules=[dict(self.rule, pair=["demo-a", None])]), "nonempty string"),
            (dict(self.catalog, rules=[dict(self.rule, level=[])]), "level: expected"),
            (dict(self.catalog, rules=[rule("a", "a")]), "self-reference"),
            (dict(self.catalog, rules=[rule("a", "missing")]), "unknown ingredient ID"),
            (dict(self.catalog, rules=[self.rule, rule("a", "b")]), "duplicate rule"),
        ):
            with self.subTest(message=message):
                before = deepcopy((self.state, catalog))
                with self.assertRaisesRegex(ValueError, message):
                    analyze_products(self.state, catalog)
                self.assertEqual((self.state, catalog), before)

    def test_real_catalog_rule_pairs_and_metadata(self):
        catalog = load_catalog()
        self.assertEqual((len(catalog["ingredients"]), len(catalog["rules"])), (33, 11))
        indexed_rules = {frozenset(r["pair"]): r for r in catalog["rules"]}
        for first, second in (
            ("retinol", "salicylic-acid"),
            ("retinol", "glycolic-acid"),
            ("salicylic-acid", "glycolic-acid"),
        ):
            with self.subTest(first=first, second=second):
                state = user_state(("p1", [first]), ("p2", [second]))
                rule_data = indexed_rules[frozenset((first, second))]
                self.assertEqual(rule_data["level"], "caution")
                self.assertNotIn("conditions", rule_data)
                self.assertEqual(analyze_products(state, catalog)["pairs"], {
                    "matches": [{"product_ids": ["p1", "p2"], "rule": rule_data}],
                    "unruled_pairs": [], "unknown_combinations": [],
                })

    def test_real_catalog_partial_match_skin_recommendations_and_no_skin(self):
        catalog = load_catalog()
        state = user_state(("p1", ["retinol", "glycerin"]), ("p2", ["salicylic-acid"]))
        before = deepcopy((state, catalog))
        result = analyze_products(state, catalog)
        self.assertEqual(result["pairs"]["unknown_combinations"], [
            {"product_ids": ["p1", "p2"], "ingredient_ids": ["glycerin", "salicylic-acid"]}
        ])
        self.assertEqual(len(result["pairs"]["matches"]), 1)
        self.assertEqual(result["pairs"]["unruled_pairs"], [])
        self.assertEqual([fit["status"] for fit in result["skin"]["product_fits"]], ["unknown", "unknown"])
        self.assertEqual(result["skin"]["recommended_ids"], [
            "hyaluronic-acid", "dimethicone", "colloidal-oatmeal",
            "petrolatum", "mineral-oil", "shea-butter",
        ])
        glycerin = user_state(("p1", ["glycerin"]))
        self.assertEqual(analyze_products(glycerin, catalog)["skin"]["product_fits"], [
            {"product_id": "p1", "status": "no_flag", "reasons": []}
        ])
        self.assertEqual(
            analyze_products(dict(state, skin_type="dehydrated_oily"), catalog)["skin"]["recommended_ids"],
            [],
        )
        self.assertEqual(analyze_products(dict(state, skin_type=None), catalog),
                         {"pairs": result["pairs"], "skin": EMPTY_SKIN})
        self.assertEqual((state, catalog), before)


if __name__ == "__main__":
    unittest.main()
