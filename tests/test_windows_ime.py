import ctypes
import unittest
from unittest.mock import Mock, patch

from src.frontend import windows_ime


class CompositionFontTest(unittest.TestCase):
    def setUp(self):
        self.entry = Mock()
        self.entry.focus_get.return_value = self.entry
        self.entry.cget.return_value = "Test font"
        self.entry.winfo_fpixels.return_value = 14.7
        self.original = windows_ime._LogFont()
        self.original.face = "System"
        self.original.height = 20
        self.get_context = Mock(return_value=22)
        self.release = Mock()

        def get_font(_context, target):
            ctypes.memmove(target, ctypes.byref(self.original), ctypes.sizeof(self.original))
            return True

        self.get_font = Mock(side_effect=get_font)
        self.set_font = Mock(return_value=True)
        self.api = Mock(return_value=(Mock(return_value=11), self.get_context,
                                      self.release, self.get_font, self.set_font))
        self.ft = Mock()
        self.ft.cget.return_value = 11
        self.ft.actual.side_effect = {"family": "Test font", "weight": "normal", "slant": "roman"}.get
        self.enterContext(patch.object(windows_ime, "_win32", self.api))
        self.enterContext(patch.object(windows_ime.font, "Font", return_value=self.ft))
        windows_ime.sync_composition_font(self.entry)
        self.callbacks = {call.args[0]: call.args[1] for call in self.entry.bind.call_args_list}

    def focus(self):
        self.callbacks["<FocusIn>"](None)
        self.entry.after_idle.call_args.args[0]()

    def test_actual_font_is_applied_and_restored_once(self):
        self.focus()
        applied = self.set_font.call_args.args[1]._obj
        self.assertEqual((applied.face, applied.height), ("Test font", -15))
        self.callbacks["<FocusOut>"](None)
        self.callbacks["<Destroy>"](None)
        restored = self.set_font.call_args.args[1]._obj
        self.assertEqual((restored.face, restored.height), ("System", 20))
        self.assertEqual(self.set_font.call_count, 2)
        self.assertEqual(self.release.call_count, 2)

    def test_failed_api_leaves_nothing_to_restore(self):
        self.set_font.side_effect = OSError("IME unavailable")
        self.focus()
        self.callbacks["<FocusOut>"](None)
        self.release.assert_called_once_with(11, 22)
        self.set_font.assert_called_once()

    def test_stale_focus_and_non_windows_do_not_touch_context(self):
        self.entry.focus_get.return_value = None
        self.focus()
        self.get_context.assert_not_called()
        entry = Mock()
        self.api.return_value = None
        windows_ime.sync_composition_font(entry)
        entry.bind.assert_not_called()
