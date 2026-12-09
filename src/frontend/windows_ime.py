"""Match the Windows IME composition font without taking over text input."""

import ctypes
import sys
import tkinter as tk
from ctypes import wintypes
from functools import lru_cache
from tkinter import font


class _LogFont(ctypes.Structure):
    _fields_ = [
        ("height", wintypes.LONG), ("width", wintypes.LONG),
        ("escapement", wintypes.LONG), ("orientation", wintypes.LONG),
        ("weight", wintypes.LONG), ("italic", wintypes.BYTE),
        ("underline", wintypes.BYTE), ("strikeout", wintypes.BYTE),
        ("charset", wintypes.BYTE), ("out_precision", wintypes.BYTE),
        ("clip_precision", wintypes.BYTE), ("quality", wintypes.BYTE),
        ("pitch_and_family", wintypes.BYTE), ("face", wintypes.WCHAR * 32),
    ]


@lru_cache(maxsize=1)
def _win32():
    if sys.platform != "win32":
        return None

    def bind(dll, name, result, *parameters):
        function = getattr(dll, name)
        function.restype = result
        function.argtypes = parameters
        return function

    try:
        user, imm = ctypes.windll.user32, ctypes.windll.imm32
        hwnd, handle, boolean = wintypes.HWND, wintypes.HANDLE, wintypes.BOOL
        logfont = ctypes.POINTER(_LogFont)
        return (
            bind(user, "GetFocus", hwnd),
            bind(imm, "ImmGetContext", handle, hwnd),
            bind(imm, "ImmReleaseContext", boolean, hwnd, handle),
            bind(imm, "ImmGetCompositionFontW", boolean, handle, logfont),
            bind(imm, "ImmSetCompositionFontW", boolean, handle, logfont),
        )
    except (AttributeError, OSError):
        return None


def sync_composition_font(entry):
    api = _win32()
    if api is None:
        return
    get_focus, get_context, release_context, get_font, set_font = api
    saved = None

    def apply():
        nonlocal saved
        try:
            if saved is not None or entry.focus_get() is not entry:
                return
            window = get_focus()
            if not window:
                return
            actual_font = font.Font(root=entry, font=entry.cget("font"))
            family = actual_font.actual("family")
            size = actual_font.cget("size")
            pixels = abs(size) if size < 0 else entry.winfo_fpixels(f"{size}p")
            context = get_context(window)
            if not context:
                return
            try:
                original = _LogFont()
                if not get_font(context, ctypes.byref(original)):
                    return
                matched = _LogFont.from_buffer_copy(original)
                matched.face = family[:31]
                matched.height = -max(1, round(pixels))
                matched.weight = 700 if actual_font.actual("weight") == "bold" else 400
                matched.italic = actual_font.actual("slant") == "italic"
                if set_font(context, ctypes.byref(matched)):
                    saved = window, context, original
            finally:
                release_context(window, context)
        except (tk.TclError, OSError, ctypes.ArgumentError, ValueError):
            # IME support is optional. Native key handling stays with Tk.
            return

    def restore(_event):
        nonlocal saved
        if saved is None:
            return
        window, original_context, original = saved
        saved = None
        try:
            context = get_context(window)
            if context:
                try:
                    if context == original_context:
                        set_font(context, ctypes.byref(original))
                finally:
                    release_context(window, context)
        except (OSError, ctypes.ArgumentError, ValueError):
            return

    def on_focus(_event):
        # Tk updates native focus first. Wait for that before choosing the HWND.
        entry.after_idle(apply)

    entry.bind("<FocusIn>", on_focus, add="+")
    entry.bind("<FocusOut>", restore, add="+")
    entry.bind("<Destroy>", restore, add="+")
