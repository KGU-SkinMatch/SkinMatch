import unittest

from src.frontend.vanity_tab import _duplicate_name_ids, _product_labels


def _product(product_id, name):
    return {"id": product_id, "name": name, "category": "toner", "ingredient_ids": ["glycerin"]}


class ProductLabelTest(unittest.TestCase):
    def test_unique_names_show_name_only(self):
        products = [_product("a1", "가상 토너"), _product("b2", "가상 세럼")]
        self.assertEqual(_product_labels(products), {"a1": "가상 토너", "b2": "가상 세럼"})
        self.assertEqual(_duplicate_name_ids(products), set())

    def test_duplicated_names_show_id(self):
        products = [_product("a1", "가상 토너"), _product("b2", "가상 토너"), _product("c3", "가상 크림")]
        self.assertEqual(
            _product_labels(products),
            {"a1": "가상 토너 (a1)", "b2": "가상 토너 (b2)", "c3": "가상 크림"},
        )
        self.assertEqual(_duplicate_name_ids(products), {"a1", "b2"})

    def test_long_name_is_shortened_but_id_kept_whole(self):
        long_name = "아주 긴 가상 제품 이름입니다 정말 깁니다"
        product_id = "0123456789abcdef0123456789abcdef"
        products = [_product(product_id, long_name), _product("x9", long_name)]
        label = _product_labels(products, 10)[product_id]
        self.assertTrue(label.endswith(f"({product_id})"))
        self.assertTrue(label.startswith(long_name[:9] + "…"))

    def test_label_returns_to_name_after_duplicate_removed(self):
        products = [_product("a1", "가상 토너"), _product("b2", "가상 토너")]
        self.assertEqual(_product_labels(products[:1]), {"a1": "가상 토너"})

    def test_empty_list(self):
        self.assertEqual(_product_labels([]), {})


if __name__ == "__main__":
    unittest.main()
