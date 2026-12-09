"""Analysis result tab (FE2, FR-02) following UI-04, UI-05, UI-06 and DEC-003."""

from __future__ import annotations

import tkinter as tk
from itertools import combinations
from tkinter import ttk
from typing import Any, Callable

from src.frontend.guidance_view import insert_guidance_details, show_guidance_summary
from src.frontend.weekly_view import edit_preferences, show_weekly_plan

# Design tokens aligned with SkinMatch_UI_Design_v1.html (00 디자인 시스템)
_COLORS = {
    "bg_ivory": "#FAF8F3",
    "surface": "#FFFFFF",
    "border": "#E3E7DF",
    "border_alt": "#CBD8CC",
    "header_bg": "#D9EEE7",
    "mint": "#A9D9CF",
    "primary": "#254D46",
    "text": "#25413B",
    "text_sub": "#395C53",
    "muted": "#617169",
    "banner_bg": "#E2F0E9",
    "banner_border": "#D2DFD3",
    "metric_conflict_bg": "#FCECE8",
    "metric_conflict_fg": "#A63838",
    "metric_caution_bg": "#FFF3DD",
    "metric_caution_fg": "#946018",
    "metric_product_bg": "#E3F1E9",
    "metric_product_fg": "#365C43",
    "bad_bg": "#FBE8E5",
    "bad_fg": "#A63838",
    "warn_bg": "#FFF1D8",
    "warn_fg": "#946018",
    "good_bg": "#E1EAE2",
    "good_fg": "#365C43",
    "unknown_bg": "#EEEEEE",
    "unknown_fg": "#555555",
    "table_head_bg": "#F1F5EF",
    "table_head_fg": "#52665A",
    "matrix_head_bg": "#EEF5F1",
    "mini_bg": "#F1EEE9",
    "am_bg": "#FFF3DF",
    "pm_bg": "#EEEBF7",
    "btn_off_bg": "#E7EAE5",
    "btn_off_fg": "#858E86",
    "empty_bg": "#FAFBF8",
}

_FONT_FAMILY = "Malgun Gothic"
_SKIN_LABELS = {
    "dry": "건성",
    "oily": "지성",
    "combination": "복합성",
    "dehydrated_oily": "수부지",
    "sensitive": "민감성",
}
_DAY_ORDER = [
    ("mon", "월"),
    ("tue", "화"),
    ("wed", "수"),
    ("thu", "목"),
    ("fri", "금"),
    ("sat", "토"),
    ("sun", "일"),
]
_TIME_LABELS = {"am": "아침", "pm": "저녁"}
_RULE_LEVEL_INFO = {
    "conflict": ("충돌", "bad"),
    "caution": ("주의", "warn"),
}
_PRODUCT_FIT_INFO = {
    "unsuitable": ("부적합", "bad"),
    "unknown": ("판단 정보 부족", "unknown"),
    "no_flag": ("확인된 부적합 없음", "good"),
}
_INGREDIENT_FIT_INFO = {
    "recommended": ("권장", "good"),
    "unsuitable": ("부적합", "bad"),
    "neutral": ("중립", "unknown"),
}

_DISCLAIMER_TEXT = (
    "분석 결과는 참고용입니다. 실제 농도·제형·사용량·개인별 피부 반응에 따라 달라질 수 있습니다."
)
_NO_RULE_SAFETY_TEXT = "규칙 미등록 조합은 안전 판정하지 않습니다."
_RECOMMEND_NOTICE_TEXT = "권장 목록은 병용 안전성이나 구매 적합성을 보장하지 않습니다."

_MATRIX_PAGE_SIZE = 4
_PAIR_PAGE_SIZE = 2
_FIT_PAGE_SIZE = 3


def _build_product_labels(products: list[dict[str, Any]]) -> dict[str, str]:
    name_counts: dict[str, int] = {}
    for product in products:
        name = str(product.get("name", ""))
        name_counts[name] = name_counts.get(name, 0) + 1
    labels: dict[str, str] = {}
    for product in products:
        pid = str(product.get("id", ""))
        name = str(product.get("name", pid))
        labels[pid] = f"{name} ({pid})" if name_counts.get(name, 0) > 1 else name
    return labels


def _build_ingredient_index(catalog: dict[str, Any]) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
    by_id: dict[str, dict[str, Any]] = {}
    names: dict[str, str] = {}
    for item in catalog.get("ingredients", []):
        iid = str(item.get("id", ""))
        by_id[iid] = item
        names[iid] = str(item.get("name", iid))
    return by_id, names


def _truncate_text(text: str, limit: int = 38) -> str:
    clean = " ".join(text.split())
    if len(clean) <= limit:
        return clean
    return f"{clean[:limit - 1]}…"


def _pair_key(left_id: str, right_id: str) -> frozenset[str]:
    return frozenset((left_id, right_id))


def _build_matrix_model(
    products: list[dict[str, Any]],
    pairs: dict[str, Any],
    guidance_pairs=(),
    caution_only: bool = False,
) -> dict[str, Any]:
    """Build a symmetric matrix with products involved in cautions first."""
    unknown_pair_keys = {
        _pair_key(str(item["product_ids"][0]), str(item["product_ids"][1]))
        for item in pairs.get("unknown_combinations", [])
        if len(item.get("product_ids", [])) == 2
    }
    level_by_pair: dict[frozenset[str], set[str]] = {}
    for match in pairs.get("matches", []):
        pids = match.get("product_ids", [])
        if len(pids) != 2:
            continue
        key = _pair_key(str(pids[0]), str(pids[1]))
        rule = match.get("rule", {})
        level = "conditional_caution" if "conditions" in rule else rule.get("level", "")
        level_by_pair.setdefault(key, set()).add(level)
    caution_pairs = {
        key for key, levels in level_by_pair.items() if levels & {"caution", "conditional_caution"}
    }
    caution_products = set().union(*caution_pairs)
    ordered_products = sorted(
        (item for item in products if not caution_only or item["id"] in caution_products),
        key=lambda item: (item["id"] not in caution_products, item["id"]),
    )

    cells: dict[tuple[str, str], tuple[str, str]] = {}
    for row_prod in ordered_products:
        row_id = str(row_prod.get("id", ""))
        for col_prod in ordered_products:
            col_id = str(col_prod.get("id", ""))
            if row_id == col_id:
                cells[(row_id, col_id)] = ("—", "diag")
                continue
            key = _pair_key(row_id, col_id)
            if caution_only and key not in caution_pairs:
                cells[(row_id, col_id)] = ("", "diag")
                continue
            levels = level_by_pair.get(key, set())
            has_unknown = key in unknown_pair_keys
            if "conflict" in levels:
                text = "충돌\n(일부 미확인)" if has_unknown else "충돌"
                cells[(row_id, col_id)] = (text, "bad")
            elif "caution" in levels:
                text = "주의\n(일부 미확인)" if has_unknown else "주의"
                cells[(row_id, col_id)] = (text, "warn")
            elif "conditional_caution" in levels:
                text = "주의 · 조건 확인"
                if has_unknown:
                    text += "\n(일부 미확인)"
                cells[(row_id, col_id)] = (text, "warn")
            else:
                cells[(row_id, col_id)] = ("—", "unknown")
            if key in guidance_pairs:
                text, kind = cells[(row_id, col_id)]
                cells[(row_id, col_id)] = (
                    "미확인\n참고 안내" if kind == "unknown" else f"{text}\n참고 안내",
                    "guide" if kind == "unknown" else kind,
                )

    return {
        "products": ordered_products,
        "cells": cells,
        "unknown_pair_keys": unknown_pair_keys,
        "caution_pairs": caution_pairs,
    }


def _build_pair_cards(
    pairs: dict[str, Any],
    product_labels: dict[str, str],
    ingredient_names: dict[str, str],
    unknown_pair_keys: set[frozenset[str]],
) -> list[dict[str, Any]]:
    """Preserve BE return order for matches followed by unruled_pairs."""
    cards: list[dict[str, Any]] = []
    for match in pairs.get("matches", []):
        pids = match.get("product_ids", [])
        if len(pids) != 2:
            continue
        left_id, right_id = str(pids[0]), str(pids[1])
        rule = match.get("rule", {})
        rule_pair = rule.get("pair", [])
        ing_left = ingredient_names.get(str(rule_pair[0]), str(rule_pair[0])) if len(rule_pair) >= 1 else ""
        ing_right = ingredient_names.get(str(rule_pair[1]), str(rule_pair[1])) if len(rule_pair) >= 2 else ""
        level = str(rule.get("level", ""))
        badge_text, badge_kind = _RULE_LEVEL_INFO.get(level, (level, "unknown"))
        if "conditions" in rule:
            badge_text, badge_kind = "주의 · 조건 확인", "warn"
        has_partial = _pair_key(left_id, right_id) in unknown_pair_keys
        cards.append(
            {
                "kind": "match",
                "pair_key": _pair_key(left_id, right_id),
                "product_ids": (left_id, right_id),
                "title": f"{product_labels.get(left_id, left_id)} × {product_labels.get(right_id, right_id)}",
                "subtitle": f"{ing_left} × {ing_right}" + (" · 일부 미확인 포함" if has_partial else ""),
                "solution": rule.get("conditions") or rule.get("fix") or rule.get("reason", ""),
                "badge_text": f"{badge_text}·일부 미확인" if has_partial else badge_text,
                "badge_kind": badge_kind,
            }
        )

    for pair in pairs.get("unruled_pairs", []):
        if len(pair) != 2:
            continue
        left_id, right_id = str(pair[0]), str(pair[1])
        cards.append(
            {
                "kind": "unruled",
                "pair_key": _pair_key(left_id, right_id),
                "product_ids": (left_id, right_id),
                "title": f"{product_labels.get(left_id, left_id)} × {product_labels.get(right_id, right_id)}",
                "subtitle": "이 제품쌍에 등록된 규칙 없음",
                "solution": "개별 조합 판단 정보 부족 (상세 창에서 확인)",
                "badge_text": "규칙 없음",
                "badge_kind": "unknown",
            }
        )
    return cards


def _describe_empty_recommendations(state: dict[str, Any], catalog: dict[str, Any]) -> str:
    skin_type = state.get("skin_type")
    if skin_type is None:
        return "피부 타입 미선택: 내 화장대에서 피부 타입을 선택하면 권장 성분을 확인할 수 있습니다."
    has_catalog_recommended = any(
        item.get("skin_fit", {}).get(skin_type, {}).get("status") == "recommended"
        for item in catalog.get("ingredients", [])
    )
    if not has_catalog_recommended:
        skin_label = _SKIN_LABELS.get(str(skin_type), str(skin_type))
        return f"{skin_label} 피부 타입에 대해 카탈로그에 등록된 권장 근거 성분이 없습니다."
    return "확인된 권장 성분을 보유 제품으로 이미 모두 포함하고 있습니다."


def _extract_ingredient_fits(
    product: dict[str, Any],
    skin_type: str,
    ingredient_by_id: dict[str, dict[str, Any]],
) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    skin_label = _SKIN_LABELS.get(skin_type, skin_type)
    for iid in product.get("ingredient_ids", []):
        ing = ingredient_by_id.get(str(iid), {})
        name = str(ing.get("name", iid))
        note = ing.get("skin_fit", {}).get(skin_type)
        if note is None:
            items.append(
                {
                    "name": name,
                    "label": "정보 부족",
                    "kind": "unknown",
                    "reason": f"{skin_label} 판단 정보 부족",
                }
            )
        else:
            status = str(note.get("status", ""))
            label, kind = _INGREDIENT_FIT_INFO.get(status, (status, "unknown"))
            items.append(
                {
                    "name": name,
                    "label": label,
                    "kind": kind,
                    "reason": str(note.get("reason", "")),
                }
            )
    return items


def _format_routine_rows(
    routine: dict[str, Any],
    product_labels: dict[str, str],
) -> list[tuple[str, str, str]]:
    slots_by_cell: dict[tuple[str, str], list[str]] = {}
    for slot in routine.get("slots", []):
        time_key = str(slot.get("time", ""))
        names = [product_labels.get(str(pid), str(pid)) for pid in slot.get("product_ids", [])]
        step_text = " → ".join(f"{idx}. {name}" for idx, name in enumerate(names, start=1))
        for day_key in slot.get("days", []) or [""]:
            if step_text:
                slots_by_cell.setdefault((str(day_key), time_key), []).append(step_text)

    has_dayless = any(("", time) in slots_by_cell for time in ("am", "pm"))
    day_order = [("", "요일 구분 없음")] if has_dayless else []
    if not has_dayless or any(day for day, _ in slots_by_cell):
        day_order.extend(_DAY_ORDER)
    rows: list[tuple[str, str, str]] = []
    for day_key, day_label in day_order:
        am_parts = slots_by_cell.get((day_key, "am"), [])
        pm_parts = slots_by_cell.get((day_key, "pm"), [])
        am_text = " / ".join(am_parts) if am_parts else "배치 없음"
        pm_text = " / ".join(pm_parts) if pm_parts else "배치 없음"
        rows.append((day_label, am_text, pm_text))
    return rows


_DAY_INDEX = {key: idx for idx, (key, _) in enumerate(_DAY_ORDER)}


def _format_day_ranges(days: list[Any]) -> str:
    """Format day keys into Korean ranges only for genuinely consecutive runs."""
    indices: set[int] = set()
    extras: list[str] = []
    for raw in days:
        key = str(raw)
        if key in _DAY_INDEX:
            indices.add(_DAY_INDEX[key])
        elif key and key not in extras:
            extras.append(key)

    ordered = sorted(indices)
    parts: list[str] = []
    idx = 0
    while idx < len(ordered):
        start = ordered[idx]
        end = start
        while idx + 1 < len(ordered) and ordered[idx + 1] == end + 1:
            idx += 1
            end = ordered[idx]
        if end - start >= 2:
            parts.append(f"{_DAY_ORDER[start][1]}~{_DAY_ORDER[end][1]}")
        else:
            for pos in range(start, end + 1):
                parts.append(_DAY_ORDER[pos][1])
        idx += 1

    parts.extend(extras)
    return ", ".join(parts)


def _format_routine_preview(
    routine: dict[str, Any],
    product_labels: dict[str, str],
) -> tuple[str, str]:
    by_time: dict[str, list[str]] = {"am": [], "pm": []}
    for slot in routine.get("slots", []):
        time_key = str(slot.get("time", ""))
        if time_key not in by_time:
            continue
        day_label = _format_day_ranges(slot.get("days", []))
        names = [product_labels.get(str(pid), str(pid)) for pid in slot.get("product_ids", [])]
        if names:
            steps = " → ".join(f"{idx}. {name}" for idx, name in enumerate(names, start=1))
            prefix = f"[{day_label}] " if day_label else ""
            by_time[time_key].append(f"{prefix}{steps}")

    am_summary = "\n".join(by_time["am"][:2]) if by_time["am"] else "배치된 아침 루틴 없음"
    pm_summary = "\n".join(by_time["pm"][:2]) if by_time["pm"] else "배치된 저녁 루틴 없음"
    if len(by_time["am"]) > 2:
        am_summary += f"\n외 {len(by_time['am']) - 2}건 (루틴 상세에서 확인)"
    if len(by_time["pm"]) > 2:
        pm_summary += f"\n외 {len(by_time['pm']) - 2}건 (루틴 상세에서 확인)"
    return am_summary, pm_summary


def create_analysis_tab(
    parent: ttk.Notebook,
    get_state: Callable[[], dict[str, Any]],
    on_state_saved: Callable[[dict[str, Any]], None],  # noqa: ARG001 (contract param, analysis does not save)
    catalog: dict[str, Any],
    actions: dict[str, Callable[..., Any]],
) -> tuple[ttk.Frame, Callable[[], None]]:
    """Create the FR-02 analysis tab frame and return `(frame, refresh)`."""
    del on_state_saved  # Analysis tab is read-only and never persists state.

    root_frame = ttk.Frame(parent)
    style = ttk.Style()
    style.configure(
        "Analysis.Treeview",
        background=_COLORS["surface"],
        fieldbackground=_COLORS["surface"],
        foreground=_COLORS["text"],
        rowheight=25,
        font=(_FONT_FAMILY, 9),
    )
    style.configure(
        "Analysis.Treeview.Heading",
        background=_COLORS["table_head_bg"],
        foreground=_COLORS["table_head_fg"],
        font=(_FONT_FAMILY, 9, "bold"),
    )

    container = tk.Frame(root_frame, bg=_COLORS["bg_ivory"], padx=18, pady=10)
    container.pack(fill="both", expand=True)
    container.columnconfigure(0, weight=1)
    container.rowconfigure(0, weight=0)  # Header
    container.rowconfigure(1, weight=0)  # Banner
    container.rowconfigure(2, weight=1)  # Body (UI-05 / UI-04 / UI-06)

    # Session view state
    view_state: dict[str, Any] = {
        "mode": "empty",  # "empty" | "summary" | "routine"
        "has_analyzed_once": False,
        "invalidated": False,
        "snapshot": None,  # {"state": ..., "analysis": ..., "routine": ..., "routine_error": ...}
        "error_message": None,
        "matrix_page": 0,
        "pair_page": 0,
        "caution_only": False,
        "fit_page": 0,
        "selected_fit_index": 0,
        "open_dialogs": [],
    }

    # --- Header (shared look across UI-04 / UI-05 / UI-06) ---
    header_frame = tk.Frame(
        container,
        bg=_COLORS["header_bg"],
        highlightthickness=1,
        highlightbackground=_COLORS["border"],
        padx=18,
        pady=10,
    )
    header_frame.grid(row=0, column=0, sticky="ew", pady=(0, 8))
    header_frame.columnconfigure(0, weight=1)
    header_frame.columnconfigure(1, weight=0)

    header_text_frame = tk.Frame(header_frame, bg=_COLORS["header_bg"])
    header_text_frame.grid(row=0, column=0, sticky="w")

    eyebrow_label = tk.Label(
        header_text_frame,
        text="COMPATIBILITY LAB",
        bg=_COLORS["header_bg"],
        fg=_COLORS["primary"],
        font=(_FONT_FAMILY, 8, "bold"),
    )
    eyebrow_label.pack(anchor="w")

    title_label = tk.Label(
        header_text_frame,
        text="분석 결과",
        bg=_COLORS["header_bg"],
        fg=_COLORS["primary"],
        font=(_FONT_FAMILY, 17, "bold"),
    )
    title_label.pack(anchor="w")

    subtitle_label = tk.Label(
        header_text_frame,
        text="최신 화장대를 분석해 성분 궁합과 루틴을 확인해 볼까요?",
        bg=_COLORS["header_bg"],
        fg=_COLORS["text_sub"],
        font=(_FONT_FAMILY, 10),
    )
    subtitle_label.pack(anchor="w")

    header_btn_frame = tk.Frame(header_frame, bg=_COLORS["header_bg"])
    header_btn_frame.grid(row=0, column=1, sticky="e")

    header_action_btn = tk.Button(
        header_btn_frame,
        text="분석하기",
        bg=_COLORS["primary"],
        fg=_COLORS["surface"],
        activebackground=_COLORS["text_sub"],
        activeforeground=_COLORS["surface"],
        relief="flat",
        padx=14,
        pady=7,
        font=(_FONT_FAMILY, 10, "bold"),
        cursor="hand2",
    )
    header_action_btn.pack(side="right")

    # --- Banner ---
    banner_frame = tk.Frame(
        container,
        bg=_COLORS["banner_bg"],
        highlightthickness=1,
        highlightbackground=_COLORS["banner_border"],
        padx=12,
        pady=6,
    )
    banner_frame.grid(row=1, column=0, sticky="ew", pady=(0, 8))
    banner_label = tk.Label(
        banner_frame,
        text=_DISCLAIMER_TEXT,
        bg=_COLORS["banner_bg"],
        fg=_COLORS["primary"],
        font=(_FONT_FAMILY, 9),
        anchor="w",
        justify="left",
    )
    banner_label.pack(fill="x")

    # --- Body holder ---
    body_frame = tk.Frame(container, bg=_COLORS["bg_ivory"])
    body_frame.grid(row=2, column=0, sticky="nsew")
    body_frame.columnconfigure(0, weight=1)
    body_frame.rowconfigure(0, weight=1)

    def _clear_body() -> None:
        for child in body_frame.winfo_children():
            child.destroy()

    def _register_dialog(dialog: tk.Toplevel) -> None:
        view_state["open_dialogs"].append(dialog)

        def _on_destroy(event: tk.Event) -> None:
            if event.widget is dialog and dialog in view_state["open_dialogs"]:
                view_state["open_dialogs"].remove(dialog)

        dialog.bind("<Destroy>", _on_destroy, add="+")

    def _close_all_dialogs() -> None:
        for dialog in list(view_state["open_dialogs"]):
            if dialog in view_state["open_dialogs"]:
                view_state["open_dialogs"].remove(dialog)
            try:
                if dialog.winfo_exists():
                    dialog.destroy()
            except tk.TclError:
                pass

    def _set_banner(text: str, kind: str = "info") -> None:
        if kind == "error":
            bg, border, fg = _COLORS["bad_bg"], _COLORS["bad_fg"], _COLORS["bad_fg"]
        elif kind == "warn":
            bg, border, fg = _COLORS["warn_bg"], _COLORS["warn_fg"], _COLORS["warn_fg"]
        else:
            bg, border, fg = _COLORS["banner_bg"], _COLORS["banner_border"], _COLORS["primary"]
        banner_frame.configure(bg=bg, highlightbackground=border)
        banner_label.configure(bg=bg, fg=fg, text=text)

    def _make_badge(parent_widget: tk.Widget, text: str, kind: str) -> tk.Label:
        bg_map = {
            "bad": (_COLORS["bad_bg"], _COLORS["bad_fg"]),
            "warn": (_COLORS["warn_bg"], _COLORS["warn_fg"]),
            "good": (_COLORS["good_bg"], _COLORS["good_fg"]),
            "unknown": (_COLORS["unknown_bg"], _COLORS["unknown_fg"]),
        }
        bg, fg = bg_map.get(kind, (_COLORS["unknown_bg"], _COLORS["unknown_fg"]))
        return tk.Label(
            parent_widget,
            text=text,
            bg=bg,
            fg=fg,
            padx=7,
            pady=2,
            font=(_FONT_FAMILY, 8, "bold"),
        )

    def _open_pair_detail_dialog(filter_pair_key: frozenset[str] | None = None) -> None:
        snapshot = view_state["snapshot"]
        if snapshot is None:
            return
        snap_state = snapshot["state"]
        analysis = snapshot["analysis"]
        pairs = analysis["pairs"]
        products = snap_state.get("products", [])
        product_labels = _build_product_labels(products)
        _, ingredient_names = _build_ingredient_index(catalog)

        dialog = tk.Toplevel(root_frame)
        _register_dialog(dialog)
        dialog.title("조합 분석 상세 내역")
        dialog.geometry("820x580")
        dialog.configure(bg=_COLORS["bg_ivory"])
        dialog.transient(root_frame.winfo_toplevel())

        top_bar = tk.Frame(dialog, bg=_COLORS["bg_ivory"], padx=14, pady=10)
        top_bar.pack(fill="x")
        tk.Label(
            top_bar,
            text="성분 조합 상세 내역 (일치 규칙 · 규칙 없음 · 판단 정보 부족)",
            bg=_COLORS["bg_ivory"],
            fg=_COLORS["primary"],
            font=(_FONT_FAMILY, 12, "bold"),
        ).pack(side="left")

        show_all_var = tk.BooleanVar(value=filter_pair_key is None)
        text_box_frame = tk.Frame(dialog, bg=_COLORS["surface"], padx=12, pady=8)
        text_box_frame.pack(fill="both", expand=True, padx=14, pady=(0, 8))

        text_widget = tk.Text(
            text_box_frame,
            wrap="word",
            bg=_COLORS["surface"],
            fg=_COLORS["text"],
            font=(_FONT_FAMILY, 10),
            relief="flat",
            padx=8,
            pady=8,
        )
        scrollbar = ttk.Scrollbar(text_box_frame, orient="vertical", command=text_widget.yview)
        text_widget.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        text_widget.pack(side="left", fill="both", expand=True)

        text_widget.tag_configure("h1", font=(_FONT_FAMILY, 11, "bold"), foreground=_COLORS["primary"])
        text_widget.tag_configure("bad", font=(_FONT_FAMILY, 10, "bold"), foreground=_COLORS["bad_fg"])
        text_widget.tag_configure("warn", font=(_FONT_FAMILY, 10, "bold"), foreground=_COLORS["warn_fg"])
        text_widget.tag_configure("muted", font=(_FONT_FAMILY, 9), foreground=_COLORS["muted"])

        def _populate_details() -> None:
            active_key = None if show_all_var.get() else filter_pair_key
            text_widget.configure(state="normal")
            text_widget.delete("1.0", "end")

            unknown_items = [
                item
                for item in pairs.get("unknown_combinations", [])
                if active_key is None
                or (
                    len(item.get("product_ids", [])) == 2
                    and _pair_key(str(item["product_ids"][0]), str(item["product_ids"][1])) == active_key
                )
            ]
            unknown_keys = {
                _pair_key(str(item["product_ids"][0]), str(item["product_ids"][1]))
                for item in pairs.get("unknown_combinations", [])
                if len(item.get("product_ids", [])) == 2
            }
            matches = [
                m
                for m in pairs.get("matches", [])
                if active_key is None
                or (
                    len(m.get("product_ids", [])) == 2
                    and _pair_key(str(m["product_ids"][0]), str(m["product_ids"][1])) == active_key
                )
            ]
            unruled = [
                pair
                for pair in pairs.get("unruled_pairs", [])
                if active_key is None
                or (len(pair) == 2 and _pair_key(str(pair[0]), str(pair[1])) == active_key)
            ]

            text_widget.insert("end", f"1. 일치 규칙 ( {len(matches)}건 )\n", "h1")
            if not matches:
                text_widget.insert("end", "  - 일치한 규칙이 없습니다.\n\n", "muted")
            else:
                for idx, match in enumerate(matches, start=1):
                    pids = match.get("product_ids", [])
                    p1 = product_labels.get(str(pids[0]), str(pids[0]))
                    p2 = product_labels.get(str(pids[1]), str(pids[1]))
                    rule = match.get("rule", {})
                    level = str(rule.get("level", ""))
                    level_text, level_tag = _RULE_LEVEL_INFO.get(level, (level, "muted"))
                    if "conditions" in rule:
                        level_text, level_tag = "주의 · 조건 확인", "warn"
                    r_pair = rule.get("pair", [])
                    i1 = ingredient_names.get(str(r_pair[0]), str(r_pair[0])) if len(r_pair) >= 1 else ""
                    i2 = ingredient_names.get(str(r_pair[1]), str(r_pair[1])) if len(r_pair) >= 2 else ""
                    partial_note = (
                        " [일부 미확인 조합 포함]"
                        if _pair_key(str(pids[0]), str(pids[1])) in unknown_keys
                        else ""
                    )
                    text_widget.insert("end", f"  {idx}) {p1} × {p2} — ")
                    text_widget.insert("end", f"[{level_text}]{partial_note}\n", level_tag if level_tag in ("bad", "warn") else "muted")
                    text_widget.insert("end", f"     성분 조합: {i1} × {i2}\n")
                    if "conditions" in rule:
                        text_widget.insert("end", f"     적용 조건: {rule['conditions']}\n")
                    text_widget.insert("end", f"     이유: {rule.get('reason', '')}\n")
                    text_widget.insert("end", f"     해결 방법: {rule.get('fix', '')}\n")
                    text_widget.insert("end", f"     출처: {rule.get('source', '')}\n\n", "muted")

            entries = (
                snapshot.get("guidance", []) if active_key is None
                else snapshot.get("pair_guidance", {}).get(active_key, [])
            )
            insert_guidance_details(text_widget, entries, product_labels)

            text_widget.insert("end", f"2. 규칙 없는 제품쌍 ( {len(unruled)}건 )\n", "h1")
            if not unruled:
                text_widget.insert("end", "  - 해당 제품쌍이 없습니다.\n\n", "muted")
            else:
                for idx, pair in enumerate(unruled, start=1):
                    p1 = product_labels.get(str(pair[0]), str(pair[0]))
                    p2 = product_labels.get(str(pair[1]), str(pair[1]))
                    text_widget.insert(
                        "end",
                        f"  {idx}) {p1} × {p2} — 이 제품쌍에 등록된 규칙 없음\n",
                    )
                text_widget.insert("end", f"  ※ {_NO_RULE_SAFETY_TEXT}\n\n", "muted")

            text_widget.insert("end", f"3. 판단 정보 부족 — 미등록 개별 성분 조합 ({len(unknown_items)}건)\n", "h1")
            if not unknown_items:
                text_widget.insert("end", "  - 미등록 개별 성분 조합이 없습니다.\n\n", "muted")
            else:
                for idx, item in enumerate(unknown_items, start=1):
                    pids = item.get("product_ids", [])
                    iids = item.get("ingredient_ids", [])
                    p1 = product_labels.get(str(pids[0]), str(pids[0]))
                    p2 = product_labels.get(str(pids[1]), str(pids[1]))
                    ing1 = ingredient_names.get(str(iids[0]), str(iids[0]))
                    ing2 = ingredient_names.get(str(iids[1]), str(iids[1]))
                    same_note = " (동일 성분 조합 · 포함만으로 충돌/주의 부여 안 함)" if iids[0] == iids[1] else ""
                    text_widget.insert(
                        "end",
                        f"  {idx}) {p1}({ing1}) × {p2}({ing2}) — 판단 정보 부족{same_note}\n",
                    )
                text_widget.insert("end", "\n")

            text_widget.insert("end", f"{_DISCLAIMER_TEXT}\n", "muted")
            text_widget.configure(state="disabled")

        if filter_pair_key is not None:
            toggle_btn = tk.Checkbutton(
                top_bar,
                text="전체 제품쌍 보기",
                variable=show_all_var,
                command=_populate_details,
                bg=_COLORS["bg_ivory"],
                fg=_COLORS["primary"],
                selectcolor=_COLORS["surface"],
                font=(_FONT_FAMILY, 9, "bold"),
            )
            toggle_btn.pack(side="right")

        _populate_details()

        footer = tk.Frame(dialog, bg=_COLORS["bg_ivory"], padx=14, pady=8)
        footer.pack(fill="x")
        tk.Button(
            footer,
            text="닫기",
            command=dialog.destroy,
            bg=_COLORS["primary"],
            fg=_COLORS["surface"],
            relief="flat",
            padx=14,
            pady=5,
            font=(_FONT_FAMILY, 9, "bold"),
        ).pack(side="right")

    def _open_skin_detail_dialog() -> None:
        snapshot = view_state["snapshot"]
        if snapshot is None:
            return
        snap_state = snapshot["state"]
        analysis = snapshot["analysis"]
        skin_type = snap_state.get("skin_type")
        if skin_type is None:
            return
        skin_label = _SKIN_LABELS.get(str(skin_type), str(skin_type))
        products = snap_state.get("products", [])
        product_by_id = {str(p["id"]): p for p in products}
        product_labels = _build_product_labels(products)
        ingredient_by_id, ingredient_names = _build_ingredient_index(catalog)

        dialog = tk.Toplevel(root_frame)
        _register_dialog(dialog)
        dialog.title(f"피부 타입({skin_label}) 적합성 및 권장 성분 상세")
        dialog.geometry("760x540")
        dialog.configure(bg=_COLORS["bg_ivory"])
        dialog.transient(root_frame.winfo_toplevel())

        box = tk.Frame(dialog, bg=_COLORS["surface"], padx=12, pady=8)
        box.pack(fill="both", expand=True, padx=14, pady=12)
        text_widget = tk.Text(
            box,
            wrap="word",
            bg=_COLORS["surface"],
            fg=_COLORS["text"],
            font=(_FONT_FAMILY, 10),
            relief="flat",
            padx=8,
            pady=8,
        )
        scrollbar = ttk.Scrollbar(box, orient="vertical", command=text_widget.yview)
        text_widget.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        text_widget.pack(side="left", fill="both", expand=True)

        text_widget.tag_configure("h1", font=(_FONT_FAMILY, 11, "bold"), foreground=_COLORS["primary"])
        text_widget.tag_configure("muted", font=(_FONT_FAMILY, 9), foreground=_COLORS["muted"])

        text_widget.insert("end", f"1. 제품별 전체 판정 및 개별 성분 판정 ({skin_label})\n", "h1")
        fits = analysis["skin"].get("product_fits", [])
        if not fits:
            text_widget.insert("end", "  - 등록된 제품이 없습니다.\n\n", "muted")
        else:
            for fit in fits:
                pid = str(fit.get("product_id", ""))
                status = str(fit.get("status", ""))
                status_text, _ = _PRODUCT_FIT_INFO.get(status, (status, "unknown"))
                text_widget.insert("end", f"  • {product_labels.get(pid, pid)} — 전체 판정: {status_text}\n")
                reasons = fit.get("reasons", [])
                if reasons:
                    for reason in reasons:
                        text_widget.insert("end", f"     사유: {reason}\n")
                else:
                    text_widget.insert("end", "     사유: 확인된 부적합·정보 부족 항목 없음 (안전 보장 아님)\n", "muted")
                product = product_by_id.get(pid)
                if product is not None:
                    ing_fits = _extract_ingredient_fits(product, str(skin_type), ingredient_by_id)
                    ing_line = ", ".join(f"{item['name']}({item['label']})" for item in ing_fits)
                    text_widget.insert("end", f"     개별 성분(카탈로그 기준): {ing_line}\n\n", "muted")

        recommended_ids = analysis["skin"].get("recommended_ids", [])
        text_widget.insert("end", f"2. 보완·권장 성분 ({len(recommended_ids)}건)\n", "h1")
        if recommended_ids:
            for iid in recommended_ids:
                ing = ingredient_by_id.get(str(iid), {})
                note = ing.get("skin_fit", {}).get(skin_type, {})
                reason = note.get("reason", "")
                name = ingredient_names.get(str(iid), str(iid))
                text_widget.insert("end", f"  • {name}: {reason}\n")
            text_widget.insert("end", f"  ※ {_RECOMMEND_NOTICE_TEXT}\n\n", "muted")
        else:
            text_widget.insert("end", f"  - {_describe_empty_recommendations(snap_state, catalog)}\n\n", "muted")

        text_widget.insert("end", f"{_DISCLAIMER_TEXT}\n", "muted")
        text_widget.configure(state="disabled")

        tk.Button(
            dialog,
            text="닫기",
            command=dialog.destroy,
            bg=_COLORS["primary"],
            fg=_COLORS["surface"],
            relief="flat",
            padx=14,
            pady=5,
            font=(_FONT_FAMILY, 9, "bold"),
        ).pack(anchor="e", padx=14, pady=(0, 10))

    def _run_analysis() -> None:
        # Close any stale detail dialogs from previous snapshots before re-running.
        _close_all_dialogs()
        # Read state ONCE per button click and keep the single snapshot.
        snapshot_state = get_state()
        view_state["has_analyzed_once"] = True
        view_state["invalidated"] = False
        view_state["matrix_page"] = 0
        view_state["pair_page"] = 0
        view_state["fit_page"] = 0
        view_state["selected_fit_index"] = 0

        try:
            analysis = actions["analyze_products"](snapshot_state, catalog)
        except ValueError:
            view_state["snapshot"] = None
            view_state["error_message"] = (
                "error",
                "분석에 필요한 입력을 확인하지 못했습니다. 내 화장대의 제품과 성분을 확인한 뒤 다시 분석해 주세요.",
            )
            view_state["mode"] = "empty"
            _render()
            return
        except OSError:
            view_state["snapshot"] = None
            view_state["error_message"] = (
                "error",
                "데이터를 읽지 못해 분석하지 못했습니다. 프로그램을 다시 실행한 뒤 시도해 주세요.",
            )
            view_state["mode"] = "empty"
            _render()
            return

        routine = None
        routine_error: str | None = None
        preferences = {}
        preference_error = False
        weekly_builder = actions.get("build_weekly_routine")
        if snapshot_state.get("skin_type") is not None:
            try:
                if weekly_builder:
                    try:
                        preferences = actions["load_routine_preferences"]()
                    except (ValueError, OSError):
                        preference_error = True
                    routine = weekly_builder(snapshot_state["products"], analysis, catalog, preferences)
                else:
                    routine = actions["build_routine"](snapshot_state["products"], analysis, catalog)
            except (ValueError, OSError):
                routine_error = (
                    "루틴을 만들지 못했습니다. 궁합·피부 결과는 유효합니다. 잠시 후 다시 분석해 주세요."
                )

        lookup = actions.get("find_guidance")
        guidance = lookup(snapshot_state) if lookup else []
        pair_guidance = {}
        related_ids = {
            pid for item in guidance if item["entry"]["scope"] == "between_products"
            for pid in item["product_ids"]
        }
        for first, second in combinations(
            (p for p in snapshot_state["products"] if p["id"] in related_ids), 2
        ):
            entries = [
                item for item in lookup(dict(snapshot_state, products=[first, second]))
                if item["entry"]["scope"] == "between_products"
            ]
            if entries:
                pair_guidance[_pair_key(first["id"], second["id"])] = entries
        view_state["snapshot"] = {
            "state": snapshot_state,
            "guidance": guidance,
            "pair_guidance": pair_guidance,
            "analysis": analysis,
            "routine": routine,
            "routine_error": routine_error,
            "weekly": weekly_builder is not None,
            "preferences": preferences,
            "preference_error": preference_error,
        }
        view_state["error_message"] = None
        view_state["mode"] = "summary"
        _render()

    def _render_empty() -> None:
        _clear_body()
        current_state = get_state()
        skin_type = current_state.get("skin_type")
        skin_label = _SKIN_LABELS.get(str(skin_type), "미선택") if skin_type is not None else "미선택"
        product_count = len(current_state.get("products", []))

        eyebrow_label.configure(text="COMPATIBILITY LAB")
        title_label.configure(text="분석 결과")
        subtitle_text = (
            "최신 화장대를 다시 분석해 볼까요?"
            if view_state["invalidated"]
            else "최신 화장대를 분석해 성분 궁합과 루틴을 확인해 볼까요?"
        )
        subtitle_label.configure(text=f"{subtitle_text} (현재 기준: 피부 타입 {skin_label} · 제품 {product_count}개)")
        header_action_btn.configure(text="분석하기", command=_run_analysis, state="normal")

        if view_state["error_message"] is not None:
            err_kind, err_text = view_state["error_message"]
            _set_banner(err_text, err_kind)
        elif view_state["invalidated"]:
            _set_banner("제품 또는 피부 타입이 변경되었습니다. 다시 분석해 주세요.", "warn")
        else:
            _set_banner(f"현재 상태를 기준으로 분석을 시작할 수 있습니다. {_DISCLAIMER_TEXT}", "info")

        card = tk.Frame(
            body_frame,
            bg=_COLORS["surface"],
            highlightthickness=1,
            highlightbackground=_COLORS["border"],
            padx=24,
            pady=24,
        )
        card.grid(row=0, column=0, sticky="nsew")
        card.columnconfigure(0, weight=1)
        card.rowconfigure(0, weight=1)

        empty_box = tk.Frame(
            card,
            bg=_COLORS["empty_bg"],
            highlightthickness=1,
            highlightbackground=_COLORS["border_alt"],
            padx=32,
            pady=32,
        )
        empty_box.grid(row=0, column=0, sticky="nsew")
        empty_box.columnconfigure(0, weight=1)
        empty_box.rowconfigure(0, weight=1)

        inner = tk.Frame(empty_box, bg=_COLORS["empty_bg"])
        inner.grid(row=0, column=0)

        tk.Label(
            inner,
            text="아직 최신 분석 결과가 없습니다",
            bg=_COLORS["empty_bg"],
            fg=_COLORS["primary"],
            font=(_FONT_FAMILY, 14, "bold"),
        ).pack(pady=(0, 6))
        tk.Label(
            inner,
            text="분석하기를 눌러 성분 조합과 추천 루틴을 확인하세요.",
            bg=_COLORS["empty_bg"],
            fg=_COLORS["muted"],
            font=(_FONT_FAMILY, 10),
        ).pack(pady=(0, 14))
        tk.Button(
            inner,
            text="분석하기",
            command=_run_analysis,
            bg=_COLORS["primary"],
            fg=_COLORS["surface"],
            activebackground=_COLORS["text_sub"],
            activeforeground=_COLORS["surface"],
            relief="flat",
            padx=18,
            pady=8,
            font=(_FONT_FAMILY, 10, "bold"),
            cursor="hand2",
        ).pack(pady=(0, 12))
        tk.Label(
            inner,
            text=_DISCLAIMER_TEXT,
            bg=_COLORS["empty_bg"],
            fg=_COLORS["muted"],
            font=(_FONT_FAMILY, 9),
        ).pack()

    def _render_summary() -> None:
        _clear_body()
        snapshot = view_state["snapshot"]
        if snapshot is None:
            _render_empty()
            return

        snap_state = snapshot["state"]
        analysis = snapshot["analysis"]
        routine = snapshot["routine"]
        routine_error = snapshot["routine_error"]

        products = snap_state.get("products", [])
        skin_type = snap_state.get("skin_type")
        pairs = analysis["pairs"]
        skin = analysis["skin"]

        product_labels = _build_product_labels(products)
        ingredient_by_id, ingredient_names = _build_ingredient_index(catalog)

        eyebrow_label.configure(text="COMPATIBILITY LAB")
        title_label.configure(text="분석 결과")
        skin_text = _SKIN_LABELS.get(str(skin_type), str(skin_type)) if skin_type is not None else "미선택"
        subtitle_label.configure(
            text=f"성분 궁합과 해결 방법을 살펴봤어요. (기준: 피부 타입 {skin_text} · 제품 {len(products)}개)"
        )
        header_action_btn.configure(text="다시 분석하기", command=_run_analysis, state="normal")

        if skin_type is None:
            _set_banner(
                f"피부 타입이 선택되지 않아 궁합 결과만 표시하며 루틴 자동 생성을 보류했습니다. 내 화장대에서 피부 타입을 선택해 주세요. | {_DISCLAIMER_TEXT}",
                "warn",
            )
        else:
            _set_banner(_DISCLAIMER_TEXT, "info")

        summary_root = tk.Frame(body_frame, bg=_COLORS["bg_ivory"])
        summary_root.grid(row=0, column=0, sticky="nsew")
        summary_root.columnconfigure(0, weight=1)
        summary_root.rowconfigure(0, weight=0)  # metrics
        summary_root.rowconfigure(2, weight=1)  # 2 columns

        # --- Top Metrics (never framed as safety verdict) ---
        matches = pairs.get("matches", [])
        conflict_count = sum(1 for m in matches if m.get("rule", {}).get("level") == "conflict")
        conditional_count = sum("conditions" in match["rule"] for match in matches)
        caution_count = sum(
            match["rule"]["level"] == "caution" and "conditions" not in match["rule"]
            for match in matches
        )
        unknown_count = len(pairs.get("unknown_combinations", []))
        unruled_count = len(pairs.get("unruled_pairs", []))

        metrics_row = tk.Frame(summary_root, bg=_COLORS["bg_ivory"])
        metrics_row.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        for idx in range(4):
            metrics_row.columnconfigure(idx, weight=1)

        metric_specs = [
            (
                "확인된 충돌 규칙",
                f"{conflict_count}건",
                f"미확인 {unknown_count}건 별도 확인",
                _COLORS["metric_conflict_bg"],
                _COLORS["metric_conflict_fg"],
            ),
            (
                "일반 주의",
                f"{caution_count}건",
                "기존 주의 기준",
                _COLORS["metric_caution_bg"],
                _COLORS["metric_caution_fg"],
            ),
            (
                "조건부 주의",
                f"{conditional_count}건",
                "적용 조건 확인",
                _COLORS["metric_caution_bg"],
                _COLORS["metric_caution_fg"],
            ),
            (
                "분석 대상 제품",
                f"{len(products)}개",
                f"피부 타입: {skin_text}",
                _COLORS["metric_product_bg"],
                _COLORS["metric_product_fg"],
            ),
        ]
        for idx, (m_title, m_val, m_sub, m_bg, m_fg) in enumerate(metric_specs):
            m_card = tk.Frame(
                metrics_row,
                bg=m_bg,
                highlightthickness=1,
                highlightbackground=_COLORS["border"],
                padx=12,
                pady=6,
            )
            m_card.grid(row=0, column=idx, sticky="ew", padx=(0 if idx == 0 else 4, 0 if idx == 3 else 4))
            m_card.columnconfigure(0, weight=1)
            m_card.columnconfigure(1, weight=0)
            tk.Label(m_card, text=m_title, bg=m_bg, fg=_COLORS["muted"], font=(_FONT_FAMILY, 9, "bold")).grid(
                row=0, column=0, sticky="w"
            )
            tk.Label(m_card, text=m_sub, bg=m_bg, fg=_COLORS["muted"], font=(_FONT_FAMILY, 8)).grid(
                row=1, column=0, sticky="w"
            )
            tk.Label(m_card, text=m_val, bg=m_bg, fg=m_fg, font=(_FONT_FAMILY, 16, "bold")).grid(
                row=0, column=1, rowspan=2, sticky="e", padx=(8, 0)
            )

        # --- Two main columns (1.12fr : 1fr) ---
        cols = tk.Frame(summary_root, bg=_COLORS["bg_ivory"])
        panel = show_guidance_summary(summary_root, snapshot.get("guidance", []), _open_pair_detail_dialog)
        if panel is not None:
            panel.grid(row=1, column=0, sticky="ew", pady=(0, 5))
        cols.grid(row=2, column=0, sticky="nsew")
        cols.columnconfigure(0, weight=11, uniform="col")
        cols.columnconfigure(1, weight=10, uniform="col")
        cols.rowconfigure(0, weight=1)

        # === Left Card: Compatibility Matrix + Paginated Pairs ===
        left_card = tk.Frame(
            cols,
            bg=_COLORS["surface"],
            highlightthickness=1,
            highlightbackground=_COLORS["border"],
            padx=14,
            pady=10,
        )
        left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        left_card.columnconfigure(0, weight=1)

        left_top = tk.Frame(left_card, bg=_COLORS["surface"])
        left_top.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        tk.Label(
            left_top,
            text="성분 충돌 및 주의",
            bg=_COLORS["surface"],
            fg=_COLORS["primary"],
            font=(_FONT_FAMILY, 12, "bold"),
        ).pack(side="left")

        if len(products) >= 2:
            tk.Button(
                left_top,
                text="전체 조합 상세 보기",
                command=lambda: _open_pair_detail_dialog(None),
                bg=_COLORS["surface"],
                fg=_COLORS["primary"],
                highlightthickness=1,
                highlightbackground=_COLORS["border_alt"],
                relief="solid",
                bd=1,
                padx=8,
                pady=2,
                font=(_FONT_FAMILY, 8, "bold"),
                cursor="hand2",
            ).pack(side="right")

        if len(products) == 0:
            left_card.rowconfigure(1, weight=1)
            box = tk.Frame(
                left_card,
                bg=_COLORS["empty_bg"],
                highlightthickness=1,
                highlightbackground=_COLORS["border_alt"],
                padx=16,
                pady=24,
            )
            box.grid(row=1, column=0, sticky="nsew")
            tk.Label(
                box,
                text="등록된 제품 없음",
                bg=_COLORS["empty_bg"],
                fg=_COLORS["primary"],
                font=(_FONT_FAMILY, 12, "bold"),
            ).pack(pady=(32, 6))
            tk.Label(
                box,
                text="내 화장대에서 제품을 등록한 뒤 분석하기를 눌러 주세요.",
                bg=_COLORS["empty_bg"],
                fg=_COLORS["muted"],
                font=(_FONT_FAMILY, 9),
            ).pack()
        elif len(products) == 1:
            left_card.rowconfigure(1, weight=1)
            only_name = product_labels.get(str(products[0]["id"]), str(products[0]["id"]))
            box = tk.Frame(
                left_card,
                bg=_COLORS["empty_bg"],
                highlightthickness=1,
                highlightbackground=_COLORS["border_alt"],
                padx=16,
                pady=24,
            )
            box.grid(row=1, column=0, sticky="nsew")
            tk.Label(
                box,
                text="비교 대상 부족",
                bg=_COLORS["empty_bg"],
                fg=_COLORS["primary"],
                font=(_FONT_FAMILY, 12, "bold"),
            ).pack(pady=(32, 6))
            tk.Label(
                box,
                text=f"현재 보유 제품 1개({only_name})입니다. 제품 간 궁합은 2개 이상 등록 시 비교할 수 있습니다.",
                bg=_COLORS["empty_bg"],
                fg=_COLORS["muted"],
                font=(_FONT_FAMILY, 9),
                wraplength=460,
                justify="center",
            ).pack()
        else:
            left_card.rowconfigure(1, weight=0)  # Matrix header + grid
            left_card.rowconfigure(2, weight=1)  # Pair cards
            left_card.rowconfigure(3, weight=0)  # Footer notice

            caution_only = view_state["caution_only"]
            matrix_model = _build_matrix_model(
                products, pairs, snapshot.get("pair_guidance", {}), caution_only,
            )
            m_products = matrix_model["products"]
            m_cells = matrix_model["cells"]

            # Paginate symmetric matrix blocks over product IDs
            groups = [
                m_products[i : i + _MATRIX_PAGE_SIZE]
                for i in range(0, len(m_products), _MATRIX_PAGE_SIZE)
            ] or [[]]
            block_coords = [(r_idx, c_idx) for r_idx in range(len(groups)) for c_idx in range(len(groups))]
            if caution_only and m_products:
                block_coords = [
                    (r, c) for r, c in block_coords
                    if any(
                        _pair_key(left["id"], right["id"]) in matrix_model["caution_pairs"]
                        for left in groups[r] for right in groups[c]
                    )
                ]
            total_m_pages = max(1, len(block_coords))
            m_page = min(view_state["matrix_page"], total_m_pages - 1)
            view_state["matrix_page"] = m_page
            r_group_idx, c_group_idx = block_coords[m_page]
            row_items = groups[r_group_idx]
            col_items = groups[c_group_idx]

            matrix_section = tk.Frame(left_card, bg=_COLORS["surface"])
            matrix_section.grid(row=1, column=0, sticky="ew", pady=(0, 6))
            matrix_section.columnconfigure(0, weight=1)

            m_bar = tk.Frame(matrix_section, bg=_COLORS["surface"])
            m_bar.grid(row=0, column=0, sticky="ew", pady=(0, 4))
            tk.Label(
                m_bar,
                text="제품별 궁합 매트릭스",
                bg=_COLORS["surface"],
                fg=_COLORS["text_sub"],
                font=(_FONT_FAMILY, 9, "bold"),
            ).pack(side="left")

            def _toggle_cautions():
                view_state.update(caution_only=not caution_only, matrix_page=0, pair_page=0)
                _render_summary()

            ttk.Button(
                m_bar, text="전체 조합" if caution_only else "주의 조합만", command=_toggle_cautions,
            ).pack(side="left", padx=5)

            if total_m_pages > 1:
                m_pager = tk.Frame(m_bar, bg=_COLORS["surface"])
                m_pager.pack(side="right")

                def _step_matrix(delta: int) -> None:
                    view_state["matrix_page"] = max(0, min(total_m_pages - 1, view_state["matrix_page"] + delta))
                    _render_summary()

                tk.Button(
                    m_pager,
                    text="‹",
                    command=lambda: _step_matrix(-1),
                    state="normal" if m_page > 0 else "disabled",
                    bg=_COLORS["surface"],
                    fg=_COLORS["primary"],
                    relief="solid",
                    bd=1,
                    padx=5,
                    font=(_FONT_FAMILY, 8),
                ).pack(side="left")
                tk.Label(
                    m_pager,
                    text=f"{m_page + 1}/{total_m_pages}",
                    bg=_COLORS["surface"],
                    fg=_COLORS["muted"],
                    font=(_FONT_FAMILY, 8, "bold"),
                    padx=6,
                ).pack(side="left")
                tk.Button(
                    m_pager,
                    text="›",
                    command=lambda: _step_matrix(1),
                    state="normal" if m_page < total_m_pages - 1 else "disabled",
                    bg=_COLORS["surface"],
                    fg=_COLORS["primary"],
                    relief="solid",
                    bd=1,
                    padx=5,
                    font=(_FONT_FAMILY, 8),
                ).pack(side="left")

            m_grid = tk.Frame(matrix_section, bg=_COLORS["surface"])
            m_grid.grid(row=1, column=0, sticky="ew")
            m_grid.columnconfigure(0, weight=1, uniform="mcol")
            for c_i in range(len(col_items)):
                m_grid.columnconfigure(c_i + 1, weight=1, uniform="mcol")

            tk.Label(
                m_grid,
                text="제품" if m_products else "주의 조합 없음",
                bg=_COLORS["matrix_head_bg"],
                fg=_COLORS["table_head_fg"],
                font=(_FONT_FAMILY, 8, "bold"),
                pady=4,
            ).grid(row=0, column=0, sticky="nsew", padx=2, pady=2)

            for c_i, col_prod in enumerate(col_items):
                col_lbl = _truncate_text(product_labels.get(str(col_prod["id"]), str(col_prod["id"])), 12)
                tk.Label(
                    m_grid,
                    text=col_lbl,
                    bg=_COLORS["matrix_head_bg"],
                    fg=_COLORS["table_head_fg"],
                    font=(_FONT_FAMILY, 8, "bold"),
                    pady=4,
                ).grid(row=0, column=c_i + 1, sticky="nsew", padx=2, pady=2)

            cell_palette = {
                "bad": (_COLORS["bad_bg"], _COLORS["bad_fg"]),
                "warn": (_COLORS["warn_bg"], _COLORS["warn_fg"]),
                "unknown": (_COLORS["unknown_bg"], _COLORS["unknown_fg"]),
                "guide": (_COLORS["mini_bg"], _COLORS["primary"]),
                "diag": (_COLORS["bg_ivory"], _COLORS["muted"]),
            }
            for r_i, row_prod in enumerate(row_items):
                row_id = str(row_prod["id"])
                row_lbl = _truncate_text(product_labels.get(row_id, row_id), 12)
                tk.Label(
                    m_grid,
                    text=row_lbl,
                    bg=_COLORS["matrix_head_bg"],
                    fg=_COLORS["table_head_fg"],
                    font=(_FONT_FAMILY, 8, "bold"),
                    pady=4,
                ).grid(row=r_i + 1, column=0, sticky="nsew", padx=2, pady=2)

                for c_i, col_prod in enumerate(col_items):
                    col_id = str(col_prod["id"])
                    cell_text, cell_kind = m_cells[(row_id, col_id)]
                    bg, fg = cell_palette[cell_kind]
                    if cell_kind == "diag":
                        tk.Label(
                            m_grid,
                            text=cell_text,
                            bg=bg,
                            fg=fg,
                            font=(_FONT_FAMILY, 8),
                            pady=4,
                        ).grid(row=r_i + 1, column=c_i + 1, sticky="nsew", padx=2, pady=2)
                    else:
                        pkey = _pair_key(row_id, col_id)
                        btn = tk.Button(
                            m_grid,
                            text=cell_text,
                            bg=bg,
                            fg=fg,
                            activebackground=bg,
                            activeforeground=fg,
                            relief="flat",
                            font=(_FONT_FAMILY, 8, "bold"),
                            pady=3,
                            cursor="hand2",
                            command=lambda k=pkey: _open_pair_detail_dialog(k),
                        )
                        btn.grid(row=r_i + 1, column=c_i + 1, sticky="nsew", padx=2, pady=2)

            # The filter changes the displayed results only.
            pair_cards = _build_pair_cards(
                {"matches": [
                    match for match in matches if not caution_only or match["rule"]["level"] == "caution"
                ]},
                product_labels,
                ingredient_names,
                matrix_model["unknown_pair_keys"],
            )
            total_p_pages = max(1, (len(pair_cards) + _PAIR_PAGE_SIZE - 1) // _PAIR_PAGE_SIZE)
            p_page = min(view_state["pair_page"], total_p_pages - 1)
            view_state["pair_page"] = p_page
            start = p_page * _PAIR_PAGE_SIZE
            visible_cards = pair_cards[start : start + _PAIR_PAGE_SIZE]

            pair_section = tk.Frame(left_card, bg=_COLORS["surface"])
            pair_section.grid(row=2, column=0, sticky="nsew", pady=(2, 4))
            pair_section.columnconfigure(0, weight=1)
            pair_section.rowconfigure(1, weight=1)

            p_head = tk.Frame(pair_section, bg=_COLORS["surface"])
            p_head.grid(row=0, column=0, sticky="ew", pady=(0, 4))
            tk.Label(
                p_head,
                text=f"조합 판정 목록 ({len(pair_cards)}건 · 규칙 없음 {unruled_count}쌍 · 미확인 성분 {unknown_count}건)",
                bg=_COLORS["surface"],
                fg=_COLORS["text_sub"],
                font=(_FONT_FAMILY, 8, "bold"),
            ).pack(side="left")

            card_canvas = tk.Canvas(pair_section, bg=_COLORS["surface"], highlightthickness=0, height=120)
            card_canvas.grid(row=1, column=0, sticky="nsew")
            card_scroll = ttk.Scrollbar(pair_section, orient="vertical", command=card_canvas.yview)
            card_scroll.grid(row=1, column=1, sticky="ns")
            card_canvas.configure(yscrollcommand=card_scroll.set)
            p_grid = tk.Frame(card_canvas, bg=_COLORS["surface"])
            card_window = card_canvas.create_window((0, 0), window=p_grid, anchor="nw")
            card_canvas.bind("<Configure>", lambda event: card_canvas.itemconfigure(card_window, width=event.width))
            p_grid.bind("<Configure>", lambda _: card_canvas.configure(scrollregion=card_canvas.bbox("all")))
            card_canvas.bind("<MouseWheel>", lambda event: card_canvas.yview_scroll(-int(event.delta / 120), "units"))
            p_grid.columnconfigure(0, weight=1, uniform="pcol")
            p_grid.columnconfigure(1, weight=1, uniform="pcol")

            def _card_text(parent, value, color, size, weight="normal"):
                label = tk.Label(
                    parent, text=value, bg=_COLORS["surface"], fg=color,
                    font=(_FONT_FAMILY, size, weight), anchor="w", justify="left", wraplength=150,
                )
                label.pack(fill="x", pady=(2, 0))
                label.bind("<Configure>", lambda event: label.configure(wraplength=max(40, event.width - 4)))
                label.bind("<MouseWheel>", lambda event: card_canvas.yview_scroll(-int(event.delta / 120), "units"))

            for idx, card_info in enumerate(visible_cards):
                card_box = tk.Frame(
                    p_grid,
                    bg=_COLORS["surface"],
                    highlightthickness=1,
                    highlightbackground=_COLORS["border"],
                    padx=8,
                    pady=6,
                )
                card_box.grid(row=0, column=idx, sticky="nsew", padx=(0 if idx == 0 else 4, 0 if idx == 1 else 4))
                _make_badge(card_box, card_info["badge_text"], card_info["badge_kind"]).pack(anchor="w")
                _card_text(card_box, card_info["title"], _COLORS["primary"], 9, "bold")
                _card_text(card_box, card_info["subtitle"], _COLORS["muted"], 8)
                _card_text(card_box, card_info["solution"], _COLORS["primary"], 8)
                if card_info["pair_key"] in snapshot.get("pair_guidance", {}):
                    _card_text(card_box, "관련 참고 안내 있음", _COLORS["primary"], 8, "bold")
                tk.Button(
                    card_box,
                    text="자세히 보기",
                    command=lambda k=card_info["pair_key"]: _open_pair_detail_dialog(k),
                    bg=_COLORS["mini_bg"],
                    fg=_COLORS["primary"],
                    relief="flat",
                    padx=6,
                    pady=1,
                    font=(_FONT_FAMILY, 8),
                    cursor="hand2",
                ).pack(anchor="e", pady=(3, 0))

            p_pager = tk.Frame(pair_section, bg=_COLORS["surface"])
            p_pager.grid(row=2, column=0, sticky="ew", pady=(4, 0))

            def _step_pairs(delta: int) -> None:
                view_state["pair_page"] = max(0, min(total_p_pages - 1, view_state["pair_page"] + delta))
                _render_summary()

            tk.Button(
                p_pager,
                text="‹ 이전",
                command=lambda: _step_pairs(-1),
                state="normal" if p_page > 0 else "disabled",
                bg=_COLORS["surface"],
                fg=_COLORS["primary"],
                relief="solid",
                bd=1,
                padx=8,
                pady=1,
                font=(_FONT_FAMILY, 8),
            ).pack(side="left")
            tk.Label(
                p_pager,
                text=f"{p_page + 1} / {total_p_pages} 페이지",
                bg=_COLORS["surface"],
                fg=_COLORS["muted"],
                font=(_FONT_FAMILY, 8, "bold"),
            ).pack(side="left", expand=True)
            tk.Button(
                p_pager,
                text="다음 ›",
                command=lambda: _step_pairs(1),
                state="normal" if p_page < total_p_pages - 1 else "disabled",
                bg=_COLORS["surface"],
                fg=_COLORS["primary"],
                relief="solid",
                bd=1,
                padx=8,
                pady=1,
                font=(_FONT_FAMILY, 8),
            ).pack(side="right")

            tk.Label(
                left_card,
                text=f"{_NO_RULE_SAFETY_TEXT} · 미등록 조합은 전체 조합 상세 창에서 모두 확인할 수 있습니다.",
                bg=_COLORS["surface"],
                fg=_COLORS["muted"],
                font=(_FONT_FAMILY, 8),
                anchor="w",
            ).grid(row=3, column=0, sticky="ew", pady=(2, 0))

        # === Right Stack: Top = Skin Type Suitability + Individual Panel, Bottom = Routine ===
        right_stack = tk.Frame(cols, bg=_COLORS["bg_ivory"])
        right_stack.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        right_stack.columnconfigure(0, weight=1)
        right_stack.rowconfigure(0, weight=3)
        right_stack.rowconfigure(1, weight=2)

        # --- Top Right: Skin Fit Card ---
        skin_card = tk.Frame(
            right_stack,
            bg=_COLORS["surface"],
            highlightthickness=1,
            highlightbackground=_COLORS["border"],
            padx=14,
            pady=10,
        )
        skin_card.grid(row=0, column=0, sticky="nsew", pady=(0, 6))
        skin_card.columnconfigure(0, weight=1)

        skin_top = tk.Frame(skin_card, bg=_COLORS["surface"])
        skin_top.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        tk.Label(
            skin_top,
            text="피부 타입 적합성",
            bg=_COLORS["surface"],
            fg=_COLORS["primary"],
            font=(_FONT_FAMILY, 12, "bold"),
        ).pack(side="left")

        if skin_type is not None:
            tk.Button(
                skin_top,
                text="적합성 상세 보기",
                command=_open_skin_detail_dialog,
                bg=_COLORS["surface"],
                fg=_COLORS["primary"],
                highlightthickness=1,
                highlightbackground=_COLORS["border_alt"],
                relief="solid",
                bd=1,
                padx=8,
                pady=2,
                font=(_FONT_FAMILY, 8, "bold"),
                cursor="hand2",
            ).pack(side="right")

        if skin_type is None:
            unselected_box = tk.Frame(
                skin_card,
                bg=_COLORS["empty_bg"],
                highlightthickness=1,
                highlightbackground=_COLORS["border_alt"],
                padx=12,
                pady=14,
            )
            unselected_box.grid(row=1, column=0, sticky="ew", pady=(0, 8))
            _make_badge(unselected_box, "피부 타입 미선택", "unknown").pack(anchor="w")
            tk.Label(
                unselected_box,
                text="피부 타입이 선택되지 않았습니다. 내 화장대에서 피부 타입을 선택해 주세요.",
                bg=_COLORS["empty_bg"],
                fg=_COLORS["text"],
                font=(_FONT_FAMILY, 9),
                wraplength=460,
                justify="left",
            ).pack(anchor="w", pady=(6, 0))

            rec_mini = tk.Frame(skin_card, bg=_COLORS["mini_bg"], padx=10, pady=8)
            rec_mini.grid(row=2, column=0, sticky="ew")
            tk.Label(
                rec_mini,
                text="보완 성분 (피부 타입 미선택)",
                bg=_COLORS["mini_bg"],
                fg=_COLORS["primary"],
                font=(_FONT_FAMILY, 9, "bold"),
            ).pack(anchor="w")
            tk.Label(
                rec_mini,
                text=_describe_empty_recommendations(snap_state, catalog),
                bg=_COLORS["mini_bg"],
                fg=_COLORS["muted"],
                font=(_FONT_FAMILY, 8),
                wraplength=460,
                justify="left",
            ).pack(anchor="w", pady=(2, 0))
        else:
            fits = skin.get("product_fits", [])
            recommended_ids = skin.get("recommended_ids", [])
            product_by_id = {str(p["id"]): p for p in products}

            if not fits:
                tk.Label(
                    skin_card,
                    text="등록된 제품 없음 — 제품 등록 후 제품별 피부 타입 적합성을 확인할 수 있습니다.",
                    bg=_COLORS["surface"],
                    fg=_COLORS["muted"],
                    font=(_FONT_FAMILY, 9),
                    anchor="w",
                ).grid(row=1, column=0, sticky="ew", pady=(2, 8))
            else:
                # Paginated product_fits (exact BE order) + individual ingredient panel (2-A)
                total_f_pages = max(1, (len(fits) + _FIT_PAGE_SIZE - 1) // _FIT_PAGE_SIZE)
                f_page = min(view_state["fit_page"], total_f_pages - 1)
                view_state["fit_page"] = f_page
                f_start = f_page * _FIT_PAGE_SIZE
                visible_fits = fits[f_start : f_start + _FIT_PAGE_SIZE]

                if view_state["selected_fit_index"] >= len(fits):
                    view_state["selected_fit_index"] = 0

                fits_list_frame = tk.Frame(skin_card, bg=_COLORS["surface"])
                fits_list_frame.grid(row=1, column=0, sticky="ew", pady=(0, 6))
                fits_list_frame.columnconfigure(0, weight=1)

                for local_idx, fit in enumerate(visible_fits):
                    global_idx = f_start + local_idx
                    pid = str(fit.get("product_id", ""))
                    status = str(fit.get("status", ""))
                    status_label, status_kind = _PRODUCT_FIT_INFO.get(status, (status, "unknown"))
                    reasons = fit.get("reasons", [])
                    reason_summary = (
                        _truncate_text(reasons[0], 34) + (f" 외 {len(reasons) - 1}건" if len(reasons) > 1 else "")
                        if reasons
                        else "확인된 부적합·정보 부족 없음"
                    )
                    if status == "unknown":
                        reason_summary = f"미확인 성분 {len(reasons)}건 · 상세 보기"
                    is_selected = global_idx == view_state["selected_fit_index"]
                    row_bg = _COLORS["table_head_bg"] if is_selected else _COLORS["surface"]

                    row_btn = tk.Frame(
                        fits_list_frame,
                        bg=row_bg,
                        highlightthickness=1,
                        highlightbackground=_COLORS["primary"] if is_selected else _COLORS["border"],
                        padx=8,
                        pady=4,
                    )
                    row_btn.grid(row=local_idx, column=0, sticky="ew", pady=1)

                    def _select_fit(idx: int = global_idx) -> None:
                        view_state["selected_fit_index"] = idx
                        _render_summary()

                    p_lbl = tk.Label(
                        row_btn,
                        text=_truncate_text(product_labels.get(pid, pid), 16),
                        bg=row_bg,
                        fg=_COLORS["primary"],
                        font=(_FONT_FAMILY, 9, "bold"),
                        cursor="hand2",
                    )
                    p_lbl.pack(side="left")
                    badge = _make_badge(row_btn, status_label, status_kind)
                    badge.pack(side="left", padx=6)
                    r_lbl = tk.Label(
                        row_btn,
                        text=reason_summary,
                        bg=row_bg,
                        fg=_COLORS["muted"],
                        font=(_FONT_FAMILY, 8),
                        cursor="hand2",
                    )
                    r_lbl.pack(side="left", fill="x", expand=True)

                    for w in (row_btn, p_lbl, badge, r_lbl):
                        w.bind("<Button-1>", lambda _e, i=global_idx: _select_fit(i))

                if total_f_pages > 1:
                    f_pager = tk.Frame(fits_list_frame, bg=_COLORS["surface"])
                    f_pager.grid(row=len(visible_fits), column=0, sticky="ew", pady=(3, 0))

                    def _step_fits(delta: int) -> None:
                        new_page = max(0, min(total_f_pages - 1, view_state["fit_page"] + delta))
                        view_state["fit_page"] = new_page
                        view_state["selected_fit_index"] = new_page * _FIT_PAGE_SIZE
                        _render_summary()

                    tk.Button(
                        f_pager,
                        text="‹ 이전",
                        command=lambda: _step_fits(-1),
                        state="normal" if f_page > 0 else "disabled",
                        bg=_COLORS["surface"],
                        fg=_COLORS["primary"],
                        relief="solid",
                        bd=1,
                        padx=6,
                        font=(_FONT_FAMILY, 8),
                    ).pack(side="left")
                    tk.Label(
                        f_pager,
                        text=f"{f_page + 1}/{total_f_pages}",
                        bg=_COLORS["surface"],
                        fg=_COLORS["muted"],
                        font=(_FONT_FAMILY, 8),
                    ).pack(side="left", expand=True)
                    tk.Button(
                        f_pager,
                        text="다음 ›",
                        command=lambda: _step_fits(1),
                        state="normal" if f_page < total_f_pages - 1 else "disabled",
                        bg=_COLORS["surface"],
                        fg=_COLORS["primary"],
                        relief="solid",
                        bd=1,
                        padx=6,
                        font=(_FONT_FAMILY, 8),
                    ).pack(side="right")

                # --- Individual ingredient detail panel (Plan 2-A, DEC-003.5) ---
                selected_fit = fits[view_state["selected_fit_index"]]
                sel_pid = str(selected_fit.get("product_id", ""))
                sel_product = product_by_id.get(sel_pid)
                sel_status = str(selected_fit.get("status", ""))
                sel_status_label, _ = _PRODUCT_FIT_INFO.get(sel_status, (sel_status, "unknown"))

                detail_panel = tk.Frame(
                    skin_card,
                    bg=_COLORS["empty_bg"],
                    highlightthickness=1,
                    highlightbackground=_COLORS["border"],
                    padx=8,
                    pady=6,
                )
                detail_panel.grid(row=2, column=0, sticky="ew", pady=(0, 6))
                tk.Label(
                    detail_panel,
                    text=f"선택 제품 개별 성분 판정 ({product_labels.get(sel_pid, sel_pid)} · 전체: {sel_status_label})",
                    bg=_COLORS["empty_bg"],
                    fg=_COLORS["primary"],
                    font=(_FONT_FAMILY, 8, "bold"),
                    anchor="w",
                ).pack(fill="x")

                if sel_product is not None:
                    ing_fits = _extract_ingredient_fits(sel_product, str(skin_type), ingredient_by_id)
                    chips_row = tk.Frame(detail_panel, bg=_COLORS["empty_bg"])
                    chips_row.pack(fill="x", pady=(3, 2))
                    for item in ing_fits[:5]:
                        _make_badge(chips_row, f"{item['name']}: {item['label']}", item["kind"]).pack(
                            side="left", padx=(0, 4)
                        )
                    if len(ing_fits) > 5:
                        tk.Label(
                            chips_row,
                            text=f"외 {len(ing_fits) - 5}개",
                            bg=_COLORS["empty_bg"],
                            fg=_COLORS["muted"],
                            font=(_FONT_FAMILY, 8),
                        ).pack(side="left")

                sel_reasons = selected_fit.get("reasons", [])
                reason_line = (
                    " | ".join(sel_reasons[:2]) + (f" (외 {len(sel_reasons) - 2}건)" if len(sel_reasons) > 2 else "")
                    if sel_reasons
                    else "표시된 사유 없음 (확인된 부적합 없음은 안전 보장이 아닙니다)"
                )
                if selected_fit.get("status") == "unknown":
                    reason_line = f"미확인 성분 {len(sel_reasons)}건 · 상세 보기"
                tk.Label(
                    detail_panel,
                    text=_truncate_text(reason_line, 82),
                    bg=_COLORS["empty_bg"],
                    fg=_COLORS["muted"],
                    font=(_FONT_FAMILY, 8),
                    anchor="w",
                ).pack(fill="x")

            # --- Complementary / Recommended Ingredients (BE order preserved) ---
            rec_mini = tk.Frame(skin_card, bg=_COLORS["mini_bg"], padx=10, pady=7)
            rec_mini.grid(row=3, column=0, sticky="ew")
            tk.Label(
                rec_mini,
                text=f"보완 성분 ({skin_text} 기준 미보유 권장 성분 · {len(recommended_ids)}건)",
                bg=_COLORS["mini_bg"],
                fg=_COLORS["primary"],
                font=(_FONT_FAMILY, 9, "bold"),
                anchor="w",
            ).pack(fill="x")
            if recommended_ids:
                rec_names = [ingredient_names.get(str(iid), str(iid)) for iid in recommended_ids]
                shown = ", ".join(rec_names[:6])
                if len(rec_names) > 6:
                    shown += f" 외 {len(rec_names) - 6}건"
                tk.Label(
                    rec_mini,
                    text=shown,
                    bg=_COLORS["mini_bg"],
                    fg=_COLORS["text"],
                    font=(_FONT_FAMILY, 9),
                    anchor="w",
                    wraplength=460,
                    justify="left",
                ).pack(fill="x", pady=(2, 1))
                tk.Label(
                    rec_mini,
                    text=_RECOMMEND_NOTICE_TEXT,
                    bg=_COLORS["mini_bg"],
                    fg=_COLORS["muted"],
                    font=(_FONT_FAMILY, 8),
                    anchor="w",
                ).pack(fill="x")
            else:
                tk.Label(
                    rec_mini,
                    text=_describe_empty_recommendations(snap_state, catalog),
                    bg=_COLORS["mini_bg"],
                    fg=_COLORS["muted"],
                    font=(_FONT_FAMILY, 8),
                    anchor="w",
                    wraplength=460,
                    justify="left",
                ).pack(fill="x", pady=(2, 0))

        # --- Bottom Right: Routine Preview Card ---
        routine_card = tk.Frame(
            right_stack,
            bg=_COLORS["surface"],
            highlightthickness=1,
            highlightbackground=_COLORS["border"],
            padx=14,
            pady=10,
        )
        routine_card.grid(row=1, column=0, sticky="nsew")
        routine_card.columnconfigure(0, weight=1)

        r_head = tk.Frame(routine_card, bg=_COLORS["surface"])
        r_head.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        tk.Label(
            r_head,
            text="추천 루틴",
            bg=_COLORS["surface"],
            fg=_COLORS["primary"],
            font=(_FONT_FAMILY, 12, "bold"),
        ).pack(side="left")

        can_open_routine = skin_type is not None and routine is not None and routine_error is None
        tk.Button(
            r_head,
            text="루틴 상세 보기",
            command=lambda: _switch_mode("routine"),
            state="normal" if can_open_routine else "disabled",
            bg=_COLORS["surface"] if can_open_routine else _COLORS["btn_off_bg"],
            fg=_COLORS["primary"] if can_open_routine else _COLORS["btn_off_fg"],
            highlightthickness=1,
            highlightbackground=_COLORS["border_alt"],
            relief="solid",
            bd=1,
            padx=10,
            pady=3,
            font=(_FONT_FAMILY, 9, "bold"),
            cursor="hand2" if can_open_routine else "arrow",
        ).pack(side="right")

        if skin_type is None:
            tk.Label(
                routine_card,
                text="피부 타입 미선택 — 루틴 생성 보류",
                bg=_COLORS["surface"],
                fg=_COLORS["warn_fg"],
                font=(_FONT_FAMILY, 9, "bold"),
                anchor="w",
            ).grid(row=1, column=0, sticky="ew", pady=(4, 2))
            tk.Label(
                routine_card,
                text="내 화장대에서 피부 타입을 선택한 뒤 다시 분석하면 아침·저녁·요일별 루틴을 생성합니다.",
                bg=_COLORS["surface"],
                fg=_COLORS["muted"],
                font=(_FONT_FAMILY, 9),
                anchor="w",
                wraplength=460,
                justify="left",
            ).grid(row=2, column=0, sticky="ew")
        elif routine_error is not None:
            err_box = tk.Frame(routine_card, bg=_COLORS["bad_bg"], padx=10, pady=8)
            err_box.grid(row=1, column=0, sticky="ew")
            tk.Label(
                err_box,
                text="루틴 생성에 실패했습니다 (궁합·피부 적합성 결과는 유효합니다)",
                bg=_COLORS["bad_bg"],
                fg=_COLORS["bad_fg"],
                font=(_FONT_FAMILY, 9, "bold"),
                anchor="w",
            ).pack(fill="x")
            tk.Label(
                err_box,
                text=routine_error,
                bg=_COLORS["bad_bg"],
                fg=_COLORS["bad_fg"],
                font=(_FONT_FAMILY, 8),
                anchor="w",
                wraplength=460,
                justify="left",
            ).pack(fill="x", pady=(2, 0))
        elif snapshot.get("weekly"):
            days = {day for slot in routine["slots"] for day in slot["days"]}
            tk.Label(
                routine_card, text=f"일정 초안 {len(days)}일 · 배치 확인 {len(routine['problems'])}건",
                bg=_COLORS["surface"], fg=_COLORS["primary"], anchor="w",
            ).grid(row=1, column=0, sticky="ew")
        else:
            am_text, pm_text = _format_routine_preview(routine, product_labels)
            preview_grid = tk.Frame(routine_card, bg=_COLORS["surface"])
            preview_grid.grid(row=1, column=0, sticky="ew", pady=(0, 6))
            preview_grid.columnconfigure(0, weight=1, uniform="rcol")
            preview_grid.columnconfigure(1, weight=1, uniform="rcol")

            am_box = tk.Frame(preview_grid, bg=_COLORS["am_bg"], padx=10, pady=8)
            am_box.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
            tk.Label(am_box, text="아침", bg=_COLORS["am_bg"], fg=_COLORS["primary"], font=(_FONT_FAMILY, 9, "bold")).pack(
                anchor="w"
            )
            tk.Label(
                am_box,
                text=am_text,
                bg=_COLORS["am_bg"],
                fg=_COLORS["text"],
                font=(_FONT_FAMILY, 8),
                justify="left",
                wraplength=210,
            ).pack(anchor="w", pady=(2, 0))

            pm_box = tk.Frame(preview_grid, bg=_COLORS["pm_bg"], padx=10, pady=8)
            pm_box.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
            tk.Label(pm_box, text="저녁", bg=_COLORS["pm_bg"], fg=_COLORS["primary"], font=(_FONT_FAMILY, 9, "bold")).pack(
                anchor="w"
            )
            tk.Label(
                pm_box,
                text=pm_text,
                bg=_COLORS["pm_bg"],
                fg=_COLORS["text"],
                font=(_FONT_FAMILY, 8),
                justify="left",
                wraplength=210,
            ).pack(anchor="w", pady=(2, 0))

            unplaced_ids = routine.get("unplaced_ids", [])
            notes = routine.get("notes", [])
            unplaced_names = [product_labels.get(str(pid), str(pid)) for pid in unplaced_ids]
            unplaced_summary = (
                f"미배치 {len(unplaced_names)}개: {', '.join(unplaced_names[:3])}"
                + (f" 외 {len(unplaced_names) - 3}개" if len(unplaced_names) > 3 else "")
                if unplaced_names
                else "미배치 제품 없음"
            )
            note_summary = f" · {notes[0]}" if notes else ""
            tk.Label(
                routine_card,
                text=_truncate_text(f"{unplaced_summary}{note_summary}", 76),
                bg=_COLORS["surface"],
                fg=_COLORS["warn_fg"] if unplaced_names else _COLORS["muted"],
                font=(_FONT_FAMILY, 8, "bold" if unplaced_names else "normal"),
                anchor="w",
            ).grid(row=2, column=0, sticky="ew")

    def _render_routine() -> None:
        _clear_body()
        snapshot = view_state["snapshot"]
        if snapshot is None or snapshot.get("routine") is None:
            view_state["mode"] = "summary"
            _render_summary()
            return

        snap_state = snapshot["state"]
        routine = snapshot["routine"]
        products = snap_state.get("products", [])
        product_labels = _build_product_labels(products)
        skin_type = snap_state.get("skin_type")
        skin_text = _SKIN_LABELS.get(str(skin_type), str(skin_type)) if skin_type is not None else "미선택"

        eyebrow_label.configure(text="ROUTINE STUDIO")
        title_label.configure(text="내 주간 루틴" if snapshot.get("weekly") else "추천 사용 루틴")
        subtitle_label.configure(
            text=f"아침과 저녁의 사용 순서를 확인해요. (기준: 피부 타입 {skin_text} · 제품 {len(products)}개)"
        )
        header_action_btn.configure(
            text="종합 결과 보기",
            command=lambda: _switch_mode("summary"),
            state="normal",
        )
        _set_banner(f"주간 사용 순서와 미배치 제품을 구분해 표시합니다. | {_DISCLAIMER_TEXT}", "info")

        if snapshot.get("weekly"):
            warnings = []
            if snapshot.get("preference_error"):
                warnings.append("저장된 루틴 설정을 읽지 못해 기본 초안을 표시합니다.")
            excluded = set(routine["excluded"])
            for match in snapshot["analysis"]["pairs"]["matches"]:
                ids = match["product_ids"]
                if excluded.intersection(ids):
                    continue
                rule = match["rule"]
                names = " × ".join(product_labels[pid] for pid in ids)
                kind = {"conflict": "충돌", "caution": "주의"}[rule["level"]]
                if "conditions" in rule:
                    warnings.append(f"{kind} · 조건 확인 · {names} — {rule['conditions']}")
                else:
                    warnings.append(f"{kind} · {names} — {rule['fix']}")
            for match in snapshot.get("guidance", []):
                item = match["entry"]
                if item["kind"] in {"conditional_caution", "usage"} and (
                    not match["product_ids"] or set(match["product_ids"]) - excluded
                ):
                    warnings.append(f"{item['title']} · {item['condition']}\n{item['message']}")

            def save_preferences(settings):
                settings = {pid: value for pid, value in settings.items() if pid in product_labels}
                updated = actions["build_weekly_routine"](products, snapshot["analysis"], catalog, settings)
                actions["save_routine_preferences"](settings)
                snapshot.update(routine=updated, preferences=settings, preference_error=False)
                _render_routine()

            panel = ttk.Frame(body_frame)
            panel.grid(row=0, column=0, sticky="nsew")
            show_weekly_plan(
                panel, routine, product_labels, snapshot["preferences"], warnings,
                lambda: edit_preferences(root_frame, product_labels, snapshot["preferences"],
                                         save_preferences, _register_dialog),
            )
            return

        routine_root = tk.Frame(body_frame, bg=_COLORS["bg_ivory"])
        routine_root.grid(row=0, column=0, sticky="nsew")
        routine_root.columnconfigure(0, weight=1)
        routine_root.rowconfigure(0, weight=3)  # Weekly schedule table card
        routine_root.rowconfigure(1, weight=2)  # Separate unplaced + notes card

        # --- Card 1: Scrollable Weekly Table ---
        table_card = tk.Frame(
            routine_root,
            bg=_COLORS["surface"],
            highlightthickness=1,
            highlightbackground=_COLORS["border"],
            padx=16,
            pady=12,
        )
        table_card.grid(row=0, column=0, sticky="nsew", pady=(0, 8))
        table_card.columnconfigure(0, weight=1)
        table_card.rowconfigure(1, weight=1)

        t_head = tk.Frame(table_card, bg=_COLORS["surface"])
        t_head.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        tk.Label(
            t_head,
            text="시간대별 사용 순서",
            bg=_COLORS["surface"],
            fg=_COLORS["primary"],
            font=(_FONT_FAMILY, 12, "bold"),
        ).pack(side="left")
        tk.Button(
            t_head,
            text="종합 결과 보기",
            command=lambda: _switch_mode("summary"),
            bg=_COLORS["surface"],
            fg=_COLORS["primary"],
            highlightthickness=1,
            highlightbackground=_COLORS["border_alt"],
            relief="solid",
            bd=1,
            padx=10,
            pady=3,
            font=(_FONT_FAMILY, 9, "bold"),
            cursor="hand2",
        ).pack(side="right")

        tree_holder = tk.Frame(table_card, bg=_COLORS["surface"])
        tree_holder.grid(row=1, column=0, sticky="nsew")
        tree_holder.columnconfigure(0, weight=1)
        tree_holder.rowconfigure(0, weight=1)

        tree = ttk.Treeview(
            tree_holder,
            columns=("day", "am", "pm"),
            show="headings",
            style="Analysis.Treeview",
            height=7,
        )
        tree.heading("day", text="요일")
        tree.heading("am", text="아침 · 순서")
        tree.heading("pm", text="저녁 · 순서")
        tree.column("day", width=110, minwidth=90, stretch=False, anchor="center")
        tree.column("am", width=560, minwidth=220, stretch=True, anchor="w")
        tree.column("pm", width=560, minwidth=220, stretch=True, anchor="w")

        y_scroll = ttk.Scrollbar(tree_holder, orient="vertical", command=tree.yview)
        x_scroll = ttk.Scrollbar(tree_holder, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        tree.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")

        for day_label, am_text, pm_text in _format_routine_rows(routine, product_labels):
            tree.insert("", "end", values=(day_label, am_text, pm_text))

        # --- Card 2: Separate Unplaced Products & Routine Notes ---
        unplaced_card = tk.Frame(
            routine_root,
            bg=_COLORS["surface"],
            highlightthickness=1,
            highlightbackground=_COLORS["border"],
            padx=16,
            pady=12,
        )
        unplaced_card.grid(row=1, column=0, sticky="nsew")
        unplaced_card.columnconfigure(0, weight=1)
        unplaced_card.columnconfigure(1, weight=2)
        unplaced_card.rowconfigure(1, weight=1)

        tk.Label(
            unplaced_card,
            text="미배치 제품 및 배치 안내",
            bg=_COLORS["surface"],
            fg=_COLORS["primary"],
            font=(_FONT_FAMILY, 11, "bold"),
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))

        unplaced_box = tk.Frame(unplaced_card, bg=_COLORS["mini_bg"], padx=10, pady=8)
        unplaced_box.grid(row=1, column=0, sticky="nsew", padx=(0, 6))
        unplaced_box.columnconfigure(0, weight=1)
        unplaced_box.rowconfigure(1, weight=1)
        tk.Label(
            unplaced_box,
            text="미배치 제품",
            bg=_COLORS["mini_bg"],
            fg=_COLORS["primary"],
            font=(_FONT_FAMILY, 9, "bold"),
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 4))

        unplaced_text = tk.Text(
            unplaced_box,
            height=5,
            wrap="word",
            bg=_COLORS["mini_bg"],
            fg=_COLORS["text"],
            font=(_FONT_FAMILY, 9),
            relief="flat",
            padx=2,
            pady=2,
        )
        unplaced_scroll = ttk.Scrollbar(unplaced_box, orient="vertical", command=unplaced_text.yview)
        unplaced_text.configure(yscrollcommand=unplaced_scroll.set)
        unplaced_text.grid(row=1, column=0, sticky="nsew")
        unplaced_scroll.grid(row=1, column=1, sticky="ns")

        unplaced_ids = routine.get("unplaced_ids", [])
        if not unplaced_ids:
            unplaced_text.insert("end", "미배치된 제품이 없습니다.")
        else:
            for pid in unplaced_ids:
                unplaced_text.insert("end", f"[미배치] {product_labels.get(str(pid), str(pid))}\n")
        unplaced_text.configure(state="disabled")

        notes_box = tk.Frame(unplaced_card, bg=_COLORS["mini_bg"], padx=10, pady=8)
        notes_box.grid(row=1, column=1, sticky="nsew", padx=(6, 0))
        notes_box.columnconfigure(0, weight=1)
        notes_box.rowconfigure(1, weight=1)
        tk.Label(
            notes_box,
            text="배치 불가·근거 부족 안내",
            bg=_COLORS["mini_bg"],
            fg=_COLORS["primary"],
            font=(_FONT_FAMILY, 9, "bold"),
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 4))

        notes_text = tk.Text(
            notes_box,
            height=5,
            wrap="word",
            bg=_COLORS["mini_bg"],
            fg=_COLORS["text"],
            font=(_FONT_FAMILY, 9),
            relief="flat",
            padx=2,
            pady=2,
        )
        notes_scroll = ttk.Scrollbar(notes_box, orient="vertical", command=notes_text.yview)
        notes_text.configure(yscrollcommand=notes_scroll.set)
        notes_text.grid(row=1, column=0, sticky="nsew")
        notes_scroll.grid(row=1, column=1, sticky="ns")

        notes = routine.get("notes", [])
        if not notes:
            notes_text.insert("end", "추가 루틴 안내가 없습니다.")
        else:
            for note in notes:
                notes_text.insert("end", f"• {note}\n")
        notes_text.configure(state="disabled")

    def _switch_mode(mode: str) -> None:
        view_state["mode"] = mode
        _render()

    def _render() -> None:
        mode = view_state["mode"]
        if mode == "routine":
            _render_routine()
        elif mode == "summary":
            _render_summary()
        else:
            _render_empty()

    def refresh() -> None:
        """Invalidate previous analysis results and reflect current state without running analysis."""
        _close_all_dialogs()
        view_state["snapshot"] = None
        view_state["error_message"] = None
        view_state["invalidated"] = view_state["has_analyzed_once"]
        view_state["mode"] = "empty"
        view_state["matrix_page"] = 0
        view_state["pair_page"] = 0
        view_state["fit_page"] = 0
        view_state["selected_fit_index"] = 0
        _render()

    refresh()
    return root_frame, refresh
