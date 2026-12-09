"""My vanity tab (FE1, FR-01) following UI-01, UI-02 and UI-03.

The tab only handles input and display. Saving is delegated to the
``set_skin_type``, ``add_product`` and ``remove_product`` functions passed in
``actions``; the tab never mutates the state returned by ``get_state()``.

Rounded cards, chips and buttons are drawn on ``tk.Canvas`` (standard library
only) because plain tkinter widgets cannot have rounded corners.
"""

from __future__ import annotations

import math
import tkinter as tk
from tkinter import font as tkfont
from tkinter import messagebox, ttk
from typing import Any, Callable

# Design tokens aligned with SkinMatch_UI_Design_v1.html (00 디자인 시스템).
# Values match the FE2 analysis tab so both tabs share one palette.
_COLORS = {
    "bg_ivory": "#FAF8F3",
    "surface": "#FFFFFF",
    "border": "#E3E7DF",
    "border_alt": "#CBD8CC",
    "header_bg": "#D9EEE7",
    "primary": "#254D46",
    "primary_hover": "#1C3D37",
    "text": "#25413B",
    "text_sub": "#395C53",
    "muted": "#617169",
    "field_bg": "#FCFDFA",
    "field_border": "#CCD7CC",
    "chip_bg": "#F5F7F3",
    "chip_hover": "#EBF2EC",
    "chip_border": "#D7E0D5",
    "chip_on_bg": "#D5ECE4",
    "chip_on_border": "#78B7A8",
    "banner_bg": "#E2F0E9",
    "banner_border": "#D2DFD3",
    "error_bg": "#FBE8E5",
    "error_fg": "#A63838",
    "error_border": "#EBC4BE",
    "success_bg": "#E1EAE2",
    "success_fg": "#365C43",
    "btn_off_bg": "#E7EAE5",
    "btn_off_fg": "#858E86",
    "card_selected_bg": "#EEF7F3",
    "shadow": "#EEF0EA",
    "empty_bg": "#F4F9F5",
    "art_bg": "#EEF6F1",
    "art_glow": "#D9ECE3",
    "art_band": "#E4D8C9",
    "category_fg": "#56786B",
    "peach": "#F4CDBD",
    "lavender": "#DED9ED",
    "mint": "#A9D9CF",
    "mascot": "#79C9BB",
    "cheek": "#F4B5AD",
}
_FONT_FAMILY = "Malgun Gothic"
_HEADER_GRADIENT = [(0.0, "#B9E3DA"), (0.62, "#F8F4E9"), (1.0, "#F4CDBD")]

# Shared value lists from DATA_FORMAT.md (값, 화면 표시).
_SKIN_TYPES = [
    ("dry", "건성"),
    ("oily", "지성"),
    ("combination", "복합성"),
    ("dehydrated_oily", "수부지"),
    ("sensitive", "민감성"),
]
_SKIN_LABELS = dict(_SKIN_TYPES)
_CATEGORIES = [
    ("toner", "토너"),
    ("serum", "세럼"),
    ("cream", "크림"),
    ("mask", "마스크"),
    ("other", "기타"),
]
_CATEGORY_LABELS = dict(_CATEGORIES)
# Bottle colours and shapes for the product illustration (design product cards).
_CATEGORY_ART = {
    "toner": ("tall", "#B8C6DF"),
    "serum": ("dropper", "#8BCBBD"),
    "cream": ("jar", "#E9C0B3"),
    "mask": ("pouch", "#CFC6E6"),
    "other": ("tall", "#C9D3CB"),
}
_ALL_CATEGORIES = "all"
_CATEGORY_PLACEHOLDER = "종류 선택"

_PRODUCT_PAGE_SIZE = 6  # 3 × 2 shelf per page (design v3.1)
_PRODUCT_COLUMNS = 3
_INGREDIENT_PAGE_SIZE = 12  # chips wrap to the card width

_MSG_SAVE_FAILED = "저장하지 못했습니다. 입력을 확인하고 다시 시도해 주세요."
_MSG_INPUT_INVALID = "입력을 다시 확인해 주세요."
_MSG_EMPTY_SHELF = "등록된 제품이 없습니다"
_MSG_ACTION_MISSING = "저장 기능이 연결되지 않았습니다. 담당자에게 확인해 주세요."
_FOOTNOTE = "등록 정보는 이 PC에만 저장됩니다 · 오프라인"


# ---------------------------------------------------------------------------
# Pure helpers (no tkinter) — easy to read and to check by hand.
# ---------------------------------------------------------------------------


def _truncate_text(text: str, limit: int) -> str:
    """Shorten ``text`` to ``limit`` characters with an ellipsis."""
    return text if len(text) <= limit else text[: max(limit - 1, 1)] + "…"


def _duplicate_name_ids(products: list[dict[str, Any]]) -> set[str]:
    """Return the IDs of products whose name is shared with another product."""
    counts: dict[str, int] = {}
    for product in products:
        name = str(product.get("name", ""))
        counts[name] = counts.get(name, 0) + 1
    return {str(product.get("id", "")) for product in products if counts[str(product.get("name", ""))] > 1}


def _product_labels(products: list[dict[str, Any]], name_limit: int | None = None) -> dict[str, str]:
    """Map product ID to its display name: ``이름 (ID)`` only when the name is duplicated (DEC-006).

    Only the name part is shortened to ``name_limit``; the ID is always shown whole
    so products with the same name stay distinguishable.
    """
    duplicated = _duplicate_name_ids(products)
    labels: dict[str, str] = {}
    for product in products:
        product_id = str(product.get("id", ""))
        name = str(product.get("name", ""))
        shown = name if name_limit is None else _truncate_text(name, name_limit)
        labels[product_id] = f"{shown} ({product_id})" if product_id in duplicated else shown
    return labels


def _page_slice(items: list, page: int, size: int) -> tuple[list, int, int]:
    """Return ``(items on page, clamped page, total pages)``. Pages start at 0."""
    total_pages = max(1, (len(items) + size - 1) // size)
    page = min(max(page, 0), total_pages - 1)
    start = page * size
    return items[start : start + size], page, total_pages


def _filter_ingredients(ingredients: list[dict[str, Any]], query: str) -> list[dict[str, Any]]:
    """Return ingredients whose name, aliases or ID contain ``query`` (case-insensitive)."""
    needle = query.strip().casefold()
    if not needle:
        return list(ingredients)
    result = []
    for ingredient in ingredients:
        haystack = [ingredient.get("name", ""), ingredient.get("id", "")]
        haystack.extend(ingredient.get("aliases", []))
        if any(needle in str(text).casefold() for text in haystack):
            result.append(ingredient)
    return result


def _filter_products(products: list[dict[str, Any]], category: str) -> list[dict[str, Any]]:
    """Return products of ``category`` in stored order (``all`` keeps every product)."""
    if category == _ALL_CATEGORIES:
        return list(products)
    return [product for product in products if product.get("category") == category]


def _check_draft(name: str, category: str | None, ingredient_ids: list[str]) -> list[str]:
    """Return user-facing problems with a product draft before calling the backend.

    The backend still validates everything; this only gives quick, specific guidance.
    """
    problems = []
    if not name.strip():
        problems.append("제품명을 입력해 주세요.")
    if category not in _CATEGORY_LABELS:
        problems.append("제품 종류를 선택해 주세요.")
    if not ingredient_ids:
        problems.append("주요 성분을 한 개 이상 선택해 주세요.")
    elif len(set(ingredient_ids)) != len(ingredient_ids):
        problems.append("같은 성분이 중복 선택되었습니다.")
    return problems


def _ingredient_names(ingredient_ids: list[str], name_by_id: dict[str, str]) -> str:
    """Join ingredient names; unknown IDs are shown as-is so nothing is hidden."""
    return ", ".join(name_by_id.get(ingredient_id, ingredient_id) for ingredient_id in ingredient_ids)


def _blend(color_a: str, color_b: str, ratio: float) -> str:
    """Mix two ``#RRGGBB`` colours; ``ratio`` 0 gives ``color_a`` and 1 gives ``color_b``."""
    a = [int(color_a[i : i + 2], 16) for i in (1, 3, 5)]
    b = [int(color_b[i : i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * ratio):02X}" for x, y in zip(a, b))


def _gradient_color(stops: list[tuple[float, str]], position: float) -> str:
    """Colour at ``position`` (0–1) of a multi-stop linear gradient."""
    for (start, start_color), (end, end_color) in zip(stops, stops[1:]):
        if position <= end:
            span = end - start
            return _blend(start_color, end_color, 0 if span == 0 else (position - start) / span)
    return stops[-1][1]


def _rounded_points(x1: float, y1: float, x2: float, y2: float, radius: float) -> list[float]:
    """Polygon points of a rounded rectangle (clockwise, screen coordinates)."""
    radius = max(0.0, min(radius, (x2 - x1) / 2, (y2 - y1) / 2))
    corners = [
        (x1 + radius, y1 + radius, 180),
        (x2 - radius, y1 + radius, 270),
        (x2 - radius, y2 - radius, 0),
        (x1 + radius, y2 - radius, 90),
    ]
    points: list[float] = []
    for cx, cy, start in corners:
        for step in range(9):
            angle = math.radians(start + step * 90 / 8)
            points.extend((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    return points


# ---------------------------------------------------------------------------
# Rounded widgets (Canvas based, standard library only)
# ---------------------------------------------------------------------------


def _round_rect(canvas: tk.Canvas, x1: float, y1: float, x2: float, y2: float, radius: float, **options: Any) -> int:
    return canvas.create_polygon(_rounded_points(x1, y1, x2, y2, radius), **options)


# kind -> (fill, border, text colour, hover fill, bold)
_BUTTON_KINDS = {
    "primary": (_COLORS["primary"], _COLORS["primary"], _COLORS["surface"], _COLORS["primary_hover"], True),
    "alt": (_COLORS["surface"], _COLORS["border_alt"], _COLORS["primary"], _COLORS["chip_bg"], True),
    "chip": (_COLORS["chip_bg"], _COLORS["chip_border"], _COLORS["text"], _COLORS["chip_hover"], False),
    "chip_on": (_COLORS["chip_on_bg"], _COLORS["chip_on_border"], _COLORS["primary"], _COLORS["chip_on_bg"], True),
    "off": (_COLORS["btn_off_bg"], _COLORS["btn_off_bg"], _COLORS["btn_off_fg"], _COLORS["btn_off_bg"], True),
}


class _RoundButton(tk.Canvas):
    """A rounded button or chip. ``invoke()`` runs the command like ``tk.Button``."""

    def __init__(
        self,
        master: tk.Misc,
        text: str,
        command: Callable[[], None] | None = None,
        *,
        kind: str = "primary",
        size: int = 10,
        padx: int = 14,
        pady: int = 7,
        radius: int = 10,
        pill: bool = False,
        anchor: str = "center",
        trailing: str = "",
    ) -> None:
        super().__init__(
            master, highlightthickness=0, bd=0, bg=master.cget("bg"), cursor="hand2", takefocus=1,
        )
        self._text = text
        self._command = command
        self._kind = kind
        self._size = size
        self._padx = padx
        self._pady = pady
        self._radius = radius
        self._pill = pill
        self._anchor = anchor
        self._trailing = trailing
        self._enabled = True
        self._hover = False
        self._focused = False
        self._resize()
        self.bind("<Configure>", lambda _event: self._draw())
        self.bind("<Enter>", lambda _event: self._set_hover(True))
        self.bind("<Leave>", lambda _event: self._set_hover(False))
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<KeyPress-Return>", lambda _event: self.invoke())
        self.bind("<KeyPress-space>", lambda _event: self.invoke())
        self.bind("<FocusIn>", lambda _event: self._set_focus(True))
        self.bind("<FocusOut>", lambda _event: self._set_focus(False))

    # Public API ------------------------------------------------------------
    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def text(self) -> str:
        return self._text

    @property
    def kind(self) -> str:
        return self._kind

    def invoke(self) -> None:
        if self._enabled and self._command is not None:
            self._command()

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        self.configure(cursor="hand2" if enabled else "arrow", takefocus=1 if enabled else 0)
        self._draw()

    def set_kind(self, kind: str) -> None:
        if kind != self._kind:
            self._kind = kind
            self._resize()

    def set_text(self, text: str) -> None:
        if text != self._text:
            self._text = text
            self._resize()

    # Drawing ---------------------------------------------------------------
    def _font(self) -> tuple:
        bold = _BUTTON_KINDS["off" if not self._enabled else self._kind][4]
        return (_FONT_FAMILY, self._size, "bold" if bold else "normal")

    def _resize(self) -> None:
        measure = tkfont.Font(font=(_FONT_FAMILY, self._size, "bold"))
        label = self._text + (f"  {self._trailing}" if self._trailing else "")
        width = measure.measure(label) + 2 * self._padx
        height = measure.metrics("linespace") + 2 * self._pady
        self.configure(width=width, height=height)
        self._draw()

    def _draw(self) -> None:
        self.delete("all")
        width = max(self.winfo_width(), int(self.cget("width")) if self.winfo_width() <= 1 else 0)
        height = max(self.winfo_height(), int(self.cget("height")) if self.winfo_height() <= 1 else 0)
        fill, border, text_color, hover_fill, _bold = _BUTTON_KINDS[self._kind if self._enabled else "off"]
        if self._hover and self._enabled:
            fill = hover_fill
        if self._focused and self._enabled:
            border = _COLORS["primary"] if self._kind != "primary" else _COLORS["chip_on_border"]
        radius = height / 2 if self._pill else self._radius
        _round_rect(self, 1, 1, width - 1, height - 1, radius, fill=fill, outline=border, width=1)
        if self._anchor == "w":
            self.create_text(self._padx, height / 2, text=self._text, font=self._font(), fill=text_color, anchor="w")
        else:
            self.create_text(width / 2, height / 2, text=self._text, font=self._font(), fill=text_color)
        if self._trailing:
            self.create_text(
                width - self._padx, height / 2, text=self._trailing, font=self._font(), fill=text_color, anchor="e",
            )

    def _set_hover(self, hover: bool) -> None:
        self._hover = hover
        self._draw()

    def _set_focus(self, focused: bool) -> None:
        self._focused = focused
        self._draw()

    def _on_release(self, event: tk.Event) -> None:
        if 0 <= event.x <= self.winfo_width() and 0 <= event.y <= self.winfo_height():
            self.invoke()


class _RoundPanel(tk.Frame):
    """A frame with a rounded background. Put children in ``.body``."""

    def __init__(
        self,
        master: tk.Misc,
        *,
        fill: str,
        border: str,
        radius: int,
        pad: int,
        border_width: int = 1,
        shadow: int = 0,
        dash: tuple[int, ...] | None = None,
    ) -> None:
        super().__init__(master, bg=master.cget("bg"), highlightthickness=0, bd=0)
        self._fill = fill
        self._border = border
        self._radius = radius
        self._border_width = border_width
        self._shadow = shadow
        self._dash = dash
        self._canvas = tk.Canvas(self, highlightthickness=0, bd=0, bg=self.cget("bg"))
        self._canvas.place(x=0, y=0, relwidth=1, relheight=1)
        self.body = tk.Frame(self, bg=fill, highlightthickness=0, bd=0)
        self.body.pack(fill="both", expand=True, padx=pad, pady=(pad, pad + shadow))
        self.bind("<Configure>", lambda _event: self._draw())

    @property
    def canvas(self) -> tk.Canvas:
        return self._canvas

    def set_colors(self, fill: str | None = None, border: str | None = None, border_width: int | None = None) -> None:
        if fill is not None:
            self._fill = fill
            self.body.configure(bg=fill)
        if border is not None:
            self._border = border
        if border_width is not None:
            self._border_width = border_width
        self._draw()

    def _draw(self) -> None:
        canvas = self._canvas
        canvas.delete("panel")
        width, height = self.winfo_width(), self.winfo_height()
        if width <= 2 or height <= 2:
            return
        inset = self._border_width / 2 + 0.5
        bottom = height - inset - self._shadow
        if self._shadow:
            _round_rect(
                canvas, inset, inset + self._shadow, width - inset, height - inset, self._radius,
                fill=_COLORS["shadow"], outline="", tags="panel",
            )
        options: dict[str, Any] = {"fill": self._fill, "outline": self._border, "width": self._border_width}
        if self._dash:
            options["dash"] = self._dash
        _round_rect(canvas, inset, inset, width - inset, bottom, self._radius, tags="panel", **options)
        canvas.tag_lower("panel")


class _SlimScrollbar(tk.Canvas):
    """A thin rounded scrollbar thumb (drag it, or click the track to page)."""

    def __init__(self, master: tk.Misc, command: Callable[..., Any], width: int) -> None:
        super().__init__(master, width=width, highlightthickness=0, bd=0, bg=master.cget("bg"), cursor="arrow")
        self._command = command
        self._first, self._last = 0.0, 1.0
        self._hover = False
        self._drag: tuple[int, float] | None = None
        self.bind("<Configure>", lambda _event: self._draw())
        self.bind("<Enter>", lambda _event: self._set_hover(True))
        self.bind("<Leave>", lambda _event: self._set_hover(False))
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<B1-Motion>", self._on_drag)
        self.bind("<ButtonRelease-1>", lambda _event: setattr(self, "_drag", None))

    def set(self, first: str | float, last: str | float) -> None:
        self._first, self._last = float(first), float(last)
        self._draw()

    def _thumb(self) -> tuple[float, float]:
        height = max(self.winfo_height(), 1)
        top, bottom = self._first * height, self._last * height
        minimum = min(height, 24)
        if bottom - top < minimum:
            bottom = min(height, top + minimum)
            top = bottom - minimum
        return top, bottom

    def _draw(self) -> None:
        self.delete("all")
        width = self.winfo_width()
        top, bottom = self._thumb()
        color = "#A9BDB1" if self._hover or self._drag else "#CAD7CF"
        _round_rect(self, 1, top + 1, width - 1, bottom - 1, (width - 2) / 2, fill=color, outline="")

    def _set_hover(self, hover: bool) -> None:
        self._hover = hover
        self._draw()

    def _on_press(self, event: tk.Event) -> None:
        top, bottom = self._thumb()
        if top <= event.y <= bottom:
            self._drag = (event.y, self._first)
        else:
            self._command("scroll", -1 if event.y < top else 1, "pages")

    def _on_drag(self, event: tk.Event) -> None:
        if self._drag is None:
            return
        start_y, start_first = self._drag
        self._command("moveto", start_first + (event.y - start_y) / max(self.winfo_height(), 1))


class _ScrollArea(tk.Frame):
    """Vertical scroll area; the scrollbar only appears when content does not fit.

    With ``min_height`` the content fills the visible height but never gets
    shorter than ``min_height`` (used for the whole tab on small windows).
    """

    def __init__(self, master: tk.Misc, min_height: int = 0) -> None:
        bg = master.cget("bg")
        super().__init__(master, bg=bg, highlightthickness=0, bd=0)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self._min_height = min_height
        scale = max(1.0, self.winfo_fpixels("1i") / 96.0)
        self._bar_width = int(round(7 * scale))
        self._bar_gap = int(round(6 * scale))
        self._canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0, width=1, height=1)
        self._canvas.grid(row=0, column=0, sticky="nsew")
        # The bar is placed over the right edge so showing it never re-runs grid.
        self._scrollbar = _SlimScrollbar(self, self._canvas.yview, self._bar_width)
        self._canvas.configure(yscrollcommand=self._scrollbar.set)
        self.content = tk.Frame(self._canvas, bg=bg, highlightthickness=0, bd=0)
        self._window = self._canvas.create_window(0, 0, window=self.content, anchor="nw")
        self._scroll_visible = False
        self._pending = False
        self.content.bind("<Configure>", lambda _event: self._update(), add="+")
        self._canvas.bind("<Configure>", self._on_canvas_resize)

    @property
    def scroll_visible(self) -> bool:
        return self._scroll_visible

    def scroll_to_top(self) -> None:
        self._canvas.yview_moveto(0)

    def scroll_units(self, units: int) -> None:
        if self._scroll_visible:
            self._canvas.yview_scroll(units, "units")

    def _content_height(self) -> int:
        if self._min_height:
            return max(self._canvas.winfo_height(), self._min_height)
        return self.content.winfo_reqheight()

    def _content_width(self) -> int:
        width = self._canvas.winfo_width()
        if self._scroll_visible:
            width -= self._bar_width + self._bar_gap
        return max(width, 1)

    def _on_canvas_resize(self, event: tk.Event) -> None:
        self._canvas.itemconfigure(self._window, width=self._content_width())
        if self._min_height:
            self._canvas.itemconfigure(self._window, height=max(event.height, self._min_height))
        self._update()

    def _update(self) -> None:
        # Changing the grid inside a <Configure> handler can leave the canvas
        # unmapped, so the scrollbar is shown or hidden once Tk is idle.
        if not self._pending:
            self._pending = True
            self.after_idle(self._apply)

    def _apply(self) -> None:
        self._pending = False
        if not self.winfo_exists():
            return
        content_height = self._content_height()
        self._canvas.configure(scrollregion=(0, 0, self._canvas.winfo_width(), content_height))
        needs_scroll = self._canvas.winfo_height() > 1 and content_height > self._canvas.winfo_height() + 1
        if needs_scroll and not self._scroll_visible:
            self._scrollbar.place(relx=1.0, rely=0, relheight=1.0, anchor="ne", width=self._bar_width)
        elif not needs_scroll and self._scroll_visible:
            self._scrollbar.place_forget()
            self._canvas.yview_moveto(0)
        if needs_scroll != self._scroll_visible:
            self._scroll_visible = needs_scroll
            self._canvas.itemconfigure(self._window, width=self._content_width())


# ---------------------------------------------------------------------------
# Illustrations (simple vector shapes after the design's SVG bottles and Lumi)
# ---------------------------------------------------------------------------


def _draw_bottle(canvas: tk.Canvas, center_x: float, bottom: float, scale: float, shape: str, color: str, tags: str) -> None:
    """Draw a bottle in the design's 120×140 viewBox, anchored at its bottom centre."""

    def box(x1: float, y1: float, x2: float, y2: float) -> tuple[float, float, float, float]:
        return (
            center_x + (x1 - 60) * scale, bottom + (y1 - 132) * scale,
            center_x + (x2 - 60) * scale, bottom + (y2 - 132) * scale,
        )

    canvas.create_oval(*box(15, 121, 105, 135), fill="#DCE5DF", outline="", tags=tags)
    if shape == "jar":
        _round_rect(canvas, *box(21, 66, 99, 123), 14 * scale, fill=color, outline="", tags=tags)
        _round_rect(canvas, *box(18, 48, 102, 73), 8 * scale, fill="#E7DDD0", outline="", tags=tags)
    elif shape == "dropper":
        _round_rect(canvas, *box(35, 49, 85, 124), 13 * scale, fill=color, outline="", tags=tags)
        _round_rect(canvas, *box(46, 31, 74, 53), 4 * scale, fill="#E8E2D7", outline="", tags=tags)
        _round_rect(canvas, *box(52, 10, 68, 34), 8 * scale, fill="#385E55", outline="", tags=tags)
    elif shape == "pouch":
        _round_rect(canvas, *box(28, 34, 92, 124), 16 * scale, fill=color, outline="", tags=tags)
        _round_rect(canvas, *box(28, 28, 92, 42), 4 * scale, fill="#E6E0EF", outline="", tags=tags)
    else:  # tall
        _round_rect(canvas, *box(36, 30, 84, 124), 12 * scale, fill=color, outline="", tags=tags)
        _round_rect(canvas, *box(43, 13, 77, 36), 5 * scale, fill="#E6E0D7", outline="", tags=tags)
    _round_rect(canvas, *box(45, 81, 75, 106), 2 * scale, fill="#FFFFFF", outline="", tags=tags)
    for x1, y, x2 in ((50, 88, 70), (54, 93, 66), (57, 98, 63)):
        left_x, line_y, right_x, _ = box(x1, y, x2, y)
        canvas.create_line(left_x, line_y, right_x, line_y, fill="#58766B", width=max(1, scale * 1.4), tags=tags)
    left, top, _right, low = box(40, 57, 40, 75)
    canvas.create_line(left, top, left, low, fill="#FFFFFF", width=max(1, 3 * scale), capstyle="round", tags=tags)


def _draw_mascot(canvas: tk.Canvas, center_x: float, bottom: float, scale: float, tags: str) -> None:
    """Draw Lumi, the serum mascot, in the design's 160×150 viewBox."""

    def pt(x: float, y: float) -> tuple[float, float]:
        return center_x + (x - 80) * scale, bottom + (y - 140) * scale

    canvas.create_oval(*pt(34, 130), *pt(126, 144), fill="#DCE5DF", outline="", tags=tags)
    for start, end in (((62, 126), (62, 136)), ((98, 126), (98, 136))):
        canvas.create_line(*pt(*start), *pt(*end), fill=_COLORS["mascot"], width=10 * scale, capstyle="round", tags=tags)
    for start, end in (((31, 97), (18, 80)), ((129, 97), (142, 79))):
        canvas.create_line(*pt(*start), *pt(*end), fill=_COLORS["mascot"], width=9 * scale, capstyle="round", tags=tags)
    outline = [(80, 9), (66, 40), (36, 66), (26, 92), (36, 120), (80, 133), (124, 120), (134, 92), (124, 66), (94, 40)]
    points = [value for x, y in outline for value in pt(x, y)]
    canvas.create_polygon(points, smooth=True, fill=_COLORS["mascot"], outline="#FFFFFF", width=2 * scale, tags=tags)
    canvas.create_line(*pt(48, 63), *pt(38, 78), *pt(42, 92), smooth=True, fill="#C6EAE3",
                       width=6 * scale, capstyle="round", tags=tags)
    canvas.create_oval(*pt(97, 56), *pt(113, 72), fill="#B5E3DA", outline="", tags=tags)
    canvas.create_oval(*pt(60, 85), *pt(68, 97), fill=_COLORS["primary"], outline="", tags=tags)
    canvas.create_oval(*pt(92, 85), *pt(100, 97), fill=_COLORS["primary"], outline="", tags=tags)
    canvas.create_arc(*pt(72, 96), *pt(88, 110), start=200, extent=140, style="arc",
                      outline=_COLORS["primary"], width=max(1, 2.5 * scale), tags=tags)
    canvas.create_oval(*pt(45, 100), *pt(59, 106), fill=_COLORS["cheek"], outline="", tags=tags)
    canvas.create_oval(*pt(101, 100), *pt(115, 106), fill=_COLORS["cheek"], outline="", tags=tags)


def _draw_bubble(canvas: tk.Canvas, x: float, y: float, radius: float, tags: str) -> None:
    canvas.create_oval(x - radius, y - radius, x + radius, y + radius, fill="#E9F6F2", outline="#BFE3DA", tags=tags)
    canvas.create_oval(x - radius * 0.55, y - radius * 0.6, x - radius * 0.1, y - radius * 0.15,
                       fill="#FFFFFF", outline="", tags=tags)


# ---------------------------------------------------------------------------
# Tab factory
# ---------------------------------------------------------------------------


def create_vanity_tab(
    parent: ttk.Notebook,
    get_state: Callable[[], dict[str, Any]],
    on_state_saved: Callable[[dict[str, Any]], None],
    catalog: dict[str, Any],
    actions: dict[str, Callable[..., Any]],
) -> tuple[ttk.Frame, Callable[[], None]]:
    """Create the FR-01 vanity tab and return ``(frame, refresh)``.

    ``actions`` must provide ``set_skin_type``, ``add_product`` and ``remove_product``.
    """
    ingredients: list[dict[str, Any]] = list(catalog.get("ingredients", []))
    name_by_id = {item["id"]: item["name"] for item in ingredients}

    # View-only state. Saved data always comes from get_state().
    view: dict[str, Any] = {
        "selected_ingredients": [],  # selection order = ingredient_ids order
        "ingredient_page": 0,
        "product_page": 0,
        "category_filter": _ALL_CATEGORIES,
        "selected_product_id": None,
        "guide": "",
    }

    root_frame = ttk.Frame(parent)
    # Pixel sizes follow the screen DPI so layout and fonts scale together.
    ui_scale = max(1.0, root_frame.winfo_fpixels("1i") / 96.0)

    def px(value: float) -> int:
        return int(round(value * ui_scale))

    ivory = _COLORS["bg_ivory"]
    surface = _COLORS["surface"]

    # The whole tab scrolls only when the window is shorter than the minimum layout.
    page_holder = tk.Frame(root_frame, bg=ivory)
    page_holder.pack(fill="both", expand=True)
    page = _ScrollArea(page_holder, min_height=px(600))
    page.pack(fill="both", expand=True)
    container = page.content
    container.configure(padx=px(18), pady=px(8))
    container.columnconfigure(0, weight=0, minsize=px(380))
    container.columnconfigure(1, weight=1)
    container.rowconfigure(2, weight=1)

    # --- Header (MY SHELF) with gradient and illustration ------------------
    header = tk.Canvas(container, height=px(84), bg=ivory, highlightthickness=0, bd=0)
    header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, px(6)))

    def _draw_header(_event: tk.Event | None = None) -> None:
        header.delete("all")
        width, height = header.winfo_width(), header.winfo_height()
        if width <= 2:
            return
        radius = px(18)
        step = 2
        for x in range(0, width, step):
            # Inset each gradient line near the left/right ends to round the corners.
            edge = min(x, width - 1 - x)
            inset = 0.0
            if edge < radius:
                offset = radius - edge
                inset = radius - math.sqrt(max(radius * radius - offset * offset, 0))
            color = _gradient_color(_HEADER_GRADIENT, x / max(width - 1, 1))
            header.create_rectangle(x, inset, x + step, height - inset, fill=color, outline="", tags="bg")
        # Illustration: three bottles, bubbles and Lumi on the right side.
        bottom = height + px(4)
        bottle_scale = height * 0.78 / 140
        mascot_scale = height * 0.82 / 150
        mascot_x = width - px(70)
        _draw_mascot(header, mascot_x, bottom - px(4), mascot_scale, "art")
        bottle_x = mascot_x - px(88)
        for shape, color in (("dropper", "#9BCFC1"), ("jar", "#EDC4B6"), ("tall", "#A8D9CF")):
            _draw_bottle(header, bottle_x, bottom - px(6), bottle_scale, shape, color, "art")
            bottle_x -= px(56)
        _draw_bubble(header, width - px(24), px(22), px(8), "art")
        _draw_bubble(header, width - px(190), px(14), px(5), "art")
        _draw_bubble(header, width - px(236), px(52), px(10), "art")
        # Text
        header.create_text(px(24), px(12), text="MY SHELF", anchor="nw", fill=_COLORS["primary"],
                           font=(_FONT_FAMILY, 8, "bold"))
        header.create_text(px(24), px(25), text="내 화장대", anchor="nw", fill=_COLORS["primary"],
                           font=(_FONT_FAMILY, 19, "bold"))
        header.create_text(px(24), px(60), text=view["guide"], anchor="nw", fill=_COLORS["text_sub"],
                           font=(_FONT_FAMILY, 10), tags="guide")

    header.bind("<Configure>", _draw_header)

    # --- Banner (status / error messages) ----------------------------------
    banner = _RoundPanel(
        container, fill=_COLORS["banner_bg"], border=_COLORS["banner_border"], radius=px(10), pad=px(2),
    )
    banner.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, px(8)))
    banner_label = tk.Label(
        banner.body, text="", font=(_FONT_FAMILY, 9), anchor="w", justify="left",
        bg=_COLORS["banner_bg"], padx=px(10), pady=px(4),
    )
    banner_label.pack(fill="x")
    banner_label.bind("<Configure>", lambda event: banner_label.configure(wraplength=max(event.width - px(20), 100)))

    def _set_banner(text: str, kind: str = "info") -> None:
        bg, fg, border = {
            "info": (_COLORS["banner_bg"], _COLORS["primary"], _COLORS["banner_border"]),
            "success": (_COLORS["success_bg"], _COLORS["success_fg"], _COLORS["chip_on_border"]),
            "error": (_COLORS["error_bg"], _COLORS["error_fg"], _COLORS["error_border"]),
        }[kind]
        banner.set_colors(fill=bg, border=border)
        banner_label.configure(text=text, bg=bg, fg=fg)

    def _default_banner() -> None:
        _set_banner("피부 타입을 고르고 보유 제품을 등록해 주세요. 변경 사항은 바로 저장됩니다.")

    # --- Shared builders ---------------------------------------------------

    def _card(master: tk.Misc) -> _RoundPanel:
        return _RoundPanel(
            master, fill=surface, border=_COLORS["border"], radius=px(16), pad=px(12), shadow=px(2),
        )

    def _section_label(master: tk.Misc, text: str) -> tk.Label:
        return tk.Label(
            master, text=text, bg=master.cget("bg"), fg=_COLORS["text"],
            font=(_FONT_FAMILY, 12, "bold"), anchor="w",
        )

    def _field_label(master: tk.Misc, text: str) -> tk.Label:
        return tk.Label(
            master, text=text, bg=master.cget("bg"), fg=_COLORS["text_sub"],
            font=(_FONT_FAMILY, 9, "bold"), anchor="w",
        )

    def _entry_field(
        master: tk.Misc, variable: tk.StringVar, trailing: str = "", placeholder: str = "",
    ) -> tuple[_RoundPanel, tk.Entry]:
        field = _RoundPanel(master, fill=_COLORS["field_bg"], border=_COLORS["field_border"], radius=px(9), pad=px(2))
        entry = tk.Entry(
            field.body, textvariable=variable, font=(_FONT_FAMILY, 10), relief="flat", bd=0,
            bg=_COLORS["field_bg"], fg=_COLORS["text"], insertbackground=_COLORS["text"], highlightthickness=0,
        )
        entry.pack(side="left", fill="x", expand=True, padx=(px(8), px(4)), ipady=px(4))
        if trailing:
            tk.Label(
                field.body, text=trailing, bg=_COLORS["field_bg"], fg=_COLORS["muted"], font=(_FONT_FAMILY, 10),
            ).pack(side="right", padx=(0, px(8)))
        # Placeholder is a separate label, so the variable never holds the hint text.
        hint = tk.Label(
            field.body, text=placeholder, bg=_COLORS["field_bg"], fg="#9AA79F", font=(_FONT_FAMILY, 10),
            cursor="xterm",
        )
        hint.bind("<Button-1>", lambda _event: entry.focus_set())

        def _update_hint(*_args: Any) -> None:
            if placeholder and not variable.get() and root_frame.focus_get() is not entry:
                hint.place(x=px(9), rely=0.5, anchor="w")
            else:
                hint.place_forget()

        def _focus(active: bool) -> None:
            field.set_colors(border=_COLORS["primary"] if active else _COLORS["field_border"])
            root_frame.after_idle(_update_hint)

        entry.bind("<FocusIn>", lambda _event: _focus(True))
        entry.bind("<FocusOut>", lambda _event: _focus(False))
        variable.trace_add("write", _update_hint)
        _update_hint()
        return field, entry

    def _chip(master: tk.Misc, text: str, command: Callable[[], None], size: int = 9) -> _RoundButton:
        return _RoundButton(
            master, text, command, kind="chip", size=size, padx=px(11), pady=px(4), pill=True,
        )

    def _make_flow(frame: tk.Frame) -> Callable[..., None]:
        """Lay out ``frame``'s children left to right, wrapping like the design's flex chips.

        Returns ``reflow(force=False)``; it also runs when the frame width changes.
        """
        gap_x, gap_y = px(6), px(6)
        last = {"width": 0}

        def reflow(force: bool = False) -> None:
            width = frame.winfo_width()
            if width <= 1:
                width = px(350)
            if not force and width == last["width"]:
                return
            last["width"] = width
            rows: list[list[tk.Misc]] = []
            current: list[tk.Misc] = []
            x = 0
            for child in frame.winfo_children():
                child_width = child.winfo_reqwidth()
                if current and x + child_width > width:
                    rows.append(current)
                    current, x = [], 0
                current.append(child)
                x += child_width + gap_x
            if current:
                rows.append(current)
            y = 0
            for row in rows:
                row_height = max(child.winfo_reqheight() for child in row)
                x = 0
                for child in row:
                    child.place(x=x, y=y + (row_height - child.winfo_reqheight()) // 2)
                    x += child.winfo_reqwidth() + gap_x
                y += row_height + gap_y
            frame.configure(height=max(y - gap_y, px(24)))

        frame.bind("<Configure>", lambda _event: reflow())
        return reflow

    def _make_pager(master: tk.Misc, on_move: Callable[[int], None]) -> Callable[[int, int], None]:
        """Build a pager once; return ``update(page, total)``."""
        prev_button = _RoundButton(
            master, "‹ 이전", lambda: on_move(-1), kind="alt", size=9, padx=px(10), pady=px(3), radius=px(8),
        )
        next_button = _RoundButton(
            master, "다음 ›", lambda: on_move(1), kind="alt", size=9, padx=px(10), pady=px(3), radius=px(8),
        )
        page_label = tk.Label(master, text="", bg=master.cget("bg"), fg=_COLORS["text_sub"],
                              font=(_FONT_FAMILY, 9, "bold"))
        prev_button.pack(side="left")
        next_button.pack(side="right")
        page_label.pack(side="left", expand=True)

        def update(page: int, total: int) -> None:
            page_label.configure(text=f"{page + 1} / {total} 페이지")
            prev_button.set_enabled(page > 0)
            next_button.set_enabled(page < total - 1)

        return update

    # --- Left column: skin type card + register card -----------------------
    left = tk.Frame(container, bg=ivory)
    left.grid(row=2, column=0, sticky="nsew", padx=(0, px(12)))
    left.columnconfigure(0, weight=1)
    left.rowconfigure(1, weight=1)

    skin_card = _card(left)
    skin_card.grid(row=0, column=0, sticky="ew", pady=(0, px(8)))
    _section_label(skin_card.body, "나의 피부 타입").pack(anchor="w", pady=(0, px(6)))
    skin_row = tk.Frame(skin_card.body, bg=surface, height=px(30))
    skin_row.pack(fill="x")
    skin_buttons: dict[str, _RoundButton] = {}
    for value, label in _SKIN_TYPES:
        skin_buttons[value] = _chip(skin_row, label, lambda v=value: _on_skin_type(v), size=10)
    _make_flow(skin_row)(True)

    form_card = _card(left)
    form_card.grid(row=1, column=0, sticky="nsew")
    form_body = form_card.body
    form_body.columnconfigure(0, weight=1)
    form_body.rowconfigure(1, weight=1)
    _section_label(form_body, "제품 등록").grid(row=0, column=0, sticky="w", pady=(0, px(4)))

    form_scroll = _ScrollArea(form_body)
    form_scroll.grid(row=1, column=0, sticky="nsew")
    form = form_scroll.content
    form.columnconfigure(0, weight=1)

    _field_label(form, "제품명").grid(row=0, column=0, sticky="w", pady=(px(2), 0))
    name_var = tk.StringVar()
    name_field, name_entry = _entry_field(form, name_var, placeholder="제품명을 입력하세요")
    name_field.grid(row=1, column=0, sticky="ew", pady=(px(3), px(8)))

    _field_label(form, "제품 종류").grid(row=2, column=0, sticky="w")
    category_var = tk.StringVar(value=_CATEGORY_PLACEHOLDER)
    category_menu = tk.Menu(
        root_frame, tearoff=0, bg=surface, fg=_COLORS["text"], font=(_FONT_FAMILY, 10),
        activebackground=_COLORS["chip_on_bg"], activeforeground=_COLORS["primary"], bd=0, relief="flat",
    )
    category_button = _RoundButton(
        form, _CATEGORY_PLACEHOLDER, lambda: _open_category_menu(), kind="alt", size=10,
        padx=px(12), pady=px(6), radius=px(9), anchor="w", trailing="▾",
    )
    category_button.grid(row=3, column=0, sticky="ew", pady=(px(3), px(8)))

    def _set_category_label(label: str) -> None:
        category_var.set(label)
        category_button.set_text(label)

    for _value, _label in _CATEGORIES:
        category_menu.add_command(label=_label, command=lambda text=_label: _set_category_label(text))

    def _open_category_menu() -> None:
        x = category_button.winfo_rootx()
        y = category_button.winfo_rooty() + category_button.winfo_height()
        try:
            category_menu.tk_popup(x, y)
        finally:
            category_menu.grab_release()

    ingredient_head = tk.Frame(form, bg=surface)
    ingredient_head.grid(row=4, column=0, sticky="ew")
    _field_label(ingredient_head, "주요 성분 · 복수 선택").pack(side="left")
    selected_count_label = tk.Label(
        ingredient_head, text="", bg=surface, fg=_COLORS["primary"], font=(_FONT_FAMILY, 9, "bold"),
    )
    selected_count_label.pack(side="right")

    search_var = tk.StringVar()
    search_field, search_entry = _entry_field(form, search_var, trailing="⌕", placeholder="성분명 검색 (한글·영문)")
    search_field.grid(row=5, column=0, sticky="ew", pady=(px(3), px(6)))

    ingredient_grid = tk.Frame(form, bg=surface, height=px(30))
    ingredient_grid.grid(row=6, column=0, sticky="ew")
    _flow_ingredient_chips = _make_flow(ingredient_grid)

    ingredient_pager = tk.Frame(form, bg=surface)
    ingredient_pager.grid(row=7, column=0, sticky="ew", pady=(px(6), 0))
    update_ingredient_pager = _make_pager(ingredient_pager, lambda delta: _on_ingredient_page(delta))

    selected_summary_label = tk.Label(
        form, text="", bg=surface, fg=_COLORS["muted"], font=(_FONT_FAMILY, 9), anchor="w", justify="left",
    )
    selected_summary_label.grid(row=8, column=0, sticky="ew", pady=(px(6), px(2)))
    form.bind(
        "<Configure>", lambda event: selected_summary_label.configure(wraplength=max(event.width - px(4), 100)),
        add="+",
    )

    register_button = _RoundButton(
        form_body, "제품 등록", lambda: _on_register(), kind="primary", size=10, padx=px(16), pady=px(8),
        radius=px(10),
    )
    register_button.grid(row=2, column=0, sticky="ew", pady=(px(10), 0))

    # --- Right: shelf card -------------------------------------------------
    shelf_card = _card(container)
    shelf_card.grid(row=2, column=1, sticky="nsew")
    shelf = shelf_card.body
    shelf.columnconfigure(0, weight=1)
    shelf.rowconfigure(2, weight=1)

    shelf_title = _section_label(shelf, "")
    shelf_title.grid(row=0, column=0, sticky="w")

    filter_row = tk.Frame(shelf, bg=surface, height=px(30))
    filter_row.grid(row=1, column=0, sticky="ew", pady=(px(6), px(8)))
    tk.Label(
        filter_row, text="카테고리", bg=surface, fg=_COLORS["text_sub"], font=(_FONT_FAMILY, 9, "bold"),
        padx=px(2),
    )
    filter_buttons: dict[str, _RoundButton] = {}
    for value, label in [(_ALL_CATEGORIES, "전체"), *_CATEGORIES]:
        filter_buttons[value] = _chip(filter_row, label, lambda v=value: _on_filter(v))
    _make_flow(filter_row)(True)

    cards_holder = tk.Frame(shelf, bg=surface)
    cards_holder.grid(row=2, column=0, sticky="nsew")
    cards_holder.columnconfigure(0, weight=1)
    cards_holder.rowconfigure(0, weight=1)

    cards_scroll = _ScrollArea(cards_holder)
    cards_scroll.grid(row=0, column=0, sticky="nsew")
    cards_area = cards_scroll.content
    card_layout: dict[str, Any] = {"cards": [], "columns": 0}

    def _layout_cards(force: bool = False) -> None:
        """Grid the product cards in up to three columns that fit the shelf width."""
        width = cards_area.winfo_width()
        columns = _PRODUCT_COLUMNS if width <= 1 else max(1, min(_PRODUCT_COLUMNS, width // px(190)))
        if not force and columns == card_layout["columns"]:
            return
        card_layout["columns"] = columns
        for column in range(_PRODUCT_COLUMNS):
            used = column < columns
            cards_area.columnconfigure(column, weight=1 if used else 0, uniform="card" if used else "")
        for index, card in enumerate(card_layout["cards"]):
            card.grid(row=index // columns, column=index % columns, sticky="nsew", padx=px(5), pady=px(5))

    # Re-grid after the resize event finishes (grid changes inside <Configure> can unmap widgets).
    cards_area.bind("<Configure>", lambda _event: root_frame.after_idle(_layout_cards), add="+")

    empty_panel = _RoundPanel(
        cards_holder, fill=_COLORS["empty_bg"], border=_COLORS["border_alt"], radius=px(15), pad=px(4),
        dash=(4, 3),
    )
    empty_panel.grid(row=0, column=0, sticky="nsew")
    empty_inner = tk.Frame(empty_panel.body, bg=_COLORS["empty_bg"])
    empty_inner.place(relx=0.5, rely=0.5, anchor="center")
    empty_art = tk.Canvas(empty_inner, width=px(150), height=px(74), bg=_COLORS["empty_bg"], highlightthickness=0)
    empty_art.pack()
    _draw_bottle(empty_art, px(38), px(72), px(60) / 140, "tall", "#A8D9CF", "art")
    _draw_mascot(empty_art, px(100), px(72), px(66) / 150, "art")
    empty_title = tk.Label(
        empty_inner, text="", bg=_COLORS["empty_bg"], fg=_COLORS["text"], font=(_FONT_FAMILY, 12, "bold"),
    )
    empty_title.pack(pady=(px(6), 0))
    empty_subtitle = tk.Label(
        empty_inner, text="", bg=_COLORS["empty_bg"], fg=_COLORS["muted"], font=(_FONT_FAMILY, 9),
    )
    empty_subtitle.pack()

    shelf_footer = tk.Frame(shelf, bg=surface)
    shelf_footer.grid(row=3, column=0, sticky="ew", pady=(px(10), 0))
    shelf_footer.columnconfigure(0, weight=1)
    selection_label = tk.Label(
        shelf_footer, text="", bg=surface, fg=_COLORS["muted"], font=(_FONT_FAMILY, 9), anchor="w",
    )
    selection_label.grid(row=0, column=0, sticky="w")
    delete_button = _RoundButton(
        shelf_footer, "선택 삭제", lambda: _on_delete(), kind="alt", size=10, padx=px(16), pady=px(6),
        radius=px(10),
    )
    delete_button.grid(row=0, column=1, sticky="e")

    product_pager = tk.Frame(shelf, bg=surface)
    product_pager.grid(row=4, column=0, sticky="ew", pady=(px(8), 0))
    update_product_pager = _make_pager(product_pager, lambda delta: _on_product_page(delta))

    tk.Label(
        shelf, text=_FOOTNOTE, bg=surface, fg=_COLORS["muted"], font=(_FONT_FAMILY, 8), anchor="w",
    ).grid(row=5, column=0, sticky="w", pady=(px(6), 0))

    def _on_wheel(event: tk.Event) -> None:
        """Scroll the innermost scrollable area of this tab under the pointer."""
        try:
            widget = root_frame.winfo_containing(event.x_root, event.y_root)
        except (KeyError, tk.TclError):
            return
        while widget is not None and widget is not root_frame:
            if isinstance(widget, _ScrollArea) and widget.scroll_visible:
                widget.scroll_units(int(-event.delta / 120) or (-1 if event.delta > 0 else 1))
                return
            widget = widget.master

    # add="+" keeps any wheel binding other tabs may have registered.
    root_frame.bind_all("<MouseWheel>", _on_wheel, add="+")

    # --- Small helpers ------------------------------------------------------

    def _style_chip(button: _RoundButton, selected: bool) -> None:
        button.set_kind("chip_on" if selected else "chip")

    def _call_action(name: str, *args: Any) -> dict[str, Any] | None:
        """Call a backend action. Return the new state, or None after showing the error."""
        action = actions.get(name)
        if action is None:
            _set_banner(_MSG_ACTION_MISSING, "error")
            return None
        try:
            return action(*args)
        except ValueError as error:
            detail = str(error).strip()
            _set_banner(f"{_MSG_INPUT_INVALID} ({detail})" if detail else _MSG_INPUT_INVALID, "error")
        except OSError:
            _set_banner(_MSG_SAVE_FAILED, "error")
        return None

    def _bind_click(widget: tk.Misc, callback: Callable[[], None], skip: tk.Misc | None = None) -> None:
        if widget is skip:
            return
        widget.bind("<Button-1>", lambda _event: callback())
        for child in widget.winfo_children():
            _bind_click(child, callback, skip)

    # --- Rendering ---------------------------------------------------------

    def _render_header(state: dict[str, Any]) -> None:
        if state.get("skin_type") is None:
            guide = "루미: 먼저 나의 피부 타입을 골라 주세요."
        elif not state.get("products"):
            guide = "루미: 첫 화장품을 등록해 볼까요?"
        else:
            guide = "루미와 함께 화장대를 채워 보세요."
        view["guide"] = guide
        header.itemconfigure("guide", text=guide)

    def _render_skin(state: dict[str, Any]) -> None:
        current = state.get("skin_type")
        for value, button in skin_buttons.items():
            _style_chip(button, value == current)

    def _ingredient_chip_text(ingredient: dict[str, Any], selected: bool) -> str:
        return f"{'☑' if selected else '☐'} {_truncate_text(ingredient['name'], 12)}"

    def _render_ingredients() -> None:
        for child in ingredient_grid.winfo_children():
            child.destroy()
        selected = view["selected_ingredients"]
        if not ingredients:
            tk.Label(
                ingredient_grid, text="등록된 성분 목록이 없습니다.", bg=surface,
                fg=_COLORS["error_fg"], font=(_FONT_FAMILY, 9),
            )
            update_ingredient_pager(0, 1)
        else:
            matches = _filter_ingredients(ingredients, search_var.get())
            page_items, view["ingredient_page"], total = _page_slice(
                matches, view["ingredient_page"], _INGREDIENT_PAGE_SIZE
            )
            if not matches:
                tk.Label(
                    ingredient_grid, text="검색 결과가 없습니다.", bg=surface,
                    fg=_COLORS["muted"], font=(_FONT_FAMILY, 9),
                )
            for ingredient in page_items:
                ingredient_id = ingredient["id"]
                is_selected = ingredient_id in selected
                chip = _chip(
                    ingredient_grid, _ingredient_chip_text(ingredient, is_selected),
                    lambda: None, size=9,
                )
                chip.ingredient_id = ingredient_id  # type: ignore[attr-defined]
                chip._command = lambda c=chip, item=ingredient: _on_toggle_ingredient(c, item)  # noqa: SLF001
                _style_chip(chip, is_selected)
            update_ingredient_pager(view["ingredient_page"], total)
        _flow_ingredient_chips(force=True)
        _render_selection_summary()

    def _render_selection_summary() -> None:
        selected = view["selected_ingredients"]
        selected_count_label.configure(text=f"선택 {len(selected)}개")
        if selected:
            summary = _truncate_text(_ingredient_names(selected, name_by_id), 60)
            selected_summary_label.configure(text=f"선택한 성분: {summary}", fg=_COLORS["text_sub"])
        else:
            selected_summary_label.configure(text="등록된 성분 목록에서 선택하세요.", fg=_COLORS["muted"])
        register_button.set_enabled(bool(ingredients))

    def _render_shelf(state: dict[str, Any]) -> None:
        products = state.get("products", [])
        shelf_title.configure(text=f"보유 제품 · {len(products)}개")
        for value, button in filter_buttons.items():
            _style_chip(button, value == view["category_filter"])

        # Drop a selection that no longer exists (deleted elsewhere or after refresh).
        product_ids = {product["id"] for product in products}
        view["duplicate_ids"] = _duplicate_name_ids(products)
        if view["selected_product_id"] not in product_ids:
            view["selected_product_id"] = None

        for child in cards_area.winfo_children():
            child.destroy()
        card_layout["cards"] = []

        visible = _filter_products(products, view["category_filter"])
        page_items, view["product_page"], total = _page_slice(
            visible, view["product_page"], _PRODUCT_PAGE_SIZE
        )
        if not products:
            _show_empty(_MSG_EMPTY_SHELF, "왼쪽에서 제품을 추가해 주세요.")
        elif not visible:
            label = _CATEGORY_LABELS.get(view["category_filter"], "")
            _show_empty(f"{label} 종류의 제품이 없습니다", "다른 카테고리를 선택해 보세요.")
        else:
            # Both widgets stay gridded in one cell; stacking order picks the visible one.
            cards_scroll.lift()
            card_layout["cards"] = [_render_card(product) for product in page_items]
            _layout_cards(force=True)
            # Scroll after the new cards have their size.
            root_frame.after_idle(cards_scroll.scroll_to_top)
        update_product_pager(view["product_page"], total)

        selected_product = next(
            (product for product in products if product["id"] == view["selected_product_id"]), None
        )
        if selected_product is None:
            selection_label.configure(text="삭제할 제품을 선택하세요.", fg=_COLORS["muted"])
        else:
            selection_label.configure(
                text=f"선택: {_product_labels(products, 24)[selected_product['id']]}", fg=_COLORS["primary"],
            )
        delete_button.set_enabled(selected_product is not None)

    def _show_empty(title: str, subtitle: str) -> None:
        empty_panel.lift()
        empty_title.configure(text=title)
        empty_subtitle.configure(text=subtitle)

    def _render_card(product: dict[str, Any]) -> _RoundPanel:
        selected = product["id"] == view["selected_product_id"]
        bg = _COLORS["card_selected_bg"] if selected else surface
        card = _RoundPanel(
            cards_area, fill=bg, border=_COLORS["primary"] if selected else _COLORS["border"],
            border_width=2 if selected else 1, radius=px(15), pad=px(5),
        )
        card.product_id = product["id"]  # type: ignore[attr-defined]
        card.configure(cursor="hand2")

        category = product.get("category", "other")
        shape, color = _CATEGORY_ART.get(category, _CATEGORY_ART["other"])
        art = tk.Canvas(card.body, height=px(66), bg=bg, highlightthickness=0, bd=0, cursor="hand2")
        art.pack(fill="x")

        def _draw_art(_event: tk.Event | None = None, canvas: tk.Canvas = art) -> None:
            canvas.delete("all")
            width, height = canvas.winfo_width(), canvas.winfo_height()
            if width <= 2:
                return
            _round_rect(canvas, 0, 0, width, height, px(11), fill=_COLORS["art_bg"], outline="")
            canvas.create_oval(width * 0.2, height * 0.35, width * 0.8, height * 1.15,
                               fill=_COLORS["art_glow"], outline="")
            canvas.create_rectangle(0, height - px(4), width, height, fill=_COLORS["art_band"], outline="")
            _draw_bottle(canvas, width / 2, height - px(6), (height - px(8)) / 128, shape, color, "bottle")

        art.bind("<Configure>", _draw_art)

        info_pad = px(8)
        info = tk.Frame(card.body, bg=bg, padx=info_pad, pady=px(5))
        info.pack(fill="both", expand=True)
        top_row = tk.Frame(info, bg=bg)
        top_row.pack(fill="x")
        tk.Label(
            top_row, text=_CATEGORY_LABELS.get(category, category), bg=bg, fg=_COLORS["category_fg"],
            font=(_FONT_FAMILY, 8, "bold"), anchor="w",
        ).pack(side="left")
        detail_label = tk.Label(
            top_row, text="상세 보기 ›", bg=bg, fg=_COLORS["text_sub"], font=(_FONT_FAMILY, 8, "underline"),
            cursor="hand2",
        )
        detail_label.pack(side="right")
        name_label = tk.Label(
            info, text=_truncate_text(product.get("name", ""), 40), bg=bg, fg=_COLORS["text"],
            font=(_FONT_FAMILY, 10, "bold"), anchor="w", justify="left",
        )
        name_label.pack(fill="x")
        id_label = None
        if product["id"] in view.get("duplicate_ids", set()):
            # Same name as another product: show the ID so the two cards differ (DEC-006).
            id_label = tk.Label(
                info, text=f"ID: {product['id']}", bg=bg, fg=_COLORS["muted"], font=(_FONT_FAMILY, 8),
                anchor="w", justify="left",
            )
            id_label.pack(fill="x")
        ingredient_label = tk.Label(
            info, text=_truncate_text(_ingredient_names(product.get("ingredient_ids", []), name_by_id), 48),
            bg=bg, fg=_COLORS["muted"], font=(_FONT_FAMILY, 9), anchor="w", justify="left",
        )
        ingredient_label.pack(fill="x", pady=(px(1), 0))

        def _wrap(event: tk.Event) -> None:
            # The event width includes the frame's own padding on both sides.
            limit = max(event.width - 2 * info_pad - px(2), 60)
            name_label.configure(wraplength=limit)
            ingredient_label.configure(wraplength=limit)
            if id_label is not None:
                id_label.configure(wraplength=limit)

        info.bind("<Configure>", _wrap)
        _bind_click(card, lambda p=product["id"]: _on_select_product(p), skip=detail_label)
        detail_label.bind("<Button-1>", lambda _event, p=product: _open_detail(p))
        return card

    def _render() -> None:
        state = get_state()
        _render_header(state)
        _render_skin(state)
        _render_ingredients()
        _render_shelf(state)

    # --- Event handlers ----------------------------------------------------

    def _on_skin_type(value: str) -> None:
        state = get_state()
        if state.get("skin_type") == value:
            return
        new_state = _call_action("set_skin_type", state, value)
        if new_state is None:
            _render_skin(get_state())  # keep the previous chip on failure
            return
        on_state_saved(new_state)
        _set_banner(f"피부 타입을 {_SKIN_LABELS[value]}(으)로 저장했습니다.", "success")

    def _on_toggle_ingredient(chip: _RoundButton, ingredient: dict[str, Any]) -> None:
        selected = view["selected_ingredients"]
        ingredient_id = ingredient["id"]
        if ingredient_id in selected:
            selected.remove(ingredient_id)
        else:
            selected.append(ingredient_id)
        is_selected = ingredient_id in selected
        chip.set_text(_ingredient_chip_text(ingredient, is_selected))
        _style_chip(chip, is_selected)
        _flow_ingredient_chips(force=True)  # bold text can widen the chip
        _render_selection_summary()

    def _on_ingredient_page(delta: int) -> None:
        view["ingredient_page"] += delta
        _render_ingredients()

    def _on_search(*_args: Any) -> None:
        view["ingredient_page"] = 0
        _render_ingredients()

    def _selected_category() -> str | None:
        label = category_var.get()
        return next((value for value, text in _CATEGORIES if text == label), None)

    def _on_register() -> None:
        name = name_var.get().strip()
        category = _selected_category()
        ingredient_ids = list(view["selected_ingredients"])
        problems = _check_draft(name, category, ingredient_ids)
        if problems:
            _set_banner(" ".join(problems), "error")
            return
        draft = {"name": name, "category": category, "ingredient_ids": ingredient_ids}
        new_state = _call_action("add_product", get_state(), draft, catalog)
        if new_state is None:
            return  # input and the existing list stay as they were
        # Clear the form only after a successful save.
        name_var.set("")
        _set_category_label(_CATEGORY_PLACEHOLDER)
        view["selected_ingredients"] = []
        search_var.set("")
        view["ingredient_page"] = 0
        view["category_filter"] = _ALL_CATEGORIES
        view["product_page"] = (len(new_state.get("products", [])) - 1) // _PRODUCT_PAGE_SIZE
        new_products = new_state.get("products", [])
        added = new_products[-1] if new_products else {"id": "", "name": name}
        added_label = _product_labels(new_products, 24).get(added["id"], _truncate_text(name, 24))
        on_state_saved(new_state)
        _set_banner(f"'{added_label}'을(를) 등록했습니다.", "success")

    def _on_filter(value: str) -> None:
        view["category_filter"] = value
        view["product_page"] = 0
        view["selected_product_id"] = None
        _render_shelf(get_state())

    def _on_product_page(delta: int) -> None:
        view["product_page"] += delta
        _render_shelf(get_state())

    def _on_select_product(product_id: str) -> None:
        view["selected_product_id"] = product_id
        # Re-render after the click finishes: the clicked card is rebuilt.
        root_frame.after_idle(lambda: _render_shelf(get_state()))

    def _on_delete() -> None:
        state = get_state()
        product = next(
            (item for item in state.get("products", []) if item["id"] == view["selected_product_id"]),
            None,
        )
        if product is None:
            return
        products = state.get("products", [])
        confirm_label = _product_labels(products, 30)[product["id"]]
        banner_label = _product_labels(products, 24)[product["id"]]
        confirmed = messagebox.askyesno(
            "제품 삭제",
            f"'{confirm_label}'을(를) 내 화장대에서 삭제할까요?\n"
            "기존 분석 결과는 다시 계산해야 합니다.",
            parent=root_frame,
        )
        if not confirmed:
            return
        new_state = _call_action("remove_product", get_state(), product["id"])
        if new_state is None:
            return
        view["selected_product_id"] = None
        on_state_saved(new_state)
        _set_banner(f"'{banner_label}'을(를) 삭제했습니다.", "success")

    def _open_detail(product: dict[str, Any]) -> None:
        dialog = tk.Toplevel(root_frame)
        dialog.title("제품 상세")
        dialog.configure(bg=surface, padx=px(22), pady=px(18))
        dialog.transient(root_frame.winfo_toplevel())
        dialog.resizable(False, False)
        rows = [
            ("제품명", product.get("name", "")),
            ("제품 ID", product.get("id", "")),
            ("제품 종류", _CATEGORY_LABELS.get(product.get("category"), product.get("category", ""))),
            ("주요 성분", _ingredient_names(product.get("ingredient_ids", []), name_by_id)),
        ]
        for row, (label, value) in enumerate(rows):
            tk.Label(
                dialog, text=label, bg=surface, fg=_COLORS["muted"], font=(_FONT_FAMILY, 9, "bold"),
            ).grid(row=row, column=0, sticky="nw", padx=(0, px(14)), pady=px(4))
            tk.Label(
                dialog, text=value, bg=surface, fg=_COLORS["text"], font=(_FONT_FAMILY, 10),
                wraplength=px(320), justify="left", anchor="w",
            ).grid(row=row, column=1, sticky="w", pady=px(4))
        _RoundButton(
            dialog, "닫기", dialog.destroy, kind="primary", size=9, padx=px(16), pady=px(5), radius=px(9),
        ).grid(row=len(rows), column=0, columnspan=2, sticky="e", pady=(px(12), 0))
        dialog.bind("<Escape>", lambda _event: dialog.destroy())
        dialog.grab_set()

    search_var.trace_add("write", _on_search)
    name_entry.bind("<Return>", lambda _event: _on_register())

    def refresh() -> None:
        """Show the latest saved state. Unsaved form input is kept."""
        _default_banner()
        _render()

    refresh()
    return root_frame, refresh
