"""BE2 사용자 상태 저장 모듈. DATA_FORMAT.md의 UserState 계약을 따른다."""

import json
import os
import re
import tempfile
import uuid
from pathlib import Path

SKIN_TYPES = ("dry", "oily", "combination", "dehydrated_oily", "sensitive")
CATEGORIES = ("toner", "serum", "cream", "mask", "other")
DEFAULT_PATH = Path(__file__).resolve().parents[2] / "data" / "save" / "my_products.json"
_INGREDIENT_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def new_state():
    return {"skin_type": None, "products": []}


def _text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{}는 비어 있지 않은 문자열이어야 합니다.".format(field))
    return value.strip()


def validate_skin_type(skin_type):
    if skin_type is not None and skin_type not in SKIN_TYPES:
        raise ValueError("허용되지 않은 피부 타입입니다: {}".format(skin_type))
    return skin_type


def normalize_product(product, catalog=None, require_id=False):
    if not isinstance(product, dict):
        raise ValueError("제품은 딕셔너리여야 합니다.")
    allowed = {"id", "name", "category", "ingredient_ids"}
    if set(product) - allowed:
        raise ValueError("제품에 정의되지 않은 필드가 있습니다.")
    name = _text(product.get("name"), "제품명")
    category = _text(product.get("category"), "제품 종류")
    if category not in CATEGORIES:
        raise ValueError("제품 종류는 {} 중 하나여야 합니다.".format(", ".join(CATEGORIES)))
    ids = product.get("ingredient_ids")
    if not isinstance(ids, list) or not ids:
        raise ValueError("주요 성분을 하나 이상 선택해 주세요.")
    clean_ids = []
    for item in ids:
        if not isinstance(item, str) or not _INGREDIENT_ID.fullmatch(item):
            raise ValueError("성분 ID는 정확한 kebab-case 형식이어야 합니다: {}".format(item))
        ingredient_id = item
        if ingredient_id in clean_ids:
            raise ValueError("제품 안에 중복된 성분 ID가 있습니다: " + ingredient_id)
        clean_ids.append(ingredient_id)
    if catalog is not None:
        known = {item["id"] for item in catalog.get("ingredients", [])}
        unknown = [item for item in clean_ids if item not in known]
        if unknown:
            raise ValueError("카탈로그에 없는 성분 ID입니다: " + ", ".join(unknown))
    result = {"name": name, "category": category, "ingredient_ids": clean_ids}
    if require_id or "id" in product:
        result["id"] = _text(product.get("id"), "제품 ID")
    return result


def normalize_state(state, catalog=None):
    if not isinstance(state, dict) or set(state) != {"skin_type", "products"}:
        raise ValueError("UserState는 skin_type과 products 키만 가져야 합니다.")
    skin_type = validate_skin_type(state["skin_type"])
    raw_products = state["products"]
    if not isinstance(raw_products, list):
        raise ValueError("products는 리스트여야 합니다.")
    products, seen_ids = [], set()
    for item in raw_products:
        product = normalize_product(item, catalog, require_id=True)
        if product["id"] in seen_ids:
            raise ValueError("중복된 제품 ID입니다: " + product["id"])
        seen_ids.add(product["id"])
        products.append(product)
    return {"skin_type": skin_type, "products": products}


def load_user_state(save_path=None):
    path = Path(save_path) if save_path is not None else DEFAULT_PATH
    try:
        with path.open("r", encoding="utf-8") as file:
            data = json.load(file, parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
    except FileNotFoundError:
        return new_state()
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise ValueError("저장 JSON이 손상되었습니다: {}".format(error)) from error
    return normalize_state(data)


def _save(state, save_path=None):
    path = Path(save_path) if save_path is not None else DEFAULT_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp_", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(state, file, ensure_ascii=False, indent=2, allow_nan=False)
        os.replace(temp_name, path)
    except BaseException:
        if os.path.exists(temp_name):
            os.remove(temp_name)
        raise


def set_skin_type(state, skin_type, save_path=None):
    clean = normalize_state(state)
    clean["skin_type"] = validate_skin_type(skin_type)
    _save(clean, save_path)
    return clean


def add_product(state, product, catalog, save_path=None):
    clean = normalize_state(state, catalog)
    new_product = normalize_product(product, catalog)
    new_product["id"] = uuid.uuid4().hex
    clean["products"].append(new_product)
    _save(clean, save_path)
    return clean


def remove_product(state, product_id, save_path=None):
    clean = normalize_state(state)
    if not isinstance(product_id, str) or not any(p["id"] == product_id for p in clean["products"]):
        raise ValueError("등록되지 않은 제품 ID입니다: {}".format(product_id))
    clean["products"] = [p for p in clean["products"] if p["id"] != product_id]
    _save(clean, save_path)
    return clean
