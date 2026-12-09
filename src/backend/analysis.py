"""Analyze product combinations and skin suitability using an in-memory catalog."""

from itertools import combinations, product

_SKIN_LABELS = {
    "dry": "건성",
    "oily": "지성",
    "combination": "복합성",
    "dehydrated_oily": "수부지",
    "sensitive": "민감성",
}
_FIT_STATUSES = {"recommended", "unsuitable", "neutral"}
_RULE_ORDER = {"conflict": 0, "caution": 1}
_RULE_TEXT_FIELDS = ("level", "reason", "fix", "source")


def analyze_products(state: dict, catalog: dict) -> dict:
    """Return compatibility and optional skin results without modifying the inputs."""
    _require_fields(state, ("skin_type", "products"), "state")
    skin_type = state["skin_type"]
    if skin_type is not None and (
        not isinstance(skin_type, str) or skin_type not in _SKIN_LABELS
    ):
        raise ValueError("state.skin_type: unknown skin type")

    ingredient_by_id, rule_by_pair = _index_catalog(catalog)
    products = state["products"]
    owned = _validate_products(products, ingredient_by_id)

    pairs = _analyze_pairs(products, rule_by_pair)
    skin = {"product_fits": [], "recommended_ids": []}
    if skin_type is not None:
        skin = _analyze_skin(products, ingredient_by_id, owned, skin_type)
    return {"pairs": pairs, "skin": skin}


def _require_fields(value, fields, location: str) -> None:
    if not isinstance(value, dict):
        raise ValueError(f"{location}: expected an object")
    for field in fields:
        if field not in value:
            raise ValueError(f"{location}: missing field {field!r}")


def _require_text(value, location: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{location}: expected a nonempty string")


def _index_catalog(catalog: dict) -> tuple[dict, dict]:
    # Validate the in-memory shape and analysis fields. File-level and unused
    # ingredient metadata validation belong to load_catalog().
    _require_fields(catalog, ("ingredients", "rules"), "catalog")
    ingredients, rules = catalog["ingredients"], catalog["rules"]
    if not isinstance(ingredients, list) or not ingredients:
        raise ValueError("catalog.ingredients: expected a nonempty array")
    if not isinstance(rules, list):
        raise ValueError("catalog.rules: expected an array")

    ingredient_by_id = {}
    for index, item in enumerate(ingredients):
        location = f"catalog.ingredients[{index}]"
        _require_fields(item, ("id", "name", "category", "preferred_times", "skin_fit"), location)
        identifier = item["id"]
        for field in ("id", "name", "category"):
            _require_text(item[field], f"{location}.{field}")
        if identifier in ingredient_by_id:
            raise ValueError(f"{location}.id: duplicate ingredient ID {identifier!r}")
        if not isinstance(item["preferred_times"], list):
            raise ValueError(f"{location}.preferred_times: expected an array")
        fits = item["skin_fit"]
        if not isinstance(fits, dict):
            raise ValueError(f"{location}.skin_fit: expected an object")
        for skin_type, note in fits.items():
            note_location = f"{location}.skin_fit.{skin_type}"
            if skin_type not in _SKIN_LABELS:
                raise ValueError(f"{note_location}: unknown skin type")
            _require_fields(note, ("status", "reason", "source"), note_location)
            for field in ("status", "reason", "source"):
                _require_text(note[field], f"{note_location}.{field}")
            if note["status"] not in _FIT_STATUSES:
                raise ValueError(f"{note_location}.status: unknown fit status")
        ingredient_by_id[identifier] = item

    rule_by_pair = {}
    for index, rule in enumerate(rules):
        location = f"catalog.rules[{index}]"
        _require_fields(rule, ("pair", *_RULE_TEXT_FIELDS), location)
        pair = rule["pair"]
        if not isinstance(pair, list) or len(pair) != 2:
            raise ValueError(f"{location}.pair: expected two ingredient IDs")
        for identifier in pair:
            _require_text(identifier, f"{location}.pair")
            if identifier not in ingredient_by_id:
                raise ValueError(f"{location}.pair: unknown ingredient ID {identifier!r}")
        key = frozenset(pair)
        if len(key) != 2:
            raise ValueError(f"{location}.pair: self-reference")
        if key in rule_by_pair:
            raise ValueError(f"{location}.pair: duplicate rule")
        for field in _RULE_TEXT_FIELDS:
            _require_text(rule[field], f"{location}.{field}")
        if rule["level"] not in _RULE_ORDER:
            raise ValueError(f"{location}.level: unknown rule level")
        if "conditions" in rule:
            if rule["level"] != "caution":
                raise ValueError(f"{location}.conditions: allowed only for caution")
            _require_text(rule["conditions"], f"{location}.conditions")
        rule_by_pair[key] = rule
    return ingredient_by_id, rule_by_pair


def _validate_products(products, ingredient_by_id: dict) -> set[str]:
    if not isinstance(products, list):
        raise ValueError("state.products: expected an array")
    product_ids = set()
    owned = set()
    for index, item in enumerate(products):
        location = f"state.products[{index}]"
        _require_fields(item, ("id", "name", "category", "ingredient_ids"), location)
        for field in ("id", "name", "category"):
            _require_text(item[field], f"{location}.{field}")
        if item["id"] in product_ids:
            raise ValueError(f"{location}.id: duplicate product ID {item['id']!r}")
        product_ids.add(item["id"])
        ids = item["ingredient_ids"]
        if not isinstance(ids, list) or not ids:
            raise ValueError(f"{location}.ingredient_ids: expected a nonempty array")
        seen = set()
        for identifier in ids:
            _require_text(identifier, f"{location}.ingredient_ids")
            if identifier in seen:
                raise ValueError(f"{location}.ingredient_ids: duplicate ingredient ID {identifier!r}")
            if identifier not in ingredient_by_id:
                raise ValueError(f"{location}.ingredient_ids: unknown ingredient ID {identifier!r}")
            seen.add(identifier)
        owned.update(seen)
    return owned


def _analyze_pairs(products: list, rule_by_pair: dict) -> dict:
    matches = []
    unruled_pairs = []
    unknown_combinations = []
    for left, right in combinations(products, 2):
        pair = [left["id"], right["id"]]
        matched = set()
        for first, second in product(left["ingredient_ids"], right["ingredient_ids"]):
            key = frozenset((first, second))
            rule = rule_by_pair.get(key)
            if rule is None:
                unknown_combinations.append(
                    {"product_ids": pair.copy(), "ingredient_ids": [first, second]}
                )
            elif key not in matched:
                matched.add(key)
                rule_copy = {field: rule[field] for field in _RULE_TEXT_FIELDS}
                rule_copy["pair"] = rule["pair"].copy()
                if "conditions" in rule:
                    rule_copy["conditions"] = rule["conditions"]
                matches.append({"product_ids": pair.copy(), "rule": rule_copy})
        if not matched:
            unruled_pairs.append(pair)
    matches.sort(key=_match_order)
    return {
        "matches": matches,
        "unruled_pairs": unruled_pairs,
        "unknown_combinations": unknown_combinations,
    }


def _match_order(match: dict) -> tuple:
    rule = match["rule"]
    return (
        _RULE_ORDER[rule["level"]],
        sorted(match["product_ids"]),
        sorted(rule["pair"]),
    )


def _analyze_skin(products: list, ingredient_by_id: dict, owned: set[str], skin_type: str) -> dict:
    product_fits = []
    for item in products:
        unsuitable = []
        unknown = []
        for identifier in item["ingredient_ids"]:
            ingredient = ingredient_by_id[identifier]
            name = ingredient["name"]
            note = ingredient["skin_fit"].get(skin_type)
            if note is None:
                unknown.append(f"{name}: {_SKIN_LABELS[skin_type]} 판단 정보 부족")
            elif note["status"] == "unsuitable":
                unsuitable.append(f"{name}: {note['reason']}")
        if unsuitable:
            status = "unsuitable"
        elif unknown:
            status = "unknown"
        else:
            status = "no_flag"
        product_fits.append(
            {"product_id": item["id"], "status": status, "reasons": unsuitable + unknown}
        )
    recommended = []
    for identifier, ingredient in ingredient_by_id.items():
        note = ingredient["skin_fit"].get(skin_type)
        if identifier not in owned and note is not None and note["status"] == "recommended":
            recommended.append(identifier)
    return {"product_fits": product_fits, "recommended_ids": recommended}
