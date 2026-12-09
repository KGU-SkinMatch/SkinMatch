"""Read source-backed guidance independently from automatic catalog rules."""

from urllib.parse import urlsplit

from .catalog import (
    _CONTENT_DIR, _SKIN_TYPES, _choice, _ingredient_id, _read_json_list, _require_fields, _text,
)

_KINDS = ("conditional_caution", "complement", "skin_care", "usage")
_SCOPES = {"between_products", "within_product", "ingredient", "skin_type"}
_EVIDENCE = {"professional_guidance", "expert_consensus", "formulation_trial", "review"}


def load_guidance(catalog, content_dir=None):
    path = (_CONTENT_DIR if content_dir is None else content_dir) / "guidance.json"
    entries = _read_json_list(path)
    known_ids = {ingredient["id"] for ingredient in catalog["ingredients"]}
    conditional_pairs = {
        frozenset(rule["pair"]) for rule in catalog["rules"] if "conditions" in rule
    }
    seen = set()
    required = {
        "id", "kind", "scope", "ingredient_ids", "title", "condition", "message",
        "evidence_type", "sources",
    }
    for index, entry in enumerate(entries):
        location = f"{path.name}[{index}]"
        _require_fields(entry, location, required, {"skin_type", "covered_by_rule"})
        identifier = _ingredient_id(entry["id"], f"{location}.id")
        if identifier in seen:
            raise ValueError(f"{location}.id: duplicate guidance ID")
        seen.add(identifier)
        _choice(entry["kind"], f"{location}.kind", set(_KINDS))
        scope = _choice(entry["scope"], f"{location}.scope", _SCOPES)
        _choice(entry["evidence_type"], f"{location}.evidence_type", _EVIDENCE)
        for field in ("title", "condition", "message"):
            entry[field] = _text(entry[field], f"{location}.{field}")
        if "skin_type" in entry:
            _choice(entry["skin_type"], f"{location}.skin_type", _SKIN_TYPES)
        ingredients = entry["ingredient_ids"]
        if not isinstance(ingredients, list):
            raise ValueError(f"{location}.ingredient_ids: expected an array")
        for item in ingredients:
            if _ingredient_id(item, f"{location}.ingredient_ids") not in known_ids:
                raise ValueError(f"{location}.ingredient_ids: unknown ingredient ID")
        if len(set(ingredients)) != len(ingredients):
            raise ValueError(f"{location}.ingredient_ids: duplicate ingredient ID")
        if scope in {"between_products", "within_product"} and len(ingredients) != 2:
            raise ValueError(f"{location}.ingredient_ids: expected two ingredient IDs")
        if scope == "ingredient" and not ingredients:
            raise ValueError(f"{location}.ingredient_ids: expected at least one ingredient ID")
        if scope == "skin_type" and (ingredients or "skin_type" not in entry):
            raise ValueError(f"{location}: skin_type scope requires a type and no ingredient IDs")
        if "covered_by_rule" in entry and (
            entry["covered_by_rule"] is not True
            or scope != "between_products"
            or entry["kind"] != "conditional_caution"
            or frozenset(ingredients) not in conditional_pairs
        ):
            raise ValueError(f"{location}.covered_by_rule: expected an existing conditional rule")
        sources = entry["sources"]
        if not isinstance(sources, list) or not sources:
            raise ValueError(f"{location}.sources: expected at least one source")
        for source in sources:
            _require_fields(source, f"{location}.sources", {"title", "url"})
            source["title"] = _text(source["title"], f"{location}.sources.title")
            source["url"] = _text(source["url"], f"{location}.sources.url")
            url = urlsplit(source["url"])
            if url.scheme != "https" or not url.netloc:
                raise ValueError(f"{location}.sources.url: expected an HTTPS URL")
    return entries


def find_guidance(state, guidance, *, candidate=None):
    """Return relevant entries with the product IDs involved in the match."""
    owned = [(item["id"], set(item["ingredient_ids"])) for item in state["products"]]
    target = owned if candidate is None else [(candidate["id"], set(candidate["ingredient_ids"]))]
    results = {}
    for entry in guidance:
        if entry.get("covered_by_rule") or (
            "skin_type" in entry and entry["skin_type"] != state.get("skin_type")
        ):
            continue
        scope = entry["scope"]
        ingredients = set(entry["ingredient_ids"])
        ids = set()
        if scope == "between_products":
            for left_id, left in target:
                for right_id, right in owned:
                    if (
                        left_id != right_id and ingredients <= left | right
                        and left & ingredients and right & ingredients
                    ):
                        ids.update((left_id, right_id))
        elif scope == "within_product":
            ids = {identifier for identifier, values in target if ingredients <= values}
        elif scope == "ingredient":
            ids = {identifier for identifier, values in target if ingredients & values}
        if scope != "skin_type" and not ids:
            continue
        key = (entry["kind"], entry["title"], entry["condition"], entry["message"])
        results.setdefault(key, (entry, set()))[1].update(ids)
    return [
        {"entry": entry, "product_ids": sorted(ids)}
        for entry, ids in sorted(results.values(), key=lambda item: _KINDS.index(item[0]["kind"]))
    ]
