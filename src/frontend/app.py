"""SkinMatch main window (FE1, Issue #7).

Run from the repository root: ``python -m src.frontend.app``

The app loads the catalog and the saved user state once, registers the three
tabs on one Notebook and keeps the single latest ``UserState``. Tabs read it
with ``get_state()`` and report a successful save with ``on_state_saved()``;
the app then replaces the state and calls every tab's ``refresh()``.
Switching tabs never saves, analyses or refreshes anything.
"""

from __future__ import annotations

import copy
import functools
import tkinter as tk
from dataclasses import dataclass
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Any, Callable

from src.backend.analysis import analyze_products
from src.backend.catalog import load_catalog
from src.backend.routine import build_routine
from src.backend.simulation import simulate_purchase
from src.backend.storage import add_product, load_user_state, remove_product, set_skin_type
from src.frontend.analysis_tab import create_analysis_tab
from src.frontend.purchase_tab import create_purchase_tab
from src.frontend.presentation import FONT, INK, IVORY, MINT, configure_theme
from src.frontend.vanity_tab import create_vanity_tab

_TITLE = "SkinMatch"
_DEFAULT_SIZE = "1366x768"
_MIN_SIZE = (1024, 680)
_FONT_FAMILY = "Malgun Gothic"
_COLORS = {
    "bg_ivory": "#FAF8F3",
    "primary": "#254D46",
    "primary_hover": "#1C3D37",
    "text": "#25413B",
    "muted": "#617169",
    "error_bg": "#FBE8E5",
    "error_fg": "#A63838",
    "surface": "#FFFFFF",
}

# Shown to the user; paths are relative to the repository root on purpose.
_MSG_CATALOG = (
    "성분 데이터를 불러오지 못했습니다.\n"
    "data/content 폴더의 ingredients.json과 rules.json을 확인한 뒤 다시 시도해 주세요."
)
_MSG_STATE_CORRUPT = (
    "저장 파일(data/save/my_products.json)이 손상되어 불러오지 못했습니다.\n"
    "파일은 그대로 보존했습니다. 파일을 지우거나 고치기 전에 담당자에게 확인해 주세요."
)
_MSG_STATE_READ = (
    "저장 파일(data/save/my_products.json)을 읽지 못했습니다.\n"
    "파일 권한이나 다른 프로그램의 사용 여부를 확인한 뒤 다시 시도해 주세요."
)

TAB_LABELS = ("내 화장대", "분석 결과", "구매 시뮬레이션")


# ---------------------------------------------------------------------------
# Startup loading and shared state (no tkinter, covered by tests/test_app.py)
# ---------------------------------------------------------------------------


@dataclass
class StartupResult:
    """Outcome of loading the catalog and the user state at startup.

    ``error_kind`` is ``None`` on success, otherwise ``"catalog"``,
    ``"state_corrupt"`` or ``"state_read"``.
    """

    catalog: dict[str, Any] | None = None
    state: dict[str, Any] | None = None
    error_kind: str | None = None
    message: str = ""
    detail: str = ""

    @property
    def ok(self) -> bool:
        return self.error_kind is None


def load_startup(
    catalog_loader: Callable[[], dict[str, Any]] = load_catalog,
    state_loader: Callable[..., dict[str, Any]] = load_user_state,
    save_path: str | Path | None = None,
) -> StartupResult:
    """Load the catalog first, then the user state; never modifies files.

    A missing save file is a normal first run (the loader returns an empty state).
    A damaged save file is reported and left untouched so nothing overwrites it.
    """
    try:
        catalog = catalog_loader()
    except (OSError, ValueError) as error:
        return StartupResult(error_kind="catalog", message=_MSG_CATALOG, detail=str(error))
    try:
        state = state_loader(save_path)
    except ValueError as error:
        return StartupResult(error_kind="state_corrupt", message=_MSG_STATE_CORRUPT, detail=str(error))
    except OSError as error:
        return StartupResult(error_kind="state_read", message=_MSG_STATE_READ, detail=str(error))
    return StartupResult(catalog=catalog, state=state)


class AppState:
    """Holds the single latest ``UserState`` shared by every tab."""

    def __init__(
        self,
        state: dict[str, Any],
        on_refresh_error: Callable[[list[BaseException]], None] | None = None,
    ) -> None:
        self._state = copy.deepcopy(state)
        self._refreshers: list[Callable[[], None]] = []
        self._on_refresh_error = on_refresh_error

    def get_state(self) -> dict[str, Any]:
        """Return a copy, so no tab can change the shared state by accident."""
        return copy.deepcopy(self._state)

    def register(self, refresh: Callable[[], None]) -> None:
        self._refreshers.append(refresh)

    def on_state_saved(self, new_state: dict[str, Any]) -> None:
        """Replace the state after a successful save and refresh every tab once.

        A failing ``refresh`` does not stop the other tabs from refreshing.
        """
        self._state = copy.deepcopy(new_state)
        errors: list[BaseException] = []
        for refresh in list(self._refreshers):
            try:
                refresh()
            except Exception as error:  # noqa: BLE001 - keep refreshing the other tabs
                errors.append(error)
        if errors and self._on_refresh_error is not None:
            self._on_refresh_error(errors)


def build_actions(save_path: str | Path | None = None) -> dict[str, dict[str, Callable[..., Any]]]:
    """Return the real backend functions for each tab (``actions`` contract in DATA_FORMAT.md)."""

    def saving(function: Callable[..., Any]) -> Callable[..., Any]:
        return function if save_path is None else functools.partial(function, save_path=save_path)

    return {
        "vanity": {
            "set_skin_type": saving(set_skin_type),
            "add_product": saving(add_product),
            "remove_product": saving(remove_product),
        },
        "analysis": {
            "analyze_products": analyze_products,
            "build_routine": build_routine,
        },
        "purchase": {
            "simulate_purchase": simulate_purchase,
            "add_product": saving(add_product),
        },
    }


# ---------------------------------------------------------------------------
# Main window
# ---------------------------------------------------------------------------


class SkinMatchApp:
    """Creates the window content: the three tabs, or an error screen if loading failed."""

    def __init__(
        self,
        root: tk.Tk,
        save_path: str | Path | None = None,
        catalog_loader: Callable[[], dict[str, Any]] = load_catalog,
        state_loader: Callable[..., dict[str, Any]] = load_user_state,
    ) -> None:
        self.root = root
        self.save_path = save_path
        self.catalog_loader = catalog_loader
        self.state_loader = state_loader
        self.notebook: ttk.Notebook | None = None
        self.app_state: AppState | None = None
        self.startup: StartupResult | None = None

        root.title(_TITLE)
        root.geometry(_DEFAULT_SIZE)
        root.minsize(*_MIN_SIZE)
        root.configure(bg=_COLORS["bg_ivory"])
        configure_theme(root)
        self.start()

    def start(self) -> None:
        """Load data and show the tabs, or the error screen. Also used by [다시 시도]."""
        for child in self.root.winfo_children():
            child.destroy()
        self.notebook = None
        self.app_state = None
        self.startup = load_startup(self.catalog_loader, self.state_loader, self.save_path)
        if self.startup.ok:
            self._build_tabs(self.startup.catalog or {}, self.startup.state or {})
        else:
            self._build_error_screen(self.startup)

    def _build_tabs(self, catalog: dict[str, Any], state: dict[str, Any]) -> None:
        self.app_state = AppState(state, on_refresh_error=self._show_refresh_error)
        navigation = tk.Frame(self.root, bg=INK, padx=22, pady=7)
        navigation.pack(fill="x")
        tk.Label(navigation, text="SkinMatch", bg=INK, fg=IVORY,
                 font=(FONT, 16, "bold")).pack(side="left")
        tk.Label(navigation, text="Personal Beauty Lab", bg=INK, fg=MINT,
                 font=(FONT, 10)).pack(side="left", padx=(10, 22))
        notebook = ttk.Notebook(self.root, style="App.TNotebook")
        notebook.pack(fill="both", expand=True)
        actions = build_actions(self.save_path)
        creators = (
            (create_vanity_tab, actions["vanity"]),
            (create_analysis_tab, actions["analysis"]),
            (create_purchase_tab, actions["purchase"]),
        )
        for (create_tab, tab_actions), label in zip(creators, TAB_LABELS):
            frame, refresh = create_tab(
                notebook, self.app_state.get_state, self.app_state.on_state_saved, catalog, tab_actions,
            )
            notebook.add(frame, text=label)
            self.app_state.register(refresh)
        buttons = []
        for index, label in enumerate(TAB_LABELS):
            button = tk.Button(
                navigation, text=label, command=lambda i=index: notebook.select(i),
                bg=INK, fg=IVORY, activebackground=MINT, activeforeground=INK,
                highlightbackground=INK, highlightcolor=IVORY, highlightthickness=1,
                font=(FONT, 10, "bold"), padx=11, pady=4, bd=0, relief="flat", cursor="hand2",
            )
            button.pack(side="left", padx=3)
            button.bind("<Return>", lambda _, target=button: target.invoke())
            buttons.append(button)

        def mark_active(_event=None):
            selected = notebook.index("current")
            for index, button in enumerate(buttons):
                active = index == selected
                button.configure(bg=MINT if active else INK, fg=INK if active else IVORY)

        notebook.bind("<<NotebookTabChanged>>", mark_active, add="+")
        notebook.select(0)
        mark_active()
        self.notebook = notebook

    def _build_error_screen(self, result: StartupResult) -> None:
        screen = tk.Frame(self.root, bg=_COLORS["bg_ivory"])
        screen.pack(fill="both", expand=True)
        box = tk.Frame(screen, bg=_COLORS["surface"], padx=36, pady=30,
                       highlightthickness=1, highlightbackground="#EBC4BE")
        box.place(relx=0.5, rely=0.45, anchor="center")
        tk.Label(
            box, text="데이터를 불러오지 못했습니다", bg=_COLORS["surface"], fg=_COLORS["error_fg"],
            font=(_FONT_FAMILY, 15, "bold"),
        ).pack(anchor="w")
        tk.Label(
            box, text=result.message, bg=_COLORS["surface"], fg=_COLORS["text"], font=(_FONT_FAMILY, 10),
            justify="left", wraplength=560,
        ).pack(anchor="w", pady=(10, 4))
        tk.Label(
            box, text="오류가 해결될 때까지 저장·분석·구매 기능은 사용할 수 없습니다.",
            bg=_COLORS["surface"], fg=_COLORS["muted"], font=(_FONT_FAMILY, 9),
        ).pack(anchor="w", pady=(8, 14))
        tk.Button(
            box, text="다시 시도", command=self.start, relief="flat", bd=0, padx=18, pady=7, cursor="hand2",
            font=(_FONT_FAMILY, 10, "bold"), bg=_COLORS["primary"], fg=_COLORS["surface"],
            activebackground=_COLORS["primary_hover"], activeforeground=_COLORS["surface"],
        ).pack(anchor="e")

    def _show_refresh_error(self, _errors: list[BaseException]) -> None:
        messagebox.showwarning(
            "화면 갱신 오류",
            "저장은 완료됐지만 일부 화면을 갱신하지 못했습니다. 앱을 재실행해 주세요.",
            parent=self.root,
        )


def main() -> None:
    root = tk.Tk()
    SkinMatchApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
