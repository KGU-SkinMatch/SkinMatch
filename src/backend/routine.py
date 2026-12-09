"""BE2 루틴 생성. DATA_FORMAT.md의 RoutineResult 계약을 따른다."""

CATEGORY_ORDER = ("toner", "serum", "cream", "mask", "other")
TIME_ORDER = ("am", "pm")
DAY_ORDER = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")

_RETINOL_SALICYLIC = frozenset(("retinol", "salicylic-acid"))
_GLYCOLIC_RETINOL = frozenset(("glycolic-acid", "retinol"))
_GLYCOLIC_SALICYLIC = frozenset(("glycolic-acid", "salicylic-acid"))


def _times_for_ingredient(ingredient):
    notes = ingredient.get("preferred_times", [])
    return {note["time"] for note in notes if note.get("time") in TIME_ORDER}


def _product_pairs(analysis, level=None):
    result = []
    for match in analysis.get("pairs", {}).get("matches", []):
        rule = match["rule"]
        if level is None or rule.get("level") == level:
            result.append((match["product_ids"], rule))
    return result


def _conflict_pairs(analysis):
    return {frozenset(product_ids) for product_ids, rule in _product_pairs(analysis, "conflict")}


def _caution_kind(rule):
    pair = frozenset(rule.get("pair", []))
    if pair == _RETINOL_SALICYLIC:
        return "separate_times"
    if pair == _GLYCOLIC_RETINOL:
        return "different_days"
    if pair == _GLYCOLIC_SALICYLIC:
        return "introductory_guidance"
    return "guidance_only"


def _assign_conflicts(allowed_by_id, conflicts, separations):
    neighbors = {product_id: set() for product_id in allowed_by_id}
    for pair in conflicts:
        if len(pair) == 2 and pair <= neighbors.keys():
            first, second = pair
            neighbors[first].add(second)
            neighbors[second].add(first)

    # Include linked caution pairs so equivalent conflict-free placements can
    # prefer separation without dropping a product or overriding time evidence.
    linked = {product_id: set(adjacent) for product_id, adjacent in neighbors.items()}
    for pair in separations:
        if len(pair) == 2 and pair <= linked.keys():
            first, second = pair
            linked[first].add(second)
            linked[second].add(first)

    assignments = {}
    remaining = {product_id for product_id in neighbors if neighbors[product_id]}
    while remaining:
        component = set()
        pending = [min(remaining)]
        while pending:
            product_id = pending.pop()
            if product_id not in component:
                component.add(product_id)
                pending.extend(linked[product_id] - component)
        remaining.difference_update(component)
        ordered = sorted(component, key=lambda item: (
            len(allowed_by_id[item]), -len(neighbors[item]), item,
        ))
        current = {}
        best = {}
        preferences = [tuple(pair) for pair in separations if len(pair) == 2 and pair <= component]
        best_score = (-1, -1)

        def search(index):
            nonlocal best, best_score
            if (len(current) + len(ordered) - index, len(preferences)) <= best_score:
                return
            if index == len(ordered):
                separated = sum(
                    first in current and second in current and current[first] != current[second]
                    for first, second in preferences
                )
                score = (len(current), separated)
                if score > best_score:
                    best = current.copy()
                    best_score = score
                return
            product_id = ordered[index]
            for time in TIME_ORDER:
                if time in allowed_by_id[product_id] and all(
                    current.get(other) != time for other in neighbors[product_id]
                ):
                    current[product_id] = time
                    search(index + 1)
                    del current[product_id]
            search(index + 1)

        search(0)
        assignments.update({product_id: best.get(product_id) for product_id in ordered})
    return assignments


def build_routine(products, analysis, catalog):
    """제품·AnalysisResult·Catalog로 기존 RoutineResult 구조를 반환한다."""
    return _build_routine(products, analysis, catalog)


def _build_routine(products, analysis, catalog, *, note_product_id=None):
    ingredients = {item["id"]: item for item in catalog.get("ingredients", [])}
    conflicts = _conflict_pairs(analysis)
    cautions = [
        (product_ids, rule)
        for product_ids, rule in _product_pairs(analysis, "caution")
        if "conditions" not in rule
    ]
    product_by_id = {product["id"]: product for product in products}
    assigned = {"am": [], "pm": []}
    unplaced = []
    notes = []
    allowed_by_id = {}
    evidenced_ids = set()

    def add_note(message, product_ids=()):
        if note_product_id is None or note_product_id in product_ids:
            notes.append(message)

    for product_ids, rule in cautions:
        names = [product_by_id[item]["name"] for item in product_ids if item in product_by_id]
        kind = _caution_kind(rule)
        if kind == "separate_times":
            add_note("주의: {} 조합은 가능한 경우 아침·저녁 시간대를 나누는 방법을 고려하세요.".format(" / ".join(names)), product_ids)
        elif kind == "different_days":
            add_note("주의: {} 조합은 서로 다른 날 사용하는 방법을 고려할 수 있으나, 요일·빈도 근거가 없어 자동 배치하지 않았습니다.".format(" / ".join(names)), product_ids)
        elif kind == "introductory_guidance":
            add_note("주의: {} 조합은 글라이콜릭산 도입 초기의 안내입니다. 사용 시작 시점과 피부 적응 여부를 확인할 수 없어 자동 배치 제약으로 적용하지 않았습니다.".format(" / ".join(names)), product_ids)
        else:
            add_note("주의: {} 조합은 안내만 표시하고 자동 시간대 분리 제약으로 적용하지 않았습니다.".format(" / ".join(names)), product_ids)

    for product in products:
        product_id = product["id"]
        ingredient_ids = product.get("ingredient_ids", [])
        if not ingredient_ids:
            unplaced.append(product_id)
            add_note("{}: 주요 성분이 없어 루틴에 배치하지 않았습니다.".format(product["name"]), (product_id,))
            continue
        evidenced_times = []
        missing_evidence = []
        for ingredient_id in ingredient_ids:
            ingredient = ingredients.get(ingredient_id)
            times = _times_for_ingredient(ingredient) if ingredient else set()
            if times:
                evidenced_times.append(times)
            else:
                missing_evidence.append(ingredient_id)

        if evidenced_times:
            allowed = set.intersection(*evidenced_times)
            evidenced_ids.add(product_id)
            if missing_evidence:
                add_note("{}: 일부 성분의 시간대 근거가 없어 확인된 성분 근거만 적용했습니다.".format(product["name"]), (product_id,))
            if not allowed:
                unplaced.append(product_id)
                add_note("{}: 근거가 확인된 성분별 권장 시간대의 교집합이 없습니다.".format(product["name"]), (product_id,))
                continue
        else:
            allowed = set(TIME_ORDER)
            add_note("{}: 기본 배치(시간대 근거 없음). 아침·저녁 표시는 하루 두 번 사용 권장이 아닙니다.".format(product["name"]), (product_id,))
        allowed_by_id[product_id] = allowed

    separations = {
        frozenset(product_ids) for product_ids, rule in cautions
        if _caution_kind(rule) == "separate_times"
    }
    conflict_assignments = _assign_conflicts(allowed_by_id, conflicts, separations)
    for product_id, time in conflict_assignments.items():
        if time is None:
            unplaced.append(product_id)
            add_note("{}: 충돌 규칙 때문에 배치 가능한 시간대가 없습니다.".format(product_by_id[product_id]["name"]), (product_id,))
        else:
            assigned[time].append(product_by_id[product_id])

    for product in products:
        product_id = product["id"]
        if product_id in conflict_assignments or product_id not in allowed_by_id:
            continue
        available = allowed_by_id[product_id]

        caution_neighbors = set()
        for product_ids, rule in cautions:
            if _caution_kind(rule) == "separate_times" and product_id in product_ids:
                caution_neighbors.update(item for item in product_ids if item != product_id)
        if len(available) > 1 and caution_neighbors:
            separated = {
                time for time in available
                if not any(other_id in {p["id"] for p in assigned[time]} for other_id in caution_neighbors)
            }
            if separated:
                available = separated

        if product_id not in evidenced_ids and not caution_neighbors:
            chosen_times = sorted(available, key=TIME_ORDER.index)
        else:
            chosen = min(available, key=lambda time: (len(assigned[time]), TIME_ORDER.index(time)))
            chosen_times = [chosen]
        for time in chosen_times:
            assigned[time].append(product)

    slots = []
    for time in TIME_ORDER:
        items = assigned[time]
        if not items:
            continue
        items.sort(key=lambda p: (
            CATEGORY_ORDER.index(p["category"]) if p["category"] in CATEGORY_ORDER else len(CATEGORY_ORDER),
            p["id"],
        ))
        slots.append({"days": [], "time": time, "product_ids": [p["id"] for p in items]})

    if slots:
        add_note("요일 구분 없음 · 사용 빈도는 제품 안내를 따르세요")
        add_note("제품 종류 순서는 임시 기준(toner → serum → cream → mask → other)이며 사용 순서의 근거를 뜻하지 않습니다.")
    if not slots and not unplaced and not products:
        add_note("등록된 제품이 없습니다.")
    return {"slots": slots, "unplaced_ids": unplaced, "notes": notes}
