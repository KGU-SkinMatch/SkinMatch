"""BE2 구매 예정 제품 미리보기. 미리보기 중 사용자 상태 파일은 변경하지 않는다."""

import uuid

from . import storage
from .routine import _build_routine


def _load_analyzer():
    try:
        from .analysis import analyze_products
    except ImportError as error:
        raise RuntimeError(
            "BE1의 src.backend.analysis.analyze_products가 준비되어야 구매 시뮬레이션을 실행할 수 있습니다."
        ) from error
    return analyze_products


def _candidate_pairs(pairs, candidate_id):
    return {
        "matches": [m for m in pairs["matches"] if candidate_id in m["product_ids"]],
        "unruled_pairs": [p for p in pairs["unruled_pairs"] if candidate_id in p],
        "unknown_combinations": [
            item for item in pairs["unknown_combinations"] if candidate_id in item["product_ids"]
        ],
    }


def simulate_purchase(state, candidate, catalog):
    """기존 SimulationResult 6개 키를 유지해 후보 비교 결과를 반환한다."""
    clean_state = storage.normalize_state(state, catalog)
    if clean_state["skin_type"] is None:
        raise ValueError("구매 시뮬레이션을 하려면 피부 타입을 먼저 선택해야 합니다.")

    candidate_input = storage.normalize_product(candidate, catalog)
    candidate_product = dict(candidate_input)
    candidate_product["id"] = "preview-" + uuid.uuid4().hex
    temporary_state = {
        "skin_type": clean_state["skin_type"],
        "products": clean_state["products"] + [candidate_product],
    }
    analyze_products = _load_analyzer()
    analysis = analyze_products(temporary_state, catalog)
    candidate_id = candidate_product["id"]
    candidate_pairs = _candidate_pairs(analysis["pairs"], candidate_id)

    # 기존 제품끼리의 분석은 별도 호출하고 notes로 구분한다. 반환 스키마는 바꾸지 않는다.
    existing_analysis = analyze_products(clean_state, catalog)
    existing_pairs = existing_analysis["pairs"]

    skin_fit = next(
        (item for item in analysis["skin"]["product_fits"] if item["product_id"] == candidate_id),
        {"product_id": candidate_id, "status": "unknown", "reasons": ["피부 적합성 결과가 없습니다."]},
    )
    routine = _build_routine(
        temporary_state["products"], analysis, catalog, note_product_id=candidate_id,
    )
    placements = []
    for slot in routine["slots"]:
        if candidate_id in slot["product_ids"]:
            placements.append({
                "days": slot["days"],
                "time": slot["time"],
                "step": slot["product_ids"].index(candidate_id) + 1,
            })

    notes = list(skin_fit["reasons"])
    if candidate_pairs["unknown_combinations"]:
        notes.append("후보 제품과 보유 제품 사이에 판단 근거가 등록되지 않은 성분 조합이 있습니다.")
    if candidate_pairs["unruled_pairs"]:
        notes.append("후보 제품과 보유 제품 사이에 등록된 조합 규칙이 없는 제품쌍이 있습니다.")
    if not placements:
        notes.append("후보 제품의 루틴 위치를 확인할 수 없습니다. 시간대 근거 또는 충돌 조건을 확인하세요.")
    notes.extend(routine["notes"])
    for product_ids, rule in (
        (match["product_ids"], match["rule"])
        for match in candidate_pairs["matches"]
        if match["rule"].get("level") == "caution" and "conditions" not in match["rule"]
    ):
        notes.append("후보 관련 주의: {}".format(rule["reason"]))

    existing_matches = existing_pairs.get("matches", [])
    existing_unknown = existing_pairs.get("unknown_combinations", [])
    existing_unruled = existing_pairs.get("unruled_pairs", [])
    if existing_matches or existing_unknown or existing_unruled:
        notes.append("[기존 보유 제품 간 결과] 후보 제품과 별개로 기존 제품 사이의 조합 결과가 있습니다.")
        for match in existing_matches:
            names = " / ".join(match["product_ids"])
            rule = match["rule"]
            if "conditions" in rule:
                notes.append("기존 제품 {}: 주의 · 조건 확인 — {}".format(names, rule["conditions"]))
            else:
                notes.append("기존 제품 {}: {} — {}".format(names, rule["level"], rule["reason"]))
        if existing_unknown:
            notes.append("기존 제품 사이에 판단 정보가 부족한 성분 조합이 있습니다.")
        if existing_unruled:
            notes.append("기존 제품 사이에 등록된 규칙이 없는 제품쌍이 있습니다.")

    has_conflict = any(m["rule"].get("level") == "conflict" for m in candidate_pairs["matches"])
    has_caution = any(
        m["rule"].get("level") == "caution" and "conditions" not in m["rule"]
        for m in candidate_pairs["matches"]
    )
    if has_conflict or skin_fit["status"] == "unsuitable":
        summary = "review_required"
        notes.append("후보 제품에 충돌 또는 피부 부적합 판정이 있어 추가 확인이 필요합니다.")
    elif has_caution:
        summary = "conditional"
        notes.append("후보 제품에 주의 판정이 있습니다. 제품 사용 지침과 피부 반응을 확인하세요.")
    else:
        summary = "insufficient_data"
        notes.append("후보 제품을 판단하기 위한 정보가 충분하지 않습니다.")

    if skin_fit["status"] == "unknown":
        notes.append("후보 제품의 피부 적합성 정보가 부족합니다.")
    if candidate_pairs["unknown_combinations"] or candidate_pairs["unruled_pairs"]:
        notes.append("후보 관련 미확인 정보는 종합 판정과 별도로 확인해야 합니다.")

    return {
        "candidate": candidate_product,
        "pairs": candidate_pairs,
        "skin_fit": skin_fit,
        "placements": placements,
        "summary": summary,
        "notes": notes,
    }
