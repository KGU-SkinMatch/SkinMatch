import unittest

from src.backend.catalog import load_catalog
from src.frontend.presentation import filter_ingredients


class IngredientSearchTest(unittest.TestCase):
    def test_common_korean_name_finds_the_existing_catalog_record(self):
        ingredients = load_catalog()["ingredients"]
        glycolic = next(item for item in ingredients if item["id"] == "glycolic-acid")
        for query in (" 글리콜산 ", "글라이콜릭산", "GLYCOLIC ACID"):
            with self.subTest(query=query):
                self.assertEqual(filter_ingredients(ingredients, query), [glycolic])
        self.assertNotIn("글리콜산", glycolic.get("aliases", []))
