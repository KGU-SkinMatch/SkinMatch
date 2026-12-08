"""Persist the user's skin type and owned products as JSON."""

import json
import os
import tempfile
from copy import deepcopy
from pathlib import Path
from uuid import uuid4

_SKIN_TYPES = {"dry", "oily", "combination", "dehydrated_oily", "sensitive"}
_CATEGORIES = {"toner", "serum", "cream", "mask", "other"}
_DEFAULT_PATH = Path(__file__).resolve().parents[2] / "data" / "save" / "my_products.json"


def new_state():
    return {"skin_type": None, "products": []}


def _path(save_path):
    return _DEFAULT_PATH if save_path is None else Path(save_path)


def _text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field}: expected a nonempty string")
    return value.strip()


def _validate_skin_type(value):
    if value is not None and value not in _SKIN_TYPES:
        raise ValueError("unknown skin type")
    return value


def _normalize_product(product, ingredient_ids=None):
    if not isinstance(product, dict):
        raise ValueError("product: expected an object")
    required = {"name", "category", "ingredient_ids"}
    if not required.issubset(product):
        raise ValueError(f"product: missing field {sorted(required - product.keys())[0]!r}")
    name = _text(product["name"], "name")
    category = _text(product["category"], "category")
    if category not in _CATEGORIES:
        raise ValueError("unknown product category")
    ids = product["ingredient_ids"]
    if not isinstance(ids, list) or not ids:
        raise ValueError("ingredient_ids: expected a nonempty array")
    normalized_ids = []
    for item in ids:
        identifier = _text(item, "ingredient ID")
        if identifier in normalized_ids:
            raise ValueError("duplicate ingredient ID")
        if ingredient_ids is not None and identifier not in ingredient_ids:
            raise ValueError(f"unknown ingredient ID: {identifier}")
        normalized_ids.append(identifier)
    result = {"name": name, "category": category, "ingredient_ids": normalized_ids}
    if "id" in product:
        result["id"] = _text(product["id"], "id")
    return result


def _normalize_state(state):
    if not isinstance(state, dict):
        raise ValueError("state: expected an object")
    if not {"skin_type", "products"}.issubset(state):
        raise ValueError("state: missing required field")
    skin_type = _validate_skin_type(state["skin_type"])
    products = state["products"]
    if not isinstance(products, list):
        raise ValueError("products: expected an array")
    normalized = []
    seen = set()
    for product in products:
        item = _normalize_product(product)
        if "id" not in item:
            raise ValueError("product: missing field 'id'")
        if item["id"] in seen:
            raise ValueError("duplicate product ID")
        seen.add(item["id"])
        normalized.append(item)
    return {"skin_type": skin_type, "products": normalized}


def load_user_state(save_path=None):
    path = _path(save_path)
    if not path.exists():
        return new_state()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"invalid saved JSON: {error}") from error
    return _normalize_state(data)


def _save(state, save_path):
    path = _path(save_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=path.parent, delete=False
        ) as stream:
            temporary = Path(stream.name)
            json.dump(state, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except OSError:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass
        raise


def set_skin_type(state, skin_type, save_path=None):
    current = _normalize_state(state)
    _validate_skin_type(skin_type)
    updated = {"skin_type": skin_type, "products": deepcopy(current["products"])}
    _save(updated, save_path)
    return updated


def add_product(state, product, catalog, save_path=None):
    current = _normalize_state(state)
    if not isinstance(catalog, dict) or not isinstance(catalog.get("ingredients"), list):
        raise ValueError("catalog: expected an ingredients array")
    known_ids = {item.get("id") for item in catalog["ingredients"] if isinstance(item, dict)}
    candidate = _normalize_product(product, known_ids)
    identifier = str(uuid4())
    existing_ids = {item["id"] for item in current["products"]}
    while identifier in existing_ids:
        identifier = str(uuid4())
    candidate["id"] = identifier
    updated = {
        "skin_type": current["skin_type"],
        "products": deepcopy(current["products"]) + [candidate],
    }
    _save(updated, save_path)
    return updated


def remove_product(state, product_id, save_path=None):
    current = _normalize_state(state)
    identifier = _text(product_id, "product_id")
    if identifier not in {item["id"] for item in current["products"]}:
        raise ValueError("product ID not found")
    updated = {
        "skin_type": current["skin_type"],
        "products": [deepcopy(item) for item in current["products"] if item["id"] != identifier],
    }
    _save(updated, save_path)
    return updated
