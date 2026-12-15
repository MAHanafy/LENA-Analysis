"""Start page, role-based tabs, menus and help windows."""

import json
import tkinter as tk
from unittest.mock import patch

import app
import home_ui
from test_automation import Fixture


class HomeTests(Fixture):
    def setUp(self):
        super().setUp()
        self.sound_patch = patch('winsound.PlaySound')
        self.sound_patch.start()
        self.window = tk.Tk()
        self.window.withdraw()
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

    def shown(self):
        return [
            self.application.tabs.tab(tab, 'text')
            for tab in self.application.tabs.tabs()
            if self.application.tabs.tab(tab, 'state') != 'hidden'
        ]

    def test_opens_on_start_page_with_three_paths(self):
        a = self.application
        self.assertEqual(a.current_page(), str(a.home_tab))
        self.assertEqual(self.shown(), ['Start', 'Prepare', 'Review', 'Stage 1 coding', 'Supervisor'])
        self.assertIn('Prepare a recording', a.home_buttons)
        self.assertIn('Start coding', a.home_buttons)
        a.home_buttons['Start coding'].invoke()
        self.assertEqual(a.current_page(), str(a.coding_tab))
        a.home_buttons['Compare reviewers'].invoke()
        self.assertEqual(a.tabs.select(), str(a.supervisor_section))
        self.assertEqual(a.current_page(), str(a.compare_tab))
        self.assertEqual(a.screen_title(), 'Supervisor > Compare reviewers')

    def test_role_hides_tabs_saves_and_opening_a_hidden_tab_restores_all(self):
        a = self.application
        a.role.set('coder')
        self.assertEqual(self.shown(), ['Start', 'Stage 1 coding'])
        saved = json.loads(app.settings_path().read_text(encoding='utf-8'))
        self.assertEqual(saved['role'], 'coder')
        self.assertEqual(app.load_settings()['role'], 'coder')
        a.open_tab(a.compare_tab)
        self.assertEqual(a.role.get(), 'all')
        self.assertEqual(len(self.shown()), 5)
        self.assertEqual(a.current_page(), str(a.compare_tab))

    def test_saved_role_applies_on_start(self):
        self.application.role.set('pilot')
        self.application.close()
        self.window = tk.Tk()
        self.window.withdraw()
        self.application = app.Application(self.window)
        self.assertEqual(self.shown(), ['Start', 'Prepare', 'Review'])

    def test_help_windows_open(self):
        a = self.application
        texts = []
        for show in (a.show_shortcuts, a.show_about):
            window = show()
            box = [w for w in window.winfo_children()[0].winfo_children() if isinstance(w, tk.Text)][0]
            texts.append(box.get('1.0', 'end'))
            self.assertTrue(texts[-1].strip())
            window.destroy()
        self.assertIn('Help for the screen you are on', texts[0])
        self.assertIn('formerly ANVUREL', texts[1])
        labels = [a.menu.entrycget(i, 'label') for i in range(a.menu.index('end') + 1)]
        self.assertEqual(labels, ['File', 'View', 'Help'])
        helpmenu = a.menu.nametowidget(a.menu.entrycget(2, 'menu'))
        items = [
            helpmenu.entrycget(i, 'label') for i in range(helpmenu.index('end') + 1) if helpmenu.type(i) == 'command'
        ]
        self.assertEqual(items[0], 'Help for this screen')
        self.assertIn('Report a problem…', items)

    def test_typed_wav_path_fills_its_and_shows_group(self):
        a = self.application
        folder = self.root / 'data' / 'NH' / 'F01'
        folder.mkdir(parents=True)
        wav, its = folder / 'r1.wav', folder / 'r1.its'
        wav.write_bytes(b'')
        its.write_text('<ITS/>', encoding='utf-8')
        a.vars['source'].set(str(wav))
        self.assertEqual(a.vars['its'].get(), str(its))
        self.assertIn('Detected: NH', a.group_hint.get())
        other = self.root / 'mine.its'
        other.write_text('<ITS/>', encoding='utf-8')
        a.vars['its'].set(str(other))
        a.vars['source'].set(str(folder / 'r2.wav'))
        self.assertEqual(a.vars['its'].get(), str(other), 'a chosen ITS is kept')
        a.vars['group'].set('HA')
        self.assertEqual(a.group_hint.get(), '')


class RoleTests(Fixture):
    def test_visible_tabs_keep_notebook_order(self):
        self.assertEqual(home_ui.visible_tabs('coder'), ['coding_tab'])
        self.assertEqual(home_ui.visible_tabs('unknown'), list(home_ui.TAB_ORDER))
