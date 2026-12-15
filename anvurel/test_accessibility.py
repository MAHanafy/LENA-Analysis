"""Keyboard use and colour contrast."""

import tkinter as tk
from tkinter import ttk
from unittest.mock import patch

import app
import home_ui
import theme
from test_automation import Fixture


def contrast(a, b):
    def luminance(colour):
        channels = [int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        channels = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]

    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


class Base(Fixture):
    """A real, mapped window that is fully transparent: Tk delivers keys and focus only to widgets on screen."""

    def setUp(self):
        super().setUp()
        self.sound_patch = patch('winsound.PlaySound')
        self.sound_patch.start()
        self.window = tk.Tk()
        self.window.attributes('-alpha', 0.0)
        self.application = app.Application(self.window)
        self.window.update()

    def tearDown(self):
        try:
            self.application.dirty = False
            self.application.close()
        finally:
            try:
                self.window.destroy()
            except tk.TclError:
                pass
            self.sound_patch.stop()
            super().tearDown()


class ContrastTests(Base):
    def test_text_and_control_edges_meet_wcag_aa(self):
        for text in (theme.INK, theme.MUTED, theme.ACCENT, theme.ERROR):
            for ground in (theme.GROUND, theme.SURFACE):
                self.assertGreaterEqual(contrast(text, ground), 4.5, (text, ground))
        self.assertGreaterEqual(contrast(theme.SURFACE, theme.ACCENT), 4.5)
        for ground in (theme.GROUND, theme.SURFACE):
            self.assertGreaterEqual(contrast(theme.FIELD_LINE, ground), 3.0)

    def test_focused_read_only_list_keeps_its_value_visible(self):
        style = ttk.Style(self.window)
        shown = style.lookup('TCombobox', 'foreground', ['readonly', 'focus'])
        self.assertEqual(shown.lower(), theme.INK)
        self.assertEqual(style.lookup('TEntry', 'bordercolor', ['focus']).lower(), theme.ACCENT)


class KeyboardTests(Base):
    def buttons(self, parent, cls):
        found = []
        for child in parent.winfo_children():
            if child.winfo_class() == cls:
                found.append(child)
            found.extend(self.buttons(child, cls))
        return found

    # Key presses are tested through their handlers: Tk sends a generated key to whichever widget
    # has the system focus, which a test runner cannot rely on.
    def test_enter_presses_the_focused_button_but_ctrl_enter_does_not(self):
        pressed = []
        button = ttk.Button(self.application.home_tab, text='Try', command=lambda: pressed.append(1))
        button.pack()
        self.window.update()
        self.assertEqual(theme._press(theme._Key(button)), 'break')
        self.assertEqual(pressed, [1])
        self.assertIsNone(theme._press(theme._Key(button, state=0x4)))
        button.state(['disabled'])
        theme._press(theme._Key(button))
        self.assertEqual(pressed, [1])
        self.assertIn('_press', self.window.bind_class('TButton', '<Return>'))

    def test_arrow_keys_move_between_choices_without_choosing(self):
        choices = sorted(self.buttons(self.application.home_tab, 'Radiobutton'), key=lambda b: b.winfo_rootx())
        self.assertGreaterEqual(len(choices), 3)
        before = self.application.role.get()
        choices[0].move(1)
        self.window.update()
        self.assertEqual(str(self.window.focus_lastfor()), str(choices[1]))
        self.assertEqual(self.application.role.get(), before)
        choices[0].move(-1)
        self.window.update()
        self.assertEqual(str(self.window.focus_lastfor()), str(choices[-1]))
        for key in ('<Left>', '<Right>', '<Up>', '<Down>', '<Return>'):
            self.assertTrue(choices[0].bind(key), key)

    def test_opening_a_tab_from_the_start_page_focuses_its_first_control(self):
        self.application.open_tab(self.application.prepare_tab)
        self.window.update()
        self.window.after(150)
        self.window.update()
        focused = str(self.window.focus_lastfor())
        self.assertTrue(focused.startswith(str(self.application.prepare_tab) + '.'), focused)

    def test_start_page_focuses_its_first_button_and_tabs_traverse(self):
        theme.focus_first(self.application.home_tab)
        self.window.update()
        focused = self.window.focus_lastfor()
        self.assertEqual(focused.winfo_class(), 'TButton', focused)
        self.assertEqual(focused.cget('text'), 'Prepare a recording')
        self.assertIn('<Control-Key-Tab>', self.window.bind())
        self.assertIn('Ctrl+Tab / Ctrl+Shift+Tab', [key for key, _ in home_ui.SHORTCUTS])

    def test_list_gets_a_current_row_on_focus(self):
        tree = ttk.Treeview(self.application.home_tab)
        for n in range(3):
            tree.insert('', 'end', text=str(n))
        tree.pack()
        self.window.update()
        tree.event_generate('<FocusIn>')
        self.assertEqual(tree.focus(), tree.get_children()[0])
        self.assertEqual(tree.selection(), ())


if __name__ == '__main__':
    import unittest

    unittest.main()
