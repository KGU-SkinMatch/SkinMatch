"""Purchase simulation tab (FE2, FR-03) following UI-07, UI-08, UI-09 and DEC-005/006."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Callable

# Design tokens aligned with SkinMatch_UI_Design_v1.html (00 디자인 시스템)
_COLORS = {
    "bg_ivory": "#FAF8F3",
    "surface": "#FFFFFF",
    "border": "#E3E7DF",
    "border_alt": "#CBD8CC",
    "header_bg": "#D9EEE7",
    "primary": "#254D46",
    "text": "#25413B",
    "text_sub": "#395C53",
    "muted": "#617169",
    "field_bg": "#FCFDFA",
    "field_border": "#CCD7CC",
    "chip_bg": "#F5F7F3",
    "chip_border": "#D7E0D5",
    "chip_on_bg": "#D5ECE4",
    "chip_on_border": "#78B7A8",
    "banner_bg": "#E2F0E9",
    "banner_border": "#D2DFD3",
    "bad_bg": "#FBE8E5",
    "bad_fg": "#A63838",
    "warn_bg": "#FFF1D8",
    "warn_fg": "#946018",
    "good_bg": "#E1EAE2",
    "good_fg": "#365C43",
    "unknown_bg": "#EEEEEE",
    "unknown_fg": "#555555",
    "compare_before_bg": "#EDF5EF",
    "compare_after_bg": "#FCECE3",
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

_CATEGORIES = [
    ("toner", "토너"),
    ("serum", "세럼"),
    ("cream", "크림"),
    ("mask", "마스크"),
    ("other", "기타"),
]
_CATEGORY_LABEL_BY_KEY = dict(_CATEGORIES)
_CATEGORY_KEY_BY_LABEL = {label: key for key, label in _CATEGORIES}
_CATEGORY_PLACEHOLDER = "종류 선택"

_SUMMARY_INFO = {
    "review_required": ("구매 전 검토 필요", "bad"),
    "conditional": ("주의 조건 확인 필요", "warn"),
    "insufficient_data": ("판단 근거 부족", "unknown"),
}

_RULE_LEVEL_INFO = {
    "conflict": ("충돌", "bad"),
    "caution": ("주의", "warn"),
}

_SKIN_FIT_INFO = {
    "unsuitable": ("부적합", "bad"),
    "unknown": ("판단 정보 부족", "unknown"),
    "no_flag": ("확인된 부적합 없음", "good"),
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
_DAY_INDEX = {key: idx for idx, (key, _) in enumerate(_DAY_ORDER)}
_TIME_LABELS = {"am": "아침", "pm": "저녁"}

_DISCLAIMER_TEXT = (
    "분석 결과는 참고용입니다. 실제 농도·제형·사용량·개인별 피부 반응에 따라 달라질 수 있습니다."
)
_EXISTING_PAIR_NOTICE = "보유 제품끼리의 결과는 분석 결과 탭에서 확인하세요."
_NO_PLACEMENT_TEXT = "배치 가능한 위치가 확인되지 않았습니다"
_CONFIRMED_BANNER_TEXT = "내 화장대에 추가했습니다."
_INVALIDATED_BANNER_TEXT = "다시 시뮬레이션해 주세요."

_INGREDIENT_PAGE_SIZE = 6
_MATCH_PAGE_SIZE = 2
_PLACEMENT_PAGE_SIZE = 3


def _truncate_text(text: str, limit: int = 36) -> str:
    clean = " ".join(str(text).split())
    if len(clean) <= limit:
        return clean
    return f"{clean[: max(limit - 1, 1)]}…"


def _pair_key(left_id: str, right_id: str) -> frozenset[str]:
    return frozenset((left_id, right_id))


def _state_signature(state: dict[str, Any]) -> tuple[Any, ...]:
    """Return an immutable snapshot key for comparing UserState equivalence."""
    products_sig = tuple(
        (
            str(p.get("id", "")),
            str(p.get("name", "")),
            str(p.get("category", "")),
            tuple(str(iid) for iid in p.get("ingredient_ids", [])),
        )
        for p in state.get("products", [])
    )
    return (state.get("skin_type"), products_sig)


def _filter_ingredients(ingredients: list[dict[str, Any]], query: str) -> list[dict[str, Any]]:
    needle = query.strip().casefold()
    if not needle:
        return list(ingredients)
    matched: list[dict[str, Any]] = []
    for item in ingredients:
        haystack = [item.get("name", ""), item.get("id", "")]
        haystack.extend(item.get("aliases", []))
        if any(needle in str(part).casefold() for part in haystack):
            matched.append(item)
    return matched


def _build_purchase_product_labels(
    existing_products: list[dict[str, Any]],
    candidate_product: dict[str, Any],
) -> dict[str, str]:
    """Label existing products (`이름 (ID)` only when duplicated) and candidate as `이름 (구매 후보)`."""
    name_counts: dict[str, int] = {}
    for product in existing_products:
        name = str(product.get("name", ""))
        name_counts[name] = name_counts.get(name, 0) + 1

    labels: dict[str, str] = {}
    for product in existing_products:
        pid = str(product.get("id", ""))
        name = str(product.get("name", pid))
        labels[pid] = f"{name} ({pid})" if name_counts.get(name, 0) > 1 else name

    cand_id = str(candidate_product.get("id", ""))
    cand_name = str(candidate_product.get("name", ""))
    if cand_id:
        labels[cand_id] = f"{cand_name} (구매 후보)"
    return labels


def _format_day_ranges(days: list[Any]) -> str:
    """Format day keys into Korean ranges only for contiguous runs; empty returns `요일 구분 없음`."""
    if not days:
        return "요일 구분 없음"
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
    return ", ".join(parts) if parts else "요일 구분 없음"


def _format_placement_line(placement: dict[str, Any]) -> tuple[str, str, str]:
    """Return `(time_key, header_label, detail_label)` for one Placement dict."""
    time_key = str(placement.get("time", ""))
    time_label = _TIME_LABELS.get(time_key, time_key)
    step = placement.get("step", "")
    days = placement.get("days", [])
    day_text = _format_day_ranges(days)
    header = f"{time_label} · {step}단계"
    detail = day_text if days else "요일 구분 없음 · 사용 빈도는 제품 안내를 따르세요"
    return time_key, header, detail


def _validate_candidate_inputs(
    state: dict[str, Any],
    raw_name: str,
    category_key: str | None,
    selected_ids: list[str],
) -> list[str]:
    """Check pre-conditions and candidate draft inputs before calling `simulate_purchase`."""
    problems: list[str] = []
    if state.get("skin_type") is None:
        problems.append("내 화장대에서 피부 타입을 선택해 주세요.")
    if not raw_name.strip():
        problems.append("후보 제품명을 입력해 주세요.")
    if category_key not in _CATEGORY_LABEL_BY_KEY:
        problems.append("제품 종류를 선택해 주세요.")
    if not selected_ids:
        problems.append("주요 성분을 한 개 이상 선택해 주세요.")
    elif len(set(selected_ids)) != len(selected_ids):
        problems.append("같은 성분이 중복 선택되었습니다.")
    return problems


def create_purchase_tab(
    parent: ttk.Notebook,
    get_state: Callable[[], dict[str, Any]],
    on_state_saved: Callable[[dict[str, Any]], None],
    catalog: dict[str, Any],
    actions: dict[str, Callable[..., Any]],
) -> tuple[ttk.Frame, Callable[[], None]]:
    """Create the FR-03 purchase simulation tab and return `(frame, refresh)`."""
    ingredients: list[dict[str, Any]] = list(catalog.get("ingredients", []))
    ingredient_name_by_id = {str(item.get("id", "")): str(item.get("name", "")) for item in ingredients}

    root_frame = ttk.Frame(parent)
    container = tk.Frame(root_frame, bg=_COLORS["bg_ivory"], padx=18, pady=6)
    container.pack(fill="both", expand=True)
    container.columnconfigure(0, weight=0, minsize=400)
    container.columnconfigure(1, weight=1)
    container.rowconfigure(0, weight=0)  # Header
    container.rowconfigure(1, weight=0)  # Banner
    container.rowconfigure(2, weight=1)  # Main columns

    # View and input state
    name_var = tk.StringVar()
    category_var = tk.StringVar(value=_CATEGORY_PLACEHOLDER)
    search_var = tk.StringVar()

    view_state: dict[str, Any] = {
        "selected_ingredients": [],  # ordered list of ingredient IDs
        "ingredient_page": 0,
        "preview": None,  # dict when valid preview exists
        "result_mode": "empty",  # "empty" | "result" | "invalidated" | "error"
        "has_simulated_once": False,
        "post_confirm_pending": False,
        "is_saving": False,
        "suppress_invalidation": False,
        "banner": ("info", "후보 제품 정보를 입력하고 시뮬레이션을 실행하세요."),
        "empty_title": "구매 전 미리 확인하세요",
        "empty_subtitle": "후보 제품의 정보를 입력하고 시뮬레이션을 실행하세요.",
        "match_page": 0,
        "placement_page": 0,
        "open_dialogs": [],
    }

    # --- Header (BEAUTY PREVIEW) ---
    header_frame = tk.Frame(
        container,
        bg=_COLORS["header_bg"],
        highlightthickness=1,
        highlightbackground=_COLORS["border"],
        padx=18,
        pady=5,
    )
    header_frame.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
    header_frame.columnconfigure(0, weight=1)

    tk.Label(
        header_frame,
        text="BEAUTY PREVIEW",
        bg=_COLORS["header_bg"],
        fg=_COLORS["primary"],
        font=(_FONT_FAMILY, 8, "bold"),
    ).grid(row=0, column=0, sticky="w")
    tk.Label(
        header_frame,
        text="구매 시뮬레이션",
        bg=_COLORS["header_bg"],
        fg=_COLORS["primary"],
        font=(_FONT_FAMILY, 15, "bold"),
    ).grid(row=1, column=0, sticky="w")
    subtitle_label = tk.Label(
        header_frame,
        text="새 화장품을 미리 살펴볼까요?",
        bg=_COLORS["header_bg"],
        fg=_COLORS["text_sub"],
        font=(_FONT_FAMILY, 10),
    )
    subtitle_label.grid(row=1, column=1, sticky="se", pady=(0, 3))

    # --- Banner ---
    banner_frame = tk.Frame(
        container,
        bg=_COLORS["banner_bg"],
        highlightthickness=1,
        highlightbackground=_COLORS["banner_border"],
        padx=12,
        pady=4,
    )
    banner_frame.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 6))
    banner_label = tk.Label(
        banner_frame,
        text="",
        bg=_COLORS["banner_bg"],
        fg=_COLORS["primary"],
        font=(_FONT_FAMILY, 9),
        anchor="w",
        justify="left",
    )
    banner_label.pack(fill="x")

    def _set_banner(kind: str, text: str) -> None:
        palette = {
            "info": (_COLORS["banner_bg"], _COLORS["banner_border"], _COLORS["primary"]),
            "success": (_COLORS["good_bg"], _COLORS["chip_on_border"], _COLORS["good_fg"]),
            "warn": (_COLORS["warn_bg"], _COLORS["warn_fg"], _COLORS["warn_fg"]),
            "error": (_COLORS["bad_bg"], _COLORS["bad_fg"], _COLORS["bad_fg"]),
        }
        bg, border, fg = palette.get(kind, palette["info"])
        banner_frame.configure(bg=bg, highlightbackground=border)
        banner_label.configure(bg=bg, fg=fg, text=text)

    # --- Dialog tracking ---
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

    # --- Input helpers ---
    def _selected_category_key() -> str | None:
        return _CATEGORY_KEY_BY_LABEL.get(category_var.get())

    def _current_draft_key() -> tuple[str, str | None, tuple[str, ...]]:
        return (
            name_var.get(),
            _selected_category_key(),
            tuple(view_state["selected_ingredients"]),
        )

    def _is_preview_valid() -> bool:
        preview = view_state["preview"]
        if preview is None or view_state["is_saving"]:
            return False
        if _current_draft_key() != preview["draft_key"]:
            return False
        if _state_signature(get_state()) != preview["state_key"]:
            return False
        return True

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

    # --- Left Column: Candidate Form + Context Card ---
    left_stack = tk.Frame(container, bg=_COLORS["bg_ivory"])
    left_stack.grid(row=2, column=0, sticky="nsew", padx=(0, 10))
    left_stack.columnconfigure(0, weight=1)
    left_stack.rowconfigure(0, weight=1)
    left_stack.rowconfigure(1, weight=0)  # 시뮬레이션·구매 확정 버튼 (줄어들지 않는 행)
    left_stack.rowconfigure(2, weight=0)

    form_card = tk.Frame(
        left_stack,
        bg=_COLORS["surface"],
        highlightthickness=1,
        highlightbackground=_COLORS["border"],
        padx=14,
        pady=8,
    )
    form_card.grid(row=0, column=0, sticky="nsew", pady=(0, 6))
    form_card.columnconfigure(0, weight=1)

    tk.Label(
        form_card,
        text="구매 후보 제품",
        bg=_COLORS["surface"],
        fg=_COLORS["primary"],
        font=(_FONT_FAMILY, 12, "bold"),
    ).grid(row=0, column=0, sticky="w", pady=(0, 6))

    tk.Label(
        form_card,
        text="제품명",
        bg=_COLORS["surface"],
        fg=_COLORS["text_sub"],
        font=(_FONT_FAMILY, 9, "bold"),
    ).grid(row=1, column=0, sticky="w")
    name_entry = tk.Entry(
        form_card,
        textvariable=name_var,
        bg=_COLORS["field_bg"],
        fg=_COLORS["text"],
        relief="solid",
        bd=1,
        font=(_FONT_FAMILY, 10),
    )
    name_entry.grid(row=2, column=0, sticky="ew", ipady=4, pady=(2, 8))

    tk.Label(
        form_card,
        text="제품 종류",
        bg=_COLORS["surface"],
        fg=_COLORS["text_sub"],
        font=(_FONT_FAMILY, 9, "bold"),
    ).grid(row=3, column=0, sticky="w")
    category_combo = ttk.Combobox(
        form_card,
        textvariable=category_var,
        values=[_CATEGORY_PLACEHOLDER, *(label for _, label in _CATEGORIES)],
        state="readonly",
        font=(_FONT_FAMILY, 10),
    )
    category_combo.grid(row=4, column=0, sticky="ew", pady=(2, 8))

    tk.Label(
        form_card,
        text="주요 성분 · 복수 선택",
        bg=_COLORS["surface"],
        fg=_COLORS["text_sub"],
        font=(_FONT_FAMILY, 9, "bold"),
    ).grid(row=5, column=0, sticky="w")

    search_row = tk.Frame(form_card, bg=_COLORS["surface"])
    search_row.grid(row=6, column=0, sticky="ew", pady=(2, 4))
    search_row.columnconfigure(0, weight=1)
    search_entry = tk.Entry(
        search_row,
        textvariable=search_var,
        bg=_COLORS["field_bg"],
        fg=_COLORS["text"],
        relief="solid",
        bd=1,
        font=(_FONT_FAMILY, 9),
    )
    search_entry.grid(row=0, column=0, sticky="ew", ipady=3, padx=(0, 6))
    tk.Label(
        search_row,
        text="성분명 검색",
        bg=_COLORS["surface"],
        fg=_COLORS["muted"],
        font=(_FONT_FAMILY, 8),
    ).grid(row=0, column=1, sticky="e")

    selected_summary_label = tk.Label(
        form_card,
        text="선택한 성분 (0개): 없음",
        bg=_COLORS["surface"],
        fg=_COLORS["muted"],
        font=(_FONT_FAMILY, 8),
        anchor="w",
        wraplength=360,
        justify="left",
    )
    selected_summary_label.grid(row=7, column=0, sticky="ew", pady=(0, 4))

    chips_grid = tk.Frame(form_card, bg=_COLORS["surface"])
    chips_grid.grid(row=8, column=0, sticky="nsew", pady=(0, 4))
    for col_idx in range(3):
        chips_grid.columnconfigure(col_idx, weight=1, uniform="ingcol")

    ing_pager_frame = tk.Frame(form_card, bg=_COLORS["surface"])
    ing_pager_frame.grid(row=9, column=0, sticky="ew", pady=(2, 0))

    action_row = tk.Frame(
        left_stack,
        bg=_COLORS["surface"],
        highlightthickness=1,
        highlightbackground=_COLORS["border"],
        padx=14,
        pady=6,
    )
    action_row.grid(row=1, column=0, sticky="ew", pady=(0, 6))

    simulate_btn = tk.Button(
        action_row,
        text="시뮬레이션",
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
    simulate_btn.pack(side="left", padx=(0, 8))

    confirm_btn = tk.Button(
        action_row,
        text="구매 확정",
        state="disabled",
        bg=_COLORS["btn_off_bg"],
        fg=_COLORS["btn_off_fg"],
        relief="flat",
        padx=14,
        pady=7,
        font=(_FONT_FAMILY, 10, "bold"),
    )
    confirm_btn.pack(side="left")

    # Bottom left context card
    context_card = tk.Frame(
        left_stack,
        bg=_COLORS["surface"],
        highlightthickness=1,
        highlightbackground=_COLORS["border"],
        padx=14,
        pady=6,
    )
    context_card.grid(row=2, column=0, sticky="ew")
    context_title_label = tk.Label(
        context_card,
        text="비교 기준",
        bg=_COLORS["surface"],
        fg=_COLORS["primary"],
        font=(_FONT_FAMILY, 10, "bold"),
        anchor="w",
    )
    context_title_label.pack(fill="x")
    context_info_label = tk.Label(
        context_card,
        text="",
        bg=_COLORS["surface"],
        fg=_COLORS["text"],
        font=(_FONT_FAMILY, 9),
        anchor="w",
        justify="left",
        wraplength=360,
    )
    context_info_label.pack(fill="x", pady=(2, 2))
    context_note_label = tk.Label(
        context_card,
        text="시뮬레이션은 기존 목록을 변경하지 않습니다.",
        bg=_COLORS["surface"],
        fg=_COLORS["muted"],
        font=(_FONT_FAMILY, 8),
        anchor="w",
        justify="left",
        wraplength=360,
    )
    context_note_label.pack(fill="x")

    # --- Right Column: Result Card (UI-07 / UI-08 / UI-09) ---
    result_card = tk.Frame(
        container,
        bg=_COLORS["surface"],
        highlightthickness=1,
        highlightbackground=_COLORS["border"],
        padx=16,
        pady=6,
    )
    result_card.grid(row=2, column=1, sticky="nsew")
    result_card.columnconfigure(0, weight=1)
    result_card.rowconfigure(0, weight=0)
    result_card.rowconfigure(1, weight=1)

    result_top = tk.Frame(result_card, bg=_COLORS["surface"])
    result_top.grid(row=0, column=0, sticky="ew", pady=(0, 4))
    tk.Label(
        result_top,
        text="시뮬레이션 결과",
        bg=_COLORS["surface"],
        fg=_COLORS["primary"],
        font=(_FONT_FAMILY, 12, "bold"),
    ).pack(side="left")

    result_detail_btn_holder = tk.Frame(result_top, bg=_COLORS["surface"])
    result_detail_btn_holder.pack(side="right")

    result_body = tk.Frame(result_card, bg=_COLORS["surface"])
    result_body.grid(row=1, column=0, sticky="nsew")
    result_body.columnconfigure(0, weight=1)
    result_body.rowconfigure(0, weight=1)

    def _sync_buttons() -> None:
        if view_state["is_saving"]:
            simulate_btn.configure(
                state="disabled",
                bg=_COLORS["btn_off_bg"],
                fg=_COLORS["btn_off_fg"],
                cursor="arrow",
            )
            confirm_btn.configure(
                state="disabled",
                bg=_COLORS["btn_off_bg"],
                fg=_COLORS["btn_off_fg"],
                cursor="arrow",
            )
            return

        simulate_btn.configure(
            state="normal",
            bg=_COLORS["primary"],
            fg=_COLORS["surface"],
            cursor="hand2",
        )
        if _is_preview_valid():
            confirm_btn.configure(
                state="normal",
                bg=_COLORS["primary"],
                fg=_COLORS["surface"],
                cursor="hand2",
            )
        else:
            confirm_btn.configure(
                state="disabled",
                bg=_COLORS["btn_off_bg"],
                fg=_COLORS["btn_off_fg"],
                cursor="arrow",
            )

    def _render_ingredient_selector() -> None:
        for child in chips_grid.winfo_children():
            child.destroy()
        for child in ing_pager_frame.winfo_children():
            child.destroy()

        selected = view_state["selected_ingredients"]
        if selected:
            names = [ingredient_name_by_id.get(iid, iid) for iid in selected]
            preview_names = ", ".join(names[:4])
            if len(names) > 4:
                preview_names += f" 외 {len(names) - 4}개"
            selected_summary_label.configure(
                text=f"선택한 성분 ({len(selected)}개): {_truncate_text(preview_names, 46)}",
                fg=_COLORS["primary"],
            )
        else:
            selected_summary_label.configure(text="선택한 성분 (0개): 없음", fg=_COLORS["muted"])

        filtered = _filter_ingredients(ingredients, search_var.get())
        total_pages = max(1, (len(filtered) + _INGREDIENT_PAGE_SIZE - 1) // _INGREDIENT_PAGE_SIZE)
        page = min(max(view_state["ingredient_page"], 0), total_pages - 1)
        view_state["ingredient_page"] = page
        start = page * _INGREDIENT_PAGE_SIZE
        page_items = filtered[start : start + _INGREDIENT_PAGE_SIZE]

        if not page_items:
            tk.Label(
                chips_grid,
                text="검색 조건에 맞는 성분이 없습니다.",
                bg=_COLORS["surface"],
                fg=_COLORS["muted"],
                font=(_FONT_FAMILY, 9),
            ).grid(row=0, column=0, columnspan=3, sticky="w", pady=8)
        else:
            selected_set = set(selected)
            for idx, item in enumerate(page_items):
                iid = str(item.get("id", ""))
                iname = str(item.get("name", iid))
                is_on = iid in selected_set
                prefix = "☑ " if is_on else "☐ "
                btn = tk.Button(
                    chips_grid,
                    text=prefix + _truncate_text(iname, 11),
                    command=lambda target_id=iid: _toggle_ingredient(target_id),
                    bg=_COLORS["chip_on_bg"] if is_on else _COLORS["chip_bg"],
                    fg=_COLORS["primary"] if is_on else _COLORS["text"],
                    activebackground=_COLORS["chip_on_bg"],
                    highlightthickness=1,
                    highlightbackground=_COLORS["chip_on_border"] if is_on else _COLORS["chip_border"],
                    relief="solid",
                    bd=1,
                    padx=5,
                    pady=4,
                    anchor="w",
                    font=(_FONT_FAMILY, 8, "bold" if is_on else "normal"),
                    cursor="hand2",
                )
                btn.grid(row=idx // 3, column=idx % 3, sticky="ew", padx=2, pady=2)

        def _step_page(delta: int) -> None:
            view_state["ingredient_page"] = max(0, min(total_pages - 1, view_state["ingredient_page"] + delta))
            _render_ingredient_selector()

        tk.Button(
            ing_pager_frame,
            text="‹ 이전",
            command=lambda: _step_page(-1),
            state="normal" if page > 0 else "disabled",
            bg=_COLORS["surface"],
            fg=_COLORS["primary"],
            relief="solid",
            bd=1,
            padx=6,
            pady=1,
            font=(_FONT_FAMILY, 8),
        ).pack(side="left")
        tk.Label(
            ing_pager_frame,
            text=f"{page + 1} / {total_pages}",
            bg=_COLORS["surface"],
            fg=_COLORS["muted"],
            font=(_FONT_FAMILY, 8, "bold"),
        ).pack(side="left", expand=True)
        tk.Button(
            ing_pager_frame,
            text="다음 ›",
            command=lambda: _step_page(1),
            state="normal" if page < total_pages - 1 else "disabled",
            bg=_COLORS["surface"],
            fg=_COLORS["primary"],
            relief="solid",
            bd=1,
            padx=6,
            pady=1,
            font=(_FONT_FAMILY, 8),
        ).pack(side="right")

    def _update_context_card(state_snapshot: dict[str, Any] | None = None) -> None:
        state = state_snapshot if state_snapshot is not None else get_state()
        skin_type = state.get("skin_type")
        product_count = len(state.get("products", []))
        if skin_type is None:
            skin_text = "피부 타입 미선택"
        else:
            skin_text = f"{_SKIN_LABELS.get(str(skin_type), str(skin_type))} 피부"

        if _is_preview_valid():
            context_title_label.configure(text="구매 확정 안내")
            context_info_label.configure(text=f"{skin_text} · 현재 보유 제품 {product_count}개")
            context_note_label.configure(text="확정하면 후보가 내 화장대에 추가됩니다.")
        else:
            context_title_label.configure(text="비교 기준")
            context_info_label.configure(text=f"{skin_text} · 보유 제품 {product_count}개")
            if skin_type is None:
                context_note_label.configure(text="내 화장대에서 피부 타입을 선택해 주세요.")
            else:
                context_note_label.configure(text="시뮬레이션은 기존 목록을 변경하지 않습니다.")

    def _open_detail_dialog() -> None:
        preview = view_state["preview"]
        if preview is None:
            return
        snap_state = preview["state"]
        result = preview["result"]
        existing_products = snap_state.get("products", [])
        candidate_product = result.get("candidate", {})
        product_labels = _build_purchase_product_labels(existing_products, candidate_product)

        dialog = tk.Toplevel(root_frame)
        _register_dialog(dialog)
        dialog.title("구매 시뮬레이션 전체 상세 내역")
        dialog.geometry("820x580")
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
        text_widget.tag_configure("bad", font=(_FONT_FAMILY, 10, "bold"), foreground=_COLORS["bad_fg"])
        text_widget.tag_configure("warn", font=(_FONT_FAMILY, 10, "bold"), foreground=_COLORS["warn_fg"])
        text_widget.tag_configure("muted", font=(_FONT_FAMILY, 9), foreground=_COLORS["muted"])

        cand_id = str(candidate_product.get("id", ""))
        cand_label = product_labels.get(cand_id, f"{candidate_product.get('name', '')} (구매 후보)")
        summary_key = str(result.get("summary", ""))
        summary_text, _ = _SUMMARY_INFO.get(summary_key, (summary_key, "unknown"))

        text_widget.insert("end", f"후보 제품: {cand_label}\n", "h1")
        text_widget.insert("end", f"종합 판정: {summary_text}\n\n")

        pairs = result.get("pairs", {})
        matches = pairs.get("matches", [])
        unruled = pairs.get("unruled_pairs", [])
        unknowns = pairs.get("unknown_combinations", [])

        text_widget.insert("end", f"1. 후보 관련 충돌·주의 ({len(matches)}건)\n", "h1")
        if not matches:
            text_widget.insert("end", "  - 확인된 충돌·주의 규칙이 없습니다.\n\n", "muted")
        else:
            for idx, match in enumerate(matches, start=1):
                pids = match.get("product_ids", [])
                p1 = product_labels.get(str(pids[0]), str(pids[0])) if len(pids) >= 1 else ""
                p2 = product_labels.get(str(pids[1]), str(pids[1])) if len(pids) >= 2 else ""
                rule = match.get("rule", {})
                level = str(rule.get("level", ""))
                level_text, level_tag = _RULE_LEVEL_INFO.get(level, (level, "muted"))
                r_pair = rule.get("pair", [])
                i1 = ingredient_name_by_id.get(str(r_pair[0]), str(r_pair[0])) if len(r_pair) >= 1 else ""
                i2 = ingredient_name_by_id.get(str(r_pair[1]), str(r_pair[1])) if len(r_pair) >= 2 else ""
                text_widget.insert("end", f"  {idx}) {p1} × {p2} — ")
                text_widget.insert("end", f"[{level_text}]\n", level_tag if level_tag in ("bad", "warn") else "muted")
                text_widget.insert("end", f"     성분 조합: {i1} × {i2}\n")
                text_widget.insert("end", f"     이유: {rule.get('reason', '')}\n")
                text_widget.insert("end", f"     해결 방법: {rule.get('fix', '')}\n")
                text_widget.insert("end", f"     출처: {rule.get('source', '')}\n\n", "muted")

        text_widget.insert("end", f"2. 규칙 없는 제품쌍 ({len(unruled)}건)\n", "h1")
        if not unruled:
            text_widget.insert("end", "  - 해당 제품쌍이 없습니다.\n\n", "muted")
        else:
            for idx, pair in enumerate(unruled, start=1):
                p1 = product_labels.get(str(pair[0]), str(pair[0])) if len(pair) >= 1 else ""
                p2 = product_labels.get(str(pair[1]), str(pair[1])) if len(pair) >= 2 else ""
                text_widget.insert("end", f"  {idx}) {p1} × {p2} — 이 제품쌍에 등록된 규칙 없음\n")
            text_widget.insert("end", "\n")

        text_widget.insert("end", f"3. 판단 정보 부족 — 미등록 개별 성분 조합 ({len(unknowns)}건)\n", "h1")
        if not unknowns:
            text_widget.insert("end", "  - 미등록 개별 성분 조합이 없습니다.\n\n", "muted")
        else:
            for idx, item in enumerate(unknowns, start=1):
                pids = item.get("product_ids", [])
                iids = item.get("ingredient_ids", [])
                p1 = product_labels.get(str(pids[0]), str(pids[0])) if len(pids) >= 1 else ""
                p2 = product_labels.get(str(pids[1]), str(pids[1])) if len(pids) >= 2 else ""
                ing1 = ingredient_name_by_id.get(str(iids[0]), str(iids[0])) if len(iids) >= 1 else ""
                ing2 = ingredient_name_by_id.get(str(iids[1]), str(iids[1])) if len(iids) >= 2 else ""
                same_note = " (같은 성분)" if len(iids) == 2 and iids[0] == iids[1] else ""
                text_widget.insert("end", f"  {idx}) {p1}({ing1}) × {p2}({ing2}) — 판단 정보 부족{same_note}\n")
            text_widget.insert("end", "\n")

        skin_fit = result.get("skin_fit", {})
        fit_status = str(skin_fit.get("status", ""))
        fit_label, _ = _SKIN_FIT_INFO.get(fit_status, (fit_status, "unknown"))
        text_widget.insert("end", f"4. 후보 피부 타입 적합성 — {fit_label}\n", "h1")
        reasons = skin_fit.get("reasons", [])
        if reasons:
            for reason in reasons:
                text_widget.insert("end", f"  • {reason}\n")
        else:
            text_widget.insert("end", "  - 확인된 부적합·정보 부족 항목 없음\n", "muted")
        text_widget.insert("end", "\n")

        placements = result.get("placements", [])
        text_widget.insert("end", f"5. 예상 루틴 위치 ({len(placements)}건)\n", "h1")
        if not placements:
            text_widget.insert("end", f"  - {_NO_PLACEMENT_TEXT}\n\n", "muted")
        else:
            for idx, placement in enumerate(placements, start=1):
                _, p_head, p_detail = _format_placement_line(placement)
                text_widget.insert("end", f"  {idx}) {p_head} ({p_detail})\n")
            text_widget.insert("end", "\n")

        notes = result.get("notes", [])
        text_widget.insert("end", f"6. 참고 안내 ({len(notes)}건)\n", "h1")
        for note in notes:
            text_widget.insert("end", f"  • {note}\n")
        text_widget.insert("end", f"\n{_EXISTING_PAIR_NOTICE}\n", "muted")
        text_widget.insert("end", f"{_DISCLAIMER_TEXT}\n", "muted")
        text_widget.configure(state="disabled")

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

    def _clear_result_area() -> None:
        for child in result_body.winfo_children():
            child.destroy()
        for child in result_detail_btn_holder.winfo_children():
            child.destroy()

    def _render_result_area() -> None:
        _clear_result_area()
        mode = view_state["result_mode"]

        if mode != "result" or view_state["preview"] is None:
            if mode == "invalidated":
                subtitle_label.configure(text="후보가 바뀌었어요. 다시 비교해 주세요.")
            elif mode == "error":
                subtitle_label.configure(text="입력과 상태를 확인한 뒤 다시 실행해 주세요.")
            else:
                subtitle_label.configure(text="새 화장품을 미리 살펴볼까요?")

            empty_box = tk.Frame(
                result_body,
                bg=_COLORS["empty_bg"],
                highlightthickness=1,
                highlightbackground=_COLORS["border_alt"],
                padx=24,
                pady=24,
            )
            empty_box.grid(row=0, column=0, sticky="nsew")
            empty_box.columnconfigure(0, weight=1)
            empty_box.rowconfigure(0, weight=1)

            inner = tk.Frame(empty_box, bg=_COLORS["empty_bg"])
            inner.grid(row=0, column=0)

            tk.Label(
                inner,
                text=view_state["empty_title"],
                bg=_COLORS["empty_bg"],
                fg=_COLORS["primary"],
                font=(_FONT_FAMILY, 13, "bold"),
            ).pack(pady=(0, 6))
            tk.Label(
                inner,
                text=view_state["empty_subtitle"],
                bg=_COLORS["empty_bg"],
                fg=_COLORS["muted"],
                font=(_FONT_FAMILY, 9),
                wraplength=480,
                justify="center",
            ).pack(pady=(0, 10))
            return

        # --- UI-08: Valid Preview Result ---
        preview = view_state["preview"]
        snap_state = preview["state"]
        result = preview["result"]
        existing_products = snap_state.get("products", [])
        candidate_product = result.get("candidate", {})
        product_labels = _build_purchase_product_labels(existing_products, candidate_product)

        subtitle_label.configure(text="구매 전후의 차이를 확인해요.")

        tk.Button(
            result_detail_btn_holder,
            text="전체 상세 보기",
            command=_open_detail_dialog,
            bg=_COLORS["surface"],
            fg=_COLORS["primary"],
            highlightthickness=1,
            highlightbackground=_COLORS["border_alt"],
            relief="solid",
            bd=1,
            padx=9,
            pady=2,
            font=(_FONT_FAMILY, 8, "bold"),
            cursor="hand2",
        ).pack(side="right")

        res_root = tk.Frame(result_body, bg=_COLORS["surface"])
        res_root.grid(row=0, column=0, sticky="nsew")
        res_root.columnconfigure(0, weight=1)

        # 1) Compare Bar + Summary Badge (no safety/purchasable wording)
        summary_key = str(result.get("summary", ""))
        summary_label, summary_kind = _SUMMARY_INFO.get(summary_key, (summary_key, "unknown"))
        cand_id = str(candidate_product.get("id", ""))
        cand_label = product_labels.get(cand_id, f"{candidate_product.get('name', '')} (구매 후보)")

        compare_row = tk.Frame(res_root, bg=_COLORS["surface"])
        compare_row.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        compare_row.columnconfigure(0, weight=1)
        compare_row.columnconfigure(1, weight=0)
        compare_row.columnconfigure(2, weight=1)

        before_box = tk.Frame(compare_row, bg=_COLORS["compare_before_bg"], padx=10, pady=3)
        before_box.grid(row=0, column=0, sticky="ew")
        tk.Label(before_box, text="구매 전", bg=_COLORS["compare_before_bg"], fg=_COLORS["muted"], font=(_FONT_FAMILY, 8)).pack(
            anchor="w"
        )
        tk.Label(
            before_box,
            text=f"보유 제품 {len(existing_products)}개",
            bg=_COLORS["compare_before_bg"],
            fg=_COLORS["primary"],
            font=(_FONT_FAMILY, 10, "bold"),
        ).pack(anchor="w")

        tk.Label(compare_row, text="→", bg=_COLORS["surface"], fg=_COLORS["primary"], font=(_FONT_FAMILY, 12, "bold"), padx=8).grid(
            row=0, column=1
        )

        after_box = tk.Frame(compare_row, bg=_COLORS["compare_after_bg"], padx=10, pady=3)
        after_box.grid(row=0, column=2, sticky="ew")
        tk.Label(
            after_box,
            text=f"구매 후 · 가상 비교 ({_truncate_text(cand_label, 22)})",
            bg=_COLORS["compare_after_bg"],
            fg=_COLORS["muted"],
            font=(_FONT_FAMILY, 8),
        ).pack(anchor="w")
        after_line = tk.Frame(after_box, bg=_COLORS["compare_after_bg"])
        after_line.pack(fill="x")
        tk.Label(
            after_line,
            text=f"제품 {len(existing_products) + 1}개",
            bg=_COLORS["compare_after_bg"],
            fg=_COLORS["text"],
            font=(_FONT_FAMILY, 10, "bold"),
        ).pack(side="left", padx=(0, 6))
        _make_badge(after_line, summary_label, summary_kind).pack(side="left")

        # 2) Summary Banner
        sum_bg, sum_fg = {
            "bad": (_COLORS["bad_bg"], _COLORS["bad_fg"]),
            "warn": (_COLORS["warn_bg"], _COLORS["warn_fg"]),
            "unknown": (_COLORS["unknown_bg"], _COLORS["unknown_fg"]),
        }.get(summary_kind, (_COLORS["unknown_bg"], _COLORS["unknown_fg"]))
        sum_banner = tk.Frame(res_root, bg=sum_bg, padx=10, pady=3)
        sum_banner.grid(row=1, column=0, sticky="ew", pady=(0, 4))
        tk.Label(
            sum_banner,
            text=f"종합 판정: {summary_label}",
            bg=sum_bg,
            fg=sum_fg,
            font=(_FONT_FAMILY, 10, "bold"),
            anchor="w",
        ).pack(side="left")
        tk.Label(
            sum_banner,
            text="확인된 판정 기준이며 정보 부족 항목과 별도입니다.",
            bg=sum_bg,
            fg=sum_fg,
            font=(_FONT_FAMILY, 8),
            anchor="e",
        ).pack(side="right")

        # 3) Candidate-related Matches + Separate Unruled/Unknown Section
        pairs = result.get("pairs", {})
        matches = pairs.get("matches", [])
        unruled = pairs.get("unruled_pairs", [])
        unknowns = pairs.get("unknown_combinations", [])

        pair_box = tk.Frame(
            res_root,
            bg=_COLORS["surface"],
            highlightthickness=1,
            highlightbackground=_COLORS["border"],
            padx=10,
            pady=4,
        )
        pair_box.grid(row=2, column=0, sticky="ew", pady=(0, 4))
        pair_box.columnconfigure(0, weight=1)

        pair_head = tk.Frame(pair_box, bg=_COLORS["surface"])
        pair_head.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        tk.Label(
            pair_head,
            text=f"기존 제품과의 충돌·주의 ({len(matches)}건)",
            bg=_COLORS["surface"],
            fg=_COLORS["primary"],
            font=(_FONT_FAMILY, 10, "bold"),
        ).pack(side="left")
        tk.Label(
            pair_head,
            text=_EXISTING_PAIR_NOTICE,
            bg=_COLORS["surface"],
            fg=_COLORS["muted"],
            font=(_FONT_FAMILY, 8),
        ).pack(side="right")

        if not matches:
            tk.Label(
                pair_box,
                text="후보와 관련해 확인된 충돌·주의 규칙이 없습니다.",
                bg=_COLORS["surface"],
                fg=_COLORS["muted"],
                font=(_FONT_FAMILY, 9),
                anchor="w",
            ).grid(row=1, column=0, sticky="ew", pady=(0, 4))
        else:
            total_m_pages = max(1, (len(matches) + _MATCH_PAGE_SIZE - 1) // _MATCH_PAGE_SIZE)
            m_page = min(max(view_state["match_page"], 0), total_m_pages - 1)
            view_state["match_page"] = m_page
            m_start = m_page * _MATCH_PAGE_SIZE
            visible_matches = matches[m_start : m_start + _MATCH_PAGE_SIZE]

            m_list = tk.Frame(pair_box, bg=_COLORS["surface"])
            m_list.grid(row=1, column=0, sticky="ew")
            m_list.columnconfigure(0, weight=1)

            for idx, match in enumerate(visible_matches):
                pids = match.get("product_ids", [])
                p1 = product_labels.get(str(pids[0]), str(pids[0])) if len(pids) >= 1 else ""
                p2 = product_labels.get(str(pids[1]), str(pids[1])) if len(pids) >= 2 else ""
                rule = match.get("rule", {})
                level = str(rule.get("level", ""))
                level_text, level_kind = _RULE_LEVEL_INFO.get(level, (level, "unknown"))
                r_pair = rule.get("pair", [])
                i1 = ingredient_name_by_id.get(str(r_pair[0]), str(r_pair[0])) if len(r_pair) >= 1 else ""
                i2 = ingredient_name_by_id.get(str(r_pair[1]), str(r_pair[1])) if len(r_pair) >= 2 else ""

                row_card = tk.Frame(
                    m_list,
                    bg=_COLORS["empty_bg"],
                    highlightthickness=1,
                    highlightbackground=_COLORS["border"],
                    padx=8,
                    pady=4,
                )
                row_card.grid(row=idx, column=0, sticky="ew", pady=2)
                top_r = tk.Frame(row_card, bg=_COLORS["empty_bg"])
                top_r.pack(fill="x")
                tk.Label(
                    top_r,
                    text=f"{_truncate_text(p1, 18)} × {_truncate_text(p2, 18)} ({i1} × {i2})",
                    bg=_COLORS["empty_bg"],
                    fg=_COLORS["primary"],
                    font=(_FONT_FAMILY, 9, "bold"),
                ).pack(side="left")
                _make_badge(top_r, level_text, level_kind).pack(side="right")

                tk.Label(
                    row_card,
                    text=f"이유: {_truncate_text(str(rule.get('reason', '')), 48)} | 해결: {_truncate_text(str(rule.get('fix', '')), 42)}",
                    bg=_COLORS["empty_bg"],
                    fg=_COLORS["text"],
                    font=(_FONT_FAMILY, 8),
                    anchor="w",
                ).pack(fill="x")

            if total_m_pages > 1:
                m_pager = tk.Frame(pair_box, bg=_COLORS["surface"])
                m_pager.grid(row=2, column=0, sticky="ew", pady=(3, 2))

                def _step_matches(delta: int) -> None:
                    view_state["match_page"] = max(0, min(total_m_pages - 1, view_state["match_page"] + delta))
                    _render_result_area()

                tk.Button(
                    m_pager,
                    text="‹ 이전",
                    command=lambda: _step_matches(-1),
                    state="normal" if m_page > 0 else "disabled",
                    bg=_COLORS["surface"],
                    fg=_COLORS["primary"],
                    relief="solid",
                    bd=1,
                    padx=6,
                    font=(_FONT_FAMILY, 8),
                ).pack(side="left")
                tk.Label(
                    m_pager,
                    text=f"{m_page + 1} / {total_m_pages}",
                    bg=_COLORS["surface"],
                    fg=_COLORS["muted"],
                    font=(_FONT_FAMILY, 8),
                ).pack(side="left", expand=True)
                tk.Button(
                    m_pager,
                    text="다음 ›",
                    command=lambda: _step_matches(1),
                    state="normal" if m_page < total_m_pages - 1 else "disabled",
                    bg=_COLORS["surface"],
                    fg=_COLORS["primary"],
                    relief="solid",
                    bd=1,
                    padx=6,
                    font=(_FONT_FAMILY, 8),
                ).pack(side="right")

        # Separate section for unruled_pairs & unknown_combinations (DEC-005)
        info_lack_box = tk.Frame(pair_box, bg=_COLORS["unknown_bg"], padx=8, pady=3)
        info_lack_box.grid(row=3, column=0, sticky="ew", pady=(4, 0))
        info_head = tk.Frame(info_lack_box, bg=_COLORS["unknown_bg"])
        info_head.pack(fill="x")
        _make_badge(info_head, "별도 확인 · 정보 부족", "unknown").pack(side="left", padx=(0, 6))
        tk.Label(
            info_head,
            text=f"규칙 없음 {len(unruled)}쌍 · 판단 정보 부족 개별 성분 조합 {len(unknowns)}건",
            bg=_COLORS["unknown_bg"],
            fg=_COLORS["text"],
            font=(_FONT_FAMILY, 8, "bold"),
        ).pack(side="left")

        lack_lines: list[str] = []
        if unruled:
            first_pair = unruled[0]
            p1 = product_labels.get(str(first_pair[0]), str(first_pair[0])) if len(first_pair) >= 1 else ""
            p2 = product_labels.get(str(first_pair[1]), str(first_pair[1])) if len(first_pair) >= 2 else ""
            lack_lines.append(
                f"규칙 없는 제품쌍 예: {_truncate_text(p1, 16)} × {_truncate_text(p2, 16)}"
                + (f" 외 {len(unruled) - 1}쌍" if len(unruled) > 1 else "")
            )
        if unknowns:
            first_u = unknowns[0]
            u_pids = first_u.get("product_ids", [])
            u_iids = first_u.get("ingredient_ids", [])
            up1 = product_labels.get(str(u_pids[0]), str(u_pids[0])) if len(u_pids) >= 1 else ""
            up2 = product_labels.get(str(u_pids[1]), str(u_pids[1])) if len(u_pids) >= 2 else ""
            ui1 = ingredient_name_by_id.get(str(u_iids[0]), str(u_iids[0])) if len(u_iids) >= 1 else ""
            ui2 = ingredient_name_by_id.get(str(u_iids[1]), str(u_iids[1])) if len(u_iids) >= 2 else ""
            lack_lines.append(
                f"미등록 조합 예: {_truncate_text(up1, 14)}({ui1}) × {_truncate_text(up2, 14)}({ui2})"
                + (f" 외 {len(unknowns) - 1}건" if len(unknowns) > 1 else "")
            )
        if not lack_lines:
            lack_lines.append("후보와 관련해 규칙 없음·판단 정보 부족 항목이 없습니다.")

        tk.Label(
            info_lack_box,
            text=" | ".join(lack_lines) + " (전체 상세 창에서 확인)",
            bg=_COLORS["unknown_bg"],
            fg=_COLORS["muted"],
            font=(_FONT_FAMILY, 8),
            anchor="w",
            wraplength=760,
            justify="left",
        ).pack(fill="x", pady=(2, 0))

        # 4) Split: Skin Fit (left) + Routine Placements (right)
        split_row = tk.Frame(res_root, bg=_COLORS["surface"])
        split_row.grid(row=3, column=0, sticky="ew", pady=(0, 4))
        split_row.columnconfigure(0, weight=1, uniform="sp")
        split_row.columnconfigure(1, weight=1, uniform="sp")

        # Skin Fit Card
        fit_box = tk.Frame(split_row, bg=_COLORS["mini_bg"], padx=10, pady=4)
        fit_box.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
        skin_fit = result.get("skin_fit", {})
        fit_status = str(skin_fit.get("status", ""))
        fit_label, fit_kind = _SKIN_FIT_INFO.get(fit_status, (fit_status, "unknown"))

        fit_head = tk.Frame(fit_box, bg=_COLORS["mini_bg"])
        fit_head.pack(fill="x", pady=(0, 4))
        tk.Label(
            fit_head,
            text="피부 타입 적합성",
            bg=_COLORS["mini_bg"],
            fg=_COLORS["primary"],
            font=(_FONT_FAMILY, 9, "bold"),
        ).pack(side="left")
        _make_badge(fit_head, fit_label, fit_kind).pack(side="right")

        reasons = skin_fit.get("reasons", [])
        if not reasons:
            tk.Label(
                fit_box,
                text="확인된 부적합·정보 부족 사유가 없습니다.",
                bg=_COLORS["mini_bg"],
                fg=_COLORS["muted"],
                font=(_FONT_FAMILY, 8),
                anchor="w",
                wraplength=340,
                justify="left",
            ).pack(fill="x")
        else:
            for reason in reasons[:2]:
                tk.Label(
                    fit_box,
                    text=f"• {_truncate_text(reason, 50)}",
                    bg=_COLORS["mini_bg"],
                    fg=_COLORS["text"],
                    font=(_FONT_FAMILY, 8),
                    anchor="w",
                    wraplength=340,
                    justify="left",
                ).pack(fill="x")
            if len(reasons) > 2:
                tk.Label(
                    fit_box,
                    text=f"외 {len(reasons) - 2}건 (전체 상세 보기에서 확인)",
                    bg=_COLORS["mini_bg"],
                    fg=_COLORS["muted"],
                    font=(_FONT_FAMILY, 8),
                    anchor="w",
                ).pack(fill="x")

        # Placements Card
        place_box = tk.Frame(split_row, bg=_COLORS["mini_bg"], padx=10, pady=4)
        place_box.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
        tk.Label(
            place_box,
            text="예상 루틴 위치",
            bg=_COLORS["mini_bg"],
            fg=_COLORS["primary"],
            font=(_FONT_FAMILY, 9, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 4))

        placements = result.get("placements", [])
        if not placements:
            tk.Label(
                place_box,
                text=_NO_PLACEMENT_TEXT,
                bg=_COLORS["mini_bg"],
                fg=_COLORS["warn_fg"],
                font=(_FONT_FAMILY, 8, "bold"),
                anchor="w",
                wraplength=340,
                justify="left",
            ).pack(fill="x")
        else:
            total_pl_pages = max(1, (len(placements) + _PLACEMENT_PAGE_SIZE - 1) // _PLACEMENT_PAGE_SIZE)
            pl_page = min(max(view_state["placement_page"], 0), total_pl_pages - 1)
            view_state["placement_page"] = pl_page
            pl_start = pl_page * _PLACEMENT_PAGE_SIZE
            for placement in placements[pl_start : pl_start + _PLACEMENT_PAGE_SIZE]:
                t_key, p_head, p_detail = _format_placement_line(placement)
                p_bg = _COLORS["am_bg"] if t_key == "am" else (_COLORS["pm_bg"] if t_key == "pm" else _COLORS["surface"])
                pill = tk.Frame(place_box, bg=p_bg, padx=6, pady=3)
                pill.pack(fill="x", pady=1)
                tk.Label(
                    pill,
                    text=f"{p_head} · {_truncate_text(p_detail, 36)}",
                    bg=p_bg,
                    fg=_COLORS["text"],
                    font=(_FONT_FAMILY, 8),
                    anchor="w",
                ).pack(fill="x")

            if total_pl_pages > 1:
                pl_pager = tk.Frame(place_box, bg=_COLORS["mini_bg"])
                pl_pager.pack(fill="x", pady=(3, 0))

                def _step_placements(delta: int) -> None:
                    view_state["placement_page"] = max(0, min(total_pl_pages - 1, view_state["placement_page"] + delta))
                    _render_result_area()

                tk.Button(
                    pl_pager,
                    text="‹",
                    command=lambda: _step_placements(-1),
                    state="normal" if pl_page > 0 else "disabled",
                    bg=_COLORS["surface"],
                    fg=_COLORS["primary"],
                    relief="solid",
                    bd=1,
                    padx=5,
                    font=(_FONT_FAMILY, 8),
                ).pack(side="left")
                tk.Label(
                    pl_pager,
                    text=f"{pl_page + 1}/{total_pl_pages}",
                    bg=_COLORS["mini_bg"],
                    fg=_COLORS["muted"],
                    font=(_FONT_FAMILY, 8),
                ).pack(side="left", expand=True)
                tk.Button(
                    pl_pager,
                    text="›",
                    command=lambda: _step_placements(1),
                    state="normal" if pl_page < total_pl_pages - 1 else "disabled",
                    bg=_COLORS["surface"],
                    fg=_COLORS["primary"],
                    relief="solid",
                    bd=1,
                    padx=5,
                    font=(_FONT_FAMILY, 8),
                ).pack(side="right")

        # 5) Notes (returned order) + Disclaimer
        notes_box = tk.Frame(res_root, bg=_COLORS["empty_bg"], padx=10, pady=3)
        notes_box.grid(row=4, column=0, sticky="ew")
        notes = result.get("notes", [])
        if notes:
            shown_notes = " | ".join(_truncate_text(note, 52) for note in notes[:2])
            if len(notes) > 2:
                shown_notes += f" 외 {len(notes) - 2}건 (전체 상세 보기에서 확인)"
            tk.Label(
                notes_box,
                text=f"참고 메모: {shown_notes}",
                bg=_COLORS["empty_bg"],
                fg=_COLORS["text"],
                font=(_FONT_FAMILY, 8),
                anchor="w",
                wraplength=760,
                justify="left",
            ).pack(fill="x", pady=(0, 2))
        tk.Label(
            notes_box,
            text=_DISCLAIMER_TEXT,
            bg=_COLORS["empty_bg"],
            fg=_COLORS["muted"],
            font=(_FONT_FAMILY, 8),
            anchor="w",
            wraplength=760,
            justify="left",
        ).pack(fill="x")

    def _invalidate_for_input_change() -> None:
        if view_state["suppress_invalidation"]:
            return
        view_state["post_confirm_pending"] = False
        had_preview = view_state["preview"] is not None
        view_state["preview"] = None
        view_state["match_page"] = 0
        view_state["placement_page"] = 0
        _close_all_dialogs()

        if had_preview:
            view_state["result_mode"] = "invalidated"
            view_state["empty_title"] = "이전 결과는 더 이상 유효하지 않습니다"
            view_state["empty_subtitle"] = "최신 입력을 기준으로 다시 비교하세요."
            _set_banner("warn", _INVALIDATED_BANNER_TEXT)
            _render_result_area()
        _update_context_card()
        _sync_buttons()

    def _toggle_ingredient(ingredient_id: str) -> None:
        selected = view_state["selected_ingredients"]
        if ingredient_id in selected:
            selected.remove(ingredient_id)
        else:
            selected.append(ingredient_id)
        _render_ingredient_selector()
        _invalidate_for_input_change()

    def _on_search_changed(*_args: Any) -> None:
        view_state["ingredient_page"] = 0
        _render_ingredient_selector()

    def _clear_inputs() -> None:
        view_state["suppress_invalidation"] = True
        try:
            name_var.set("")
            category_var.set(_CATEGORY_PLACEHOLDER)
            search_var.set("")
            view_state["selected_ingredients"] = []
            view_state["ingredient_page"] = 0
        finally:
            view_state["suppress_invalidation"] = False
        _render_ingredient_selector()

    def _on_simulate() -> None:
        if view_state["is_saving"]:
            return
        _close_all_dialogs()
        view_state["post_confirm_pending"] = False
        snapshot_state = get_state()
        _update_context_card(snapshot_state)

        category_key = _selected_category_key()
        selected_ids = list(view_state["selected_ingredients"])
        problems = _validate_candidate_inputs(snapshot_state, name_var.get(), category_key, selected_ids)
        if problems:
            view_state["preview"] = None
            view_state["result_mode"] = "error"
            view_state["empty_title"] = "시뮬레이션을 실행할 수 없습니다"
            view_state["empty_subtitle"] = problems[0]
            _set_banner("warn", problems[0])
            _render_result_area()
            _sync_buttons()
            return

        candidate_input = {
            "name": name_var.get().strip(),
            "category": category_key,
            "ingredient_ids": selected_ids,
        }
        draft_key = _current_draft_key()
        state_key = _state_signature(snapshot_state)

        try:
            result = actions["simulate_purchase"](snapshot_state, candidate_input, catalog)
        except ValueError:
            view_state["preview"] = None
            view_state["result_mode"] = "error"
            msg = "후보 입력이나 분석 기준을 확인하지 못했습니다. 입력을 확인한 뒤 다시 시뮬레이션해 주세요."
            view_state["empty_title"] = "입력을 확인해 주세요"
            view_state["empty_subtitle"] = msg
            _set_banner("error", msg)
            _render_result_area()
            _sync_buttons()
            return
        except OSError:
            view_state["preview"] = None
            view_state["result_mode"] = "error"
            msg = "데이터를 읽지 못해 시뮬레이션을 실행하지 못했습니다. 잠시 후 다시 시도해 주세요."
            view_state["empty_title"] = "시뮬레이션을 실행하지 못했습니다"
            view_state["empty_subtitle"] = msg
            _set_banner("error", msg)
            _render_result_area()
            _sync_buttons()
            return

        view_state["has_simulated_once"] = True
        view_state["match_page"] = 0
        view_state["placement_page"] = 0
        view_state["preview"] = {
            "draft_key": draft_key,
            "state_key": state_key,
            "state": snapshot_state,
            "candidate_input": candidate_input,
            "result": result,
        }
        view_state["result_mode"] = "result"
        _set_banner("info", f"시뮬레이션이 완료되었습니다. {_DISCLAIMER_TEXT}")
        _render_result_area()
        _update_context_card(snapshot_state)
        _sync_buttons()

    def _on_confirm() -> None:
        # Guard against stale or duplicate clicks at the very start of the handler.
        if view_state["is_saving"] or not _is_preview_valid():
            _sync_buttons()
            return

        preview = view_state["preview"]
        if preview is None:
            _sync_buttons()
            return

        view_state["is_saving"] = True
        _sync_buttons()

        summary_key = str(preview["result"].get("summary", ""))
        if summary_key == "review_required":
            proceed = messagebox.askyesno(
                "구매 확정 확인",
                "구매 전 검토 필요 판정입니다. 그래도 내 화장대에 추가할까요?",
                parent=root_frame.winfo_toplevel(),
            )
            if not proceed:
                view_state["is_saving"] = False
                _sync_buttons()
                return

        # Re-verify preview validity after confirmation modal before calling add_product.
        if (
            view_state["preview"] is not preview
            or _current_draft_key() != preview["draft_key"]
            or _state_signature(get_state()) != preview["state_key"]
        ):
            view_state["preview"] = None
            view_state["is_saving"] = False
            view_state["result_mode"] = "invalidated"
            view_state["empty_title"] = "이전 결과는 더 이상 유효하지 않습니다"
            view_state["empty_subtitle"] = "최신 입력을 기준으로 다시 비교하세요."
            _set_banner("warn", _INVALIDATED_BANNER_TEXT)
            _render_result_area()
            _update_context_card()
            _sync_buttons()
            return

        try:
            new_state = actions["add_product"](preview["state"], preview["candidate_input"], catalog)
        except ValueError:
            view_state["preview"] = None
            view_state["is_saving"] = False
            view_state["result_mode"] = "invalidated"
            msg = "입력 정보를 확인하지 못했습니다. 후보 이름, 종류, 성분을 확인한 뒤 다시 시뮬레이션해 주세요."
            view_state["empty_title"] = "입력을 확인해 주세요"
            view_state["empty_subtitle"] = msg
            _close_all_dialogs()
            _set_banner("error", msg)
            _render_result_area()
            _update_context_card()
            _sync_buttons()
            return
        except OSError:
            # Preserve preview, inputs, and existing state so the user can retry if input/state stays unchanged.
            view_state["is_saving"] = False
            _set_banner("error", "보유 목록에 저장하지 못했습니다. 잠시 후 다시 시도해 주세요.")
            _update_context_card()
            _sync_buttons()
            return

        # Confirm succeeded: invalidate preview BEFORE invoking on_state_saved so no duplicate confirm is possible.
        view_state["preview"] = None
        view_state["is_saving"] = False
        view_state["post_confirm_pending"] = True
        view_state["result_mode"] = "empty"
        view_state["empty_title"] = "내 화장대에 추가했습니다"
        view_state["empty_subtitle"] = "새 후보 제품을 입력하고 시뮬레이션을 실행할 수 있습니다."
        _close_all_dialogs()
        _clear_inputs()
        _set_banner("success", _CONFIRMED_BANNER_TEXT)
        _render_result_area()
        _update_context_card(new_state)
        _sync_buttons()

        on_state_saved(new_state)

    simulate_btn.configure(command=_on_simulate)
    confirm_btn.configure(command=_on_confirm)
    name_var.trace_add("write", lambda *_args: _invalidate_for_input_change())
    category_combo.bind("<<ComboboxSelected>>", lambda _e: _invalidate_for_input_change())
    search_var.trace_add("write", _on_search_changed)

    def refresh() -> None:
        """Invalidate previous preview without running simulation and reflect current state."""
        _close_all_dialogs()
        had_preview = view_state["preview"] is not None
        view_state["preview"] = None
        view_state["match_page"] = 0
        view_state["placement_page"] = 0

        if view_state["post_confirm_pending"]:
            view_state["post_confirm_pending"] = False
            view_state["result_mode"] = "empty"
            view_state["empty_title"] = "내 화장대에 추가했습니다"
            view_state["empty_subtitle"] = "새 후보 제품을 입력하고 시뮬레이션을 실행할 수 있습니다."
            _set_banner("success", _CONFIRMED_BANNER_TEXT)
        elif had_preview:
            view_state["result_mode"] = "invalidated"
            view_state["empty_title"] = "이전 결과는 더 이상 유효하지 않습니다"
            view_state["empty_subtitle"] = "최신 입력을 기준으로 다시 비교하세요."
            _set_banner("warn", _INVALIDATED_BANNER_TEXT)
        else:
            view_state["result_mode"] = "empty"
            view_state["empty_title"] = "구매 전 미리 확인하세요"
            view_state["empty_subtitle"] = "후보 제품의 정보를 입력하고 시뮬레이션을 실행하세요."
            _set_banner("info", "후보 제품 정보를 입력하고 시뮬레이션을 실행하세요.")

        _update_context_card()
        _render_result_area()
        _sync_buttons()

    _render_ingredient_selector()
    refresh()
    return root_frame, refresh
