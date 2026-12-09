"""Shared Tk presentation helpers. Input widgets keep their native bindings."""

import math
import tkinter as tk
from tkinter import ttk
from typing import Any

from .windows_ime import sync_composition_font

IVORY = "#FAF7F0"
MINT = "#DBEEE7"
PEACH = "#F8E8DD"
INK = "#234943"
MUTED = "#576F67"
SURFACE = "#FFFDF9"
BORDER = "#C8D9D0"
FONT = "Malgun Gothic"

_SEARCH_NAMES = {"glycolic-acid": ("글리콜산", "글라이콜산")}


def filter_ingredients(ingredients, query):
    needle = query.strip().casefold()
    if not needle:
        return list(ingredients)
    result = []
    for item in ingredients:
        identifier = item.get("id", "")
        terms = (item.get("name", ""), identifier, *item.get("aliases", ()),
                 *_SEARCH_NAMES.get(identifier, ()))
        if any(needle in str(term).casefold() for term in terms):
            result.append(item)
    return result


def configure_theme(root):
    style = ttk.Style(root)
    if "clam" in style.theme_names():
        style.theme_use("clam")
    style.configure("App.TNotebook", background=IVORY, borderwidth=0, padding=0, tabmargins=0)
    style.layout("App.TNotebook.Tab", [("null", {"sticky": "nswe"})])
    style.configure("Lab.Vertical.TScrollbar", background=MINT, troughcolor=IVORY,
                    arrowcolor=INK, bordercolor=BORDER, lightcolor=MINT, darkcolor=MINT)
    style.configure("Lab.TCombobox", padding=(9, 6), bordercolor=BORDER,
                    lightcolor=SURFACE, darkcolor=SURFACE, arrowcolor=INK)
    style.map("Lab.TCombobox", fieldbackground=[("readonly", SURFACE)],
              foreground=[("readonly", INK)], bordercolor=[("focus", INK)])


def bottle_still_life(parent, background=MINT, width=142, height=78):
    canvas = tk.Canvas(parent, width=width, height=height, bg=background,
                       highlightthickness=0, borderwidth=0)
    canvas.create_oval(width * .10, height * .16, width * .89, height * 1.08,
                       fill="#EEF6ED", outline="")
    for position, shape, color, size in (
        (.28, "tall", "#A7D8C5", .48),
        (.76, "jar", "#EFBFA9", .48),
        (.53, "dropper", "#77B3A2", .59),
    ):
        _draw_bottle(canvas, width * position, height - 6, height * size / 78, shape, color, "bottle")
    return canvas


def input_field(parent, variable):
    frame = tk.Frame(parent, bg=SURFACE, bd=0, highlightthickness=1,
                     highlightbackground=BORDER, highlightcolor=INK)
    frame.columnconfigure(0, weight=1)
    entry = tk.Entry(frame, textvariable=variable, font=(FONT, 11),
                     bg=SURFACE, fg=INK, insertbackground=INK, relief="flat", bd=0,
                     highlightthickness=0, selectbackground=MINT, selectforeground=INK)
    entry.grid(row=0, column=0, sticky="ew", padx=9, ipady=5)
    entry.bind("<FocusIn>", lambda _: frame.configure(highlightbackground=INK), add="+")
    entry.bind("<FocusOut>", lambda _: frame.configure(highlightbackground=BORDER), add="+")
    sync_composition_font(entry)
    return frame, entry


def center_dialog(dialog, owner, size=None):
    owner = owner.winfo_toplevel()
    dialog.transient(owner)
    dialog.update_idletasks()
    width, height = size or (dialog.winfo_reqwidth(), dialog.winfo_reqheight())
    screen_width, screen_height = owner.winfo_screenwidth(), owner.winfo_screenheight()
    width = min(width, max(1, screen_width - 48))
    height = min(height, max(1, screen_height - 96))
    x = owner.winfo_rootx() + (owner.winfo_width() - width) // 2
    y = owner.winfo_rooty() + (owner.winfo_height() - height) // 2
    x = max(0, min(x, screen_width - width))
    y = max(0, min(y, screen_height - height - 48))
    dialog.geometry(f"{width}x{height}+{x}+{y}")
    dialog.bind("<Escape>", lambda _: dialog.destroy(), add="+")


def wrap_to_width(label, inset=16):
    label.bind("<Configure>", lambda event: label.configure(
        wraplength=max(40, event.width - inset)
    ), add="+")
    return label


def scrollable_list(parent, background, height=145):
    panel = tk.Frame(parent, bg=background)
    canvas = tk.Canvas(panel, height=height, width=1, bg=background,
                       highlightthickness=0, takefocus=True)
    scrollbar = ttk.Scrollbar(panel, orient="vertical", command=canvas.yview,
                              style="Lab.Vertical.TScrollbar")
    canvas.configure(yscrollcommand=scrollbar.set)
    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y", padx=(4, 0))
    body = tk.Frame(canvas, bg=background)
    window = canvas.create_window(0, 0, window=body, anchor="nw")
    canvas.bind("<Configure>", lambda event: canvas.itemconfigure(window, width=event.width))
    body.bind("<Configure>", lambda _: canvas.configure(scrollregion=canvas.bbox("all")))
    canvas.bind("<Up>", lambda _: canvas.yview_scroll(-1, "units"))
    canvas.bind("<Down>", lambda _: canvas.yview_scroll(1, "units"))

    def wheel(widget):
        widget.bind("<MouseWheel>", lambda event: canvas.yview_scroll(
            -1 if event.delta > 0 else 1, "units"), add="+")
        for child in widget.winfo_children():
            wheel(child)

    # Register after the caller populates the list, without a global wheel binding.
    panel.after_idle(lambda: wheel(canvas))
    return panel, body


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


def _round_rect(canvas: tk.Canvas, x1: float, y1: float, x2: float, y2: float, radius: float, **options: Any) -> int:
    return canvas.create_polygon(_rounded_points(x1, y1, x2, y2, radius), **options)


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
