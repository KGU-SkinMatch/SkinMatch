import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from src.backend import catalog


SOURCE = "테스트 전용"


def ingredient(identifier):
    return {
        "id": identifier,
        "name": f"테스트 전용 성분 {identifier}",
        "category": "테스트 전용",
        "preferred_times": [],
        "skin_fit": {},
    }


def rule(pair, level="caution"):
    return {"pair": pair, "level": level, "reason": SOURCE, "fix": SOURCE, "source": SOURCE}


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.ingredients = self.directory / "ingredients.json"
        self.rules = self.directory / "rules.json"
        self.write(self.ingredients, [ingredient("demo-a"), ingredient("demo-b")])
        self.write(self.rules, [])

    def write(self, path, data):
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def load(self):
        return catalog.load_catalog(self.directory)

    def test_loads_all_supported_values_and_preserves_rule_pair_order(self):
        items = [ingredient(f"demo-{suffix}") for suffix in ("a", "b", "c")]
        items[0]["aliases"] = ["Test A"]
        items[0]["preferred_times"] = [
            {"time": "am", "source": SOURCE},
            {"time": "pm", "source": SOURCE, "conditions": SOURCE},
        ]
        items[0]["skin_fit"] = {
            skin: {"status": status, "reason": SOURCE, "source": SOURCE}
            for skin, status in (
                ("dry", "recommended"),
                ("oily", "unsuitable"),
                ("combination", "neutral"),
                ("dehydrated_oily", "recommended"),
                ("sensitive", "neutral"),
            )
        }
        rules = [rule(["demo-b", "demo-a"], "conflict"), rule(["demo-a", "demo-c"])]
        self.write(self.ingredients, items)
        self.write(self.rules, rules)
        self.assertEqual(self.load(), {"ingredients": items, "rules": rules})

    def test_accepts_empty_rules_and_empty_notes(self):
        self.assertEqual(
            self.load(),
            {"ingredients": [ingredient("demo-a"), ingredient("demo-b")], "rules": []},
        )

    def test_aliases_strip_whitespace_and_preserve_list_contents(self):
        for aliases, expected in (
            ([], []),
            (["Glycerin"], ["Glycerin"]),
            ([" Glycerin "], ["Glycerin"]),
            ([""], [""]),
            ([" "], [""]),
            ([" Glycerin ", " ", "glycerin", "Glycerin"], ["Glycerin", "", "glycerin", "Glycerin"]),
        ):
            with self.subTest(aliases=aliases):
                self.write(self.ingredients, [dict(ingredient("demo-a"), aliases=aliases)])
                self.assertEqual(self.load()["ingredients"][0]["aliases"], expected)

    def test_default_path_is_module_relative_and_can_be_used_without_argument(self):
        self.assertEqual(
            catalog._CONTENT_DIR,
            Path(catalog.__file__).resolve().parents[2] / "data" / "content",
        )
        with patch.object(catalog, "_CONTENT_DIR", self.directory):
            self.assertEqual(catalog.load_catalog(), self.load())

    def test_strips_text_without_rewriting_files(self):
        item = ingredient("demo-a")
        item["name"] = "  테스트 전용  "
        self.write(self.ingredients, [item])
        before = self.ingredients.read_bytes(), self.rules.read_bytes()
        self.assertEqual(self.load()["ingredients"][0]["name"], SOURCE)
        self.assertEqual((self.ingredients.read_bytes(), self.rules.read_bytes()), before)

    def test_missing_files_keep_oserror_contract(self):
        self.rules.unlink()
        with self.assertRaises(FileNotFoundError) as error:
            self.load()
        self.assertEqual(Path(error.exception.filename), self.rules)
        self.ingredients.unlink()
        with self.assertRaises(FileNotFoundError) as error:
            self.load()
        self.assertEqual(Path(error.exception.filename), self.ingredients)

    def test_permission_error_keeps_oserror_contract(self):
        with patch.object(Path, "read_text", side_effect=PermissionError("denied")):
            with self.assertRaises(PermissionError):
                self.load()

    def test_invalid_json_and_encoding(self):
        for raw, message in (
            (b"[", "invalid JSON"),
            (b"\xff", "invalid JSON"),
            (b'[{"skin_fit":{"dry":{},"dry":{}}}]', "duplicate JSON key"),
            (b"[NaN]", "nonstandard JSON number"),
            (b"[Infinity]", "nonstandard JSON number"),
            (b"[-Infinity]", "nonstandard JSON number"),
            (b"{}", "expected a JSON array"),
        ):
            with self.subTest(raw=raw):
                self.ingredients.write_bytes(raw)
                with self.assertRaisesRegex(ValueError, f"ingredients.json: .*{message}"):
                    self.load()

    def test_rejects_invalid_ingredient_fields(self):
        item = ingredient("demo-a")
        fit = {"status": "neutral", "reason": SOURCE, "source": SOURCE}
        time = {"time": "am", "source": SOURCE}
        for records, message in (
            ([], "at least one ingredient"),
            ([None], "expected a JSON object"),
            ([{k: v for k, v in item.items() if k != "name"}], "missing field 'name'"),
            ([dict(item, extra=True)], "unexpected field 'extra'"),
            ([dict(item, name=" \t")], "name: expected a nonempty string"),
            ([dict(item, category=7)], "category: expected a nonempty string"),
            ([dict(item, id=" demo-a")], "exact kebab-case"),
            ([dict(item, id="demo-a ")], "exact kebab-case"),
            ([dict(item, id="Demo_A")], "exact kebab-case"),
            ([item, item], "duplicate ingredient ID"),
            ([dict(item, aliases="alias")], "aliases: expected a JSON array"),
            ([dict(item, aliases=None)], "aliases: expected a JSON array"),
            ([dict(item, aliases=[123])], r"aliases\[0\]: expected a string"),
            ([dict(item, aliases=[None])], r"aliases\[0\]: expected a string"),
            ([dict(item, preferred_times={})], "preferred_times: expected a JSON array"),
            ([dict(item, preferred_times=[dict(time, time="noon")])], "time: expected one of"),
            ([dict(item, preferred_times=[dict(time, conditions=1)])], "conditions: expected a string"),
            ([dict(item, preferred_times=[dict(time, extra=True)])], "unexpected field 'extra'"),
            ([dict(item, preferred_times=[{"time": "am"}])], "missing field 'source'"),
            ([dict(item, skin_fit=[])], "skin_fit: expected a JSON object"),
            ([dict(item, skin_fit={"unknown": fit})], "unknown skin type"),
            ([dict(item, skin_fit={"dry": dict(fit, status="unknown")})], "status: expected one of"),
            ([dict(item, skin_fit={"dry": dict(fit, source=" ")})], "source: expected a nonempty string"),
            ([dict(item, skin_fit={"dry": dict(fit, extra=True)})], "unexpected field 'extra'"),
            ([dict(item, skin_fit={"dry": {"status": "neutral", "source": SOURCE}})], "missing field 'reason'"),
        ):
            with self.subTest(message=message, records=records):
                self.write(self.ingredients, records)
                with self.assertRaisesRegex(ValueError, message):
                    self.load()

    def test_rejects_invalid_rules_and_keeps_source_files_unchanged(self):
        valid = rule(["demo-a", "demo-b"])
        for records, message in (
            ({}, "expected a JSON array"),
            ([None], r"rules\.json\[0\]: expected a JSON object"),
            ([rule({"first": "demo-a", "second": "demo-b"})], "pair: expected two ingredient IDs"),
            ([rule(["demo-a"])], "expected two ingredient IDs"),
            ([rule(["demo-a", "demo-a"])], "self-reference"),
            ([rule(["demo-a", " demo-b"])], "exact kebab-case"),
            ([rule(["demo-a", "demo-z"])], "unknown ingredient ID 'demo-z'"),
            ([valid, valid], "duplicate rule"),
            ([valid, rule(["demo-b", "demo-a"])], "duplicate rule"),
            ([dict(valid, level="unknown")], "level: expected one of"),
            ([dict(valid, fix=" ")], "fix: expected a nonempty string"),
            ([{k: v for k, v in valid.items() if k != "source"}], "missing field 'source'"),
            ([dict(valid, conditions=" ")], "conditions: expected a nonempty string"),
            ([dict(valid, conditions=None)], "conditions: expected a nonempty string"),
            ([dict(valid, level="conflict", conditions=SOURCE)], "allowed only for caution"),
            ([dict(valid, extra=SOURCE)], "unexpected field 'extra'"),
        ):
            with self.subTest(message=message, records=records):
                self.write(self.rules, records)
                before = self.ingredients.read_bytes(), self.rules.read_bytes()
                with self.assertRaisesRegex(ValueError, message):
                    self.load()
                self.assertEqual((self.ingredients.read_bytes(), self.rules.read_bytes()), before)

    def test_fail_fast_message_identifies_file_row_id_and_field(self):
        self.write(self.ingredients, [ingredient("demo-a"), dict(ingredient("demo-b"), name=" ")])
        self.rules.write_text("[", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, r"ingredients\.json\[1\] \(demo-b\)\.name"):
            self.load()


if __name__ == "__main__":
    unittest.main()
