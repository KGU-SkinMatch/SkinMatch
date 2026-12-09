"""Load and validate the local ingredient and compatibility catalog."""

import json
import re
from pathlib import Path

_CONTENT_DIR = Path(__file__).resolve().parents[2] / "data" / "content"
_INGREDIENT_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_SKIN_TYPES = {"dry", "oily", "combination", "dehydrated_oily", "sensitive"}
_FIT_STATUSES = {"recommended", "unsuitable", "neutral"}
_TIMES = {"am", "pm"}
_RULE_LEVELS = {"conflict", "caution"}
_RULE_PLACEMENT_FIELDS = {"separate_times"}


def load_catalog(content_dir: Path | None = None) -> dict:
    """Return the catalog after both files pass validation."""
    directory = _CONTENT_DIR if content_dir is None else content_dir
    ingredient_path = directory / "ingredients.json"
    rule_path = directory / "rules.json"
    ingredients = _read_json_list(ingredient_path)
    ingredient_ids = _validate_ingredients(ingredients, ingredient_path.name)
    rules = _read_json_list(rule_path)
    _validate_rules(rules, ingredient_ids, rule_path.name)
    return {"ingredients": ingredients, "rules": rules}


def _unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise ValueError(f"nonstandard JSON number {value!r}")


def _read_json_list(path: Path) -> list:
    # Filesystem errors keep their original OSError subclass and filename.
    try:
        data = json.loads(
            path.read_text(encoding="utf-8"),
            object_pairs_hook=_unique_object,
            parse_constant=_reject_constant,
        )
    except (ValueError, RecursionError) as error:
        raise ValueError(f"{path.name}: invalid JSON: {error}") from error
    if not isinstance(data, list):
        raise ValueError(f"{path.name}: expected a JSON array")
    return data


def _require_fields(value, location: str, required: set[str], optional=()) -> None:
    if not isinstance(value, dict):
        raise ValueError(f"{location}: expected a JSON object")
    missing = required - value.keys()
    if missing:
        raise ValueError(f"{location}: missing field {min(missing)!r}")
    extra = value.keys() - required - set(optional)
    if extra:
        raise ValueError(f"{location}: unexpected field {min(extra)!r}")


def _text(value, location: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{location}: expected a nonempty string")
    return value.strip()


def _choice(value, location: str, allowed: set[str]) -> str:
    value = _text(value, location)
    if value not in allowed:
        raise ValueError(f"{location}: expected one of {', '.join(sorted(allowed))}")
    return value


def _ingredient_id(value, location: str) -> str:
    if not isinstance(value, str) or not _INGREDIENT_ID.fullmatch(value):
        raise ValueError(f"{location}: expected an exact kebab-case ingredient ID")
    return value


def _validate_ingredients(ingredients: list, filename: str) -> set[str]:
    if not ingredients:
        raise ValueError(f"{filename}: expected at least one ingredient")
    ids = set()
    for index, ingredient in enumerate(ingredients):
        location = f"{filename}[{index}]"
        _require_fields(
            ingredient,
            location,
            {"id", "name", "category", "preferred_times", "skin_fit"},
            {"aliases"},
        )
        identifier = _ingredient_id(ingredient["id"], f"{location}.id")
        location = f"{location} ({identifier})"
        if identifier in ids:
            raise ValueError(f"{location}.id: duplicate ingredient ID")
        ids.add(identifier)
        for field in ("name", "category"):
            ingredient[field] = _text(ingredient[field], f"{location}.{field}")
        if "aliases" in ingredient:
            aliases = ingredient["aliases"]
            if not isinstance(aliases, list):
                raise ValueError(f"{location}.aliases: expected a JSON array")
            for i, alias in enumerate(aliases):
                if not isinstance(alias, str):
                    raise ValueError(f"{location}.aliases[{i}]: expected a string")
                aliases[i] = alias.strip()
        _validate_times(ingredient["preferred_times"], f"{location}.preferred_times")
        _validate_skin_fit(ingredient["skin_fit"], f"{location}.skin_fit")
    return ids


def _validate_times(times, location: str) -> None:
    if not isinstance(times, list):
        raise ValueError(f"{location}: expected a JSON array")
    for index, note in enumerate(times):
        item = f"{location}[{index}]"
        _require_fields(note, item, {"time", "source"}, {"conditions"})
        note["time"] = _choice(note["time"], f"{item}.time", _TIMES)
        note["source"] = _text(note["source"], f"{item}.source")
        if "conditions" in note:
            if not isinstance(note["conditions"], str):
                raise ValueError(f"{item}.conditions: expected a string")
            note["conditions"] = note["conditions"].strip()


def _validate_skin_fit(fits, location: str) -> None:
    if not isinstance(fits, dict):
        raise ValueError(f"{location}: expected a JSON object")
    for skin_type, note in fits.items():
        item = f"{location}.{skin_type}"
        if skin_type not in _SKIN_TYPES:
            raise ValueError(f"{item}: unknown skin type")
        _require_fields(note, item, {"status", "reason", "source"})
        note["status"] = _choice(note["status"], f"{item}.status", _FIT_STATUSES)
        for field in ("reason", "source"):
            note[field] = _text(note[field], f"{item}.{field}")


def _validate_rules(rules: list, ingredient_ids: set[str], filename: str) -> None:
    seen = set()
    for index, rule in enumerate(rules):
        location = f"{filename}[{index}]"
        _require_fields(rule, location, {"pair", "level", "reason", "fix", "source"}, {"placement"})
        if "placement" in rule:
            placement = rule["placement"]
            _require_fields(placement, f"{location}.placement", _RULE_PLACEMENT_FIELDS)
            if not isinstance(placement["separate_times"], bool):
                raise ValueError(f"{location}.placement.separate_times: expected a boolean")
        pair = rule["pair"]
        if not isinstance(pair, list) or len(pair) != 2:
            raise ValueError(f"{location}.pair: expected two ingredient IDs")
        for pos, value in enumerate(pair):
            item = f"{location}.pair[{pos}]"
            identifier = _ingredient_id(value, item)
            if identifier not in ingredient_ids:
                raise ValueError(f"{item}: unknown ingredient ID {identifier!r}")
        first, second = pair
        if first == second:
            raise ValueError(f"{location}.pair: self-reference to {first!r}")
        key = frozenset(pair)
        if key in seen:
            raise ValueError(f"{location}.pair: duplicate rule for {first!r} and {second!r}")
        seen.add(key)
        rule["level"] = _choice(rule["level"], f"{location}.level", _RULE_LEVELS)
        for field in ("reason", "fix", "source"):
            rule[field] = _text(rule[field], f"{location}.{field}")
