"""Weekly planning drafts and optional product preferences."""

import json
from pathlib import Path

from .routine import (
    CATEGORY_ORDER, DAY_ORDER, TIME_ORDER, _assign_conflicts, _conflict_pairs, _product_pairs,
    _times_for_ingredient,
)
from .storage import DEFAULT_PATH, _save

_RETINOIDS = {"retinol", "retinal"}
_EXFOLIANTS = {
    "salicylic-acid", "glycolic-acid", "lactic-acid", "mandelic-acid",
    "gluconolactone", "capryloyl-salicylic-acid", "lactobionic-acid",
}


def _day_distance(first, second):
    distance = abs(DAY_ORDER.index(first) - DAY_ORDER.index(second))
    return min(distance, len(DAY_ORDER) - distance)


def _path(save_path):
    return Path(save_path or DEFAULT_PATH).with_suffix(".routine.json")


def _preferences(value):
    if not isinstance(value, dict):
        raise ValueError("루틴 설정은 제품별 객체여야 합니다.")
    for product_id, setting in value.items():
        if not product_id or not isinstance(setting, dict) or setting.keys() - {
            "included", "time", "days", "weekly_count",
        }:
            raise ValueError("제품별 루틴 설정을 확인하세요.")
        if "included" in setting and type(setting["included"]) is not bool:
            raise ValueError("포함 여부를 확인하세요.")
        if setting.get("time") not in (None, *TIME_ORDER):
            raise ValueError("선호 시간대를 확인하세요.")
        days = setting.get("days", [])
        if (
            not isinstance(days, list) or any(day not in DAY_ORDER for day in days)
            or len(set(days)) != len(days)
        ):
            raise ValueError("희망 요일을 확인하세요.")
        count = setting.get("weekly_count")
        if count is not None and (type(count) is not int or not 1 <= count <= 7):
            raise ValueError("희망 빈도는 주 1~7회로 입력하세요.")
    return value


def load_preferences(save_path=None):
    try:
        with _path(save_path).open(encoding="utf-8") as file:
            return _preferences(json.load(file))
    except FileNotFoundError:
        return {}


def save_preferences(preferences, save_path=None):
    _save(_preferences(preferences), _path(save_path))


def build_weekly_routine(products, analysis, catalog, preferences=None):
    """Plan a display draft. Frequency is never inferred as a dosing recommendation."""
    preferences = _preferences({} if preferences is None else preferences)
    ingredients = {item["id"]: item for item in catalog["ingredients"]}
    fits = {item["product_id"]: item["status"] for item in analysis["skin"]["product_fits"]}
    conflicts = _conflict_pairs(analysis)
    regular_cautions = {
        frozenset(ids) for ids, rule in _product_pairs(analysis, "caution") if "conditions" not in rule
    }
    slots = {(day, time): [] for day in DAY_ORDER for time in TIME_ORDER}
    available = {}
    active_groups, no_time, excluded = {}, [], []
    problems = {}
    ordered = sorted(products, key=lambda p: (
        CATEGORY_ORDER.index(p["category"]), fits.get(p["id"]) != "no_flag", p["id"],
    ))
    by_id = {p["id"]: p for p in ordered}
    for item in ordered:
        identifier = item["id"]
        setting = preferences.get(identifier, {})
        if not setting.get("included", True):
            excluded.append(identifier)
            continue
        if fits.get(identifier) == "unsuitable":
            problems[identifier] = "선택한 피부 타입에 부적합한 성분 판정이 있습니다."
            continue
        groups = {
            group for group, members in (("retinoids", _RETINOIDS), ("exfoliants", _EXFOLIANTS))
            if members.intersection(item["ingredient_ids"])
        }
        if groups:
            active_groups[identifier] = groups
        evidence = [
            times for ingredient_id in item["ingredient_ids"]
            if (times := _times_for_ingredient(ingredients[ingredient_id]))
        ]
        allowed = set.intersection(*evidence) if evidence else set(TIME_ORDER)
        if not evidence:
            no_time.append(identifier)
        if not allowed:
            problems[identifier] = "제품 안 성분의 권장 시간대가 서로 겹치지 않습니다."
            continue
        preferred = setting.get("time")
        if preferred and preferred not in allowed:
            problems[identifier] = "선호 시간대가 성분의 권장 시간대와 맞지 않습니다."
            continue
        available[identifier] = (preferred,) if preferred else tuple(t for t in TIME_ORDER if t in allowed)

    def feasible(identifier, day, time):
        return all(frozenset((identifier, other)) not in conflicts for other in slots[day, time])

    def score(identifier, day, time):
        others = slots[day, time]
        return (
            sum(frozenset((identifier, other)) in regular_cautions for other in others),
            TIME_ORDER.index(time),
        )

    explicit = [
        pid for pid in available
        if preferences.get(pid, {}).get("days") or preferences.get(pid, {}).get("weekly_count")
    ]
    drafts = sorted(
        (pid for pid in available if pid in active_groups and pid not in explicit),
        key=lambda pid: (len(available[pid]), pid),
    )
    fixed = {
        pid for pid in explicit if preferences[pid].get("days") and preferences[pid].get("weekly_count") is None
    }
    flexible = sorted(set(explicit) - fixed, key=lambda pid: (len(available[pid]), pid))
    scheduled = {pid: [] for pid in available}
    # Solve each fixed day together so an early AM/PM choice cannot cause a false conflict.
    for day in DAY_ORDER:
        allowed = {pid: available[pid] for pid in sorted(fixed) if day in preferences[pid]["days"]}
        assignments = _assign_conflicts(allowed, conflicts, regular_cautions)
        for pid, times in allowed.items():
            if pid in assignments:
                time = assignments[pid]
            else:
                time = min(times, key=lambda t: score(pid, day, t))
            if time is not None:
                slots[day, time].append(pid)
                scheduled[pid].append(day)

    for pid in flexible + drafts:
        setting = preferences.get(pid, {})
        days = [day for day in DAY_ORDER if day in (setting.get("days") or DAY_ORDER)]
        requested = setting.get("weekly_count") or 1
        for _ in range(requested):
            options = [
                (day, time) for day in days if day not in scheduled[pid]
                for time in available[pid] if feasible(pid, day, time)
                and (pid in explicit or not any(
                    by_id[other]["category"] == by_id[pid]["category"] for other in slots[day, time]
                ))
            ]
            if not options:
                break
            def rank(option):
                day, time = option
                index = DAY_ORDER.index(day)
                spreading = min((_day_distance(day, used) for used in scheduled[pid]), default=7)
                active_days = [
                    (used, other) for other in active_groups if other in scheduled and other != pid
                    for used in scheduled[other]
                ] if pid in active_groups else []
                same_group = min((
                    _day_distance(day, used) for used, other in active_days
                    if active_groups[pid] & active_groups[other]
                ), default=7)
                active_distance = min((_day_distance(day, used) for used, _ in active_days), default=7)
                return (
                    score(pid, day, time)[0], active_distance == 0, -spreading,
                    -same_group, -active_distance, index, TIME_ORDER.index(time),
                )
            day, time = min(options, key=rank)
            slots[day, time].append(pid)
            scheduled[pid].append(day)
    for pid in sorted(fixed) + flexible + drafts:
        setting = preferences.get(pid, {})
        days = [day for day in DAY_ORDER if day in (setting.get("days") or DAY_ORDER)]
        requested = len(days) if pid in fixed else setting.get("weekly_count") or 1
        if len(scheduled[pid]) < requested:
            missed = [day for day in days if day not in scheduled[pid]]
            problems[pid] = (
                f"{requested}회 중 {len(scheduled[pid])}회 배치. "
                f"희망 요일 범위 또는 같은 시간대 충돌을 확인하세요 ({', '.join(missed)})."
            )

    for category in CATEGORY_ORDER:
        pool = [
            p["id"] for p in ordered if p["category"] == category and p["id"] in available
            and p["id"] not in explicit and p["id"] not in active_groups
        ]
        for index, day in enumerate(DAY_ORDER):
            if not pool:
                break
            eligible = [
                (pid, time) for pid in pool for time in available[pid]
                if feasible(pid, day, time)
                and not any(by_id[other]["category"] == category for other in slots[day, time])
            ]
            if eligible:
                pid, time = min(eligible, key=lambda option: (
                    score(option[0], day, option[1])[0],
                    option[1] != "pm" if category == "cream" else bool(slots[day, option[1]]),
                    (pool.index(option[0]) - index) % len(pool), TIME_ORDER.index(option[1]),
                ))
                slots[day, time].append(pid)
                scheduled[pid].append(day)
    order = {p["id"]: index for index, p in enumerate(ordered)}
    return {
        "slots": [
            {"days": [day], "time": time, "product_ids": sorted(ids, key=order.get)}
            for (day, time), ids in slots.items() if ids
        ],
        "excluded": excluded,
        "alternatives": [pid for pid in available if not scheduled[pid] and pid not in problems],
        "problems": problems,
        "unknown_time": no_time,
    }
