"""Check the 2.5.1 review polish: saved paths, error messages, exclusion, completion and numbering."""

import csv
import json
import os
import tkinter as tk
import wave
from unittest.mock import patch

import numpy as np

import app
import core
from test_automation import Fixture

TONES = [(0.5, 1.2), (2.0, 2.7), (3.5, 4.2), (5.0, 5.7), (6.5, 7.2)]


def real_settings_path():
    """The per-user settings file the installed app uses, ignoring any test redirection."""
    with patch.dict(os.environ, {app.SETTINGS_ENV: ''}):
        return app.settings_path()


def snapshot(path):
    return (path.read_bytes(), path.stat().st_mtime_ns) if path.exists() else None


class DesktopCase(Fixture):
    """Five energy candidates at TextGrid intervals 2, 4, 6, 8 and 10."""

    def setUp(self):
        super().setUp()
        rate = 16000
        x = np.zeros(rate * 8)
        for a, b in TONES:
            t = np.arange(round((b - a) * rate)) / rate
            x[round(a * rate) : round(b * rate)] = 0.3 * np.sin(2 * np.pi * 200 * t)
        with wave.open(str(self.source), 'wb') as w:
            w.setparams((1, 2, rate, 0, 'NONE', 'not compressed'))
            w.writeframes((x * 32767).astype('<i2').tobytes())
        self.run = core.prepare(self.source, self.root / 'runs', length=8)
        self.errors, self.infos, self.callbacks = [], [], []
        patch('winsound.PlaySound').start()
        patch.object(
            app.messagebox, 'showerror', side_effect=lambda title, text, **kw: self.errors.append(str(text))
        ).start()
        patch.object(
            app.messagebox, 'showinfo', side_effect=lambda title, text, **kw: self.infos.append((title, str(text)))
        ).start()
        self.confirm = patch.object(app.messagebox, 'askyesno', return_value=True).start()
        self.addCleanup(patch.stopall)
        self.tk = tk.Tk()
        self.tk.withdraw()
        self.tk.report_callback_exception = lambda kind, error, trace: self.callbacks.append(error)
        self.application = app.Application(self.tk)
        self.application.load_run(self.run)
        self.tk.update()

    def tearDown(self):
        try:
            self.application.dirty = False
            self.application.close()
        finally:
            try:
                self.tk.destroy()
            except tk.TclError:
                pass
            super().tearDown()

    def label(self, reviewer='rater_one'):
        a = self.application
        a.vars['speaker'].set('FAN-CDS')
        a.vars['valence'].set('0')
        a.vars['arousal'].set('-1')
        a.vars['reviewer'].set(reviewer)

    def select(self, index):
        self.application.tree.selection_set(str(index))
        self.tk.update()

    def column(self, name):
        tree = self.application.tree
        return [tree.set(item, name) for item in tree.get_children()]


class SettingsTests(Fixture):
    def make_app(self):
        root = tk.Tk()
        root.withdraw()

        def destroy():
            try:
                root.destroy()
            except tk.TclError:
                pass

        self.addCleanup(destroy)
        return app.Application(root)

    def test_tests_never_touch_the_real_settings_file(self):
        real = real_settings_path()
        self.assertNotEqual(app.settings_path().resolve(), real.resolve())
        self.assertTrue(str(app.settings_path()).startswith(str(self.root)))
        before = snapshot(real)
        a = self.make_app()
        a.vars['output'].set(str(self.root))
        a.save_settings()
        a.close()
        self.assertEqual(snapshot(real), before)
        stored = json.loads(app.settings_path().read_text(encoding='utf-8'))
        self.assertEqual(stored['output'], str(self.root))

    def test_missing_saved_paths_are_blank_with_a_hint(self):
        path = app.settings_path()
        path.parent.mkdir(parents=True)
        path.write_text(
            json.dumps(
                {
                    'output': str(self.root / 'deleted_tmp' / 'prepared'),
                    'praat': str(self.root / 'deleted_tmp' / 'Praat.exe'),
                }
            ),
            encoding='utf-8',
        )
        a = self.make_app()
        self.assertEqual(a.vars['output'].get(), '')
        self.assertEqual(a.vars['praat'].get(), '')
        self.assertEqual(a.hints['output'].get(), 'Previous folder not found, choose again.')
        self.assertIn('not found', a.hints['praat'].get())
        self.assertIn('no longer exist', a.status.get())
        with patch.object(app.messagebox, 'showerror') as error:
            a.prepare()
        self.assertIn('Choose an output folder', error.call_args[0][1])
        a.vars['output'].set(str(self.root))
        self.assertEqual(a.hints['output'].get(), '')
        a.vars['praat'].set('')
        a.close()
        self.assertEqual(json.loads(path.read_text(encoding='utf-8')), {'output': str(self.root)})

    def test_existing_saved_paths_are_kept(self):
        praat = self.root / 'Praat.exe'
        praat.write_bytes(b'')
        path = app.settings_path()
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({'output': str(self.root), 'praat': str(praat)}), encoding='utf-8')
        a = self.make_app()
        self.assertEqual((a.vars['output'].get(), a.vars['praat'].get()), (str(self.root), str(praat)))
        self.assertEqual((a.hints['output'].get(), a.hints['praat'].get()), ('', ''))
        a.close()


class MessageTests(DesktopCase):
    def test_approval_error_names_each_missing_item(self):
        a = self.application
        a.vars['speaker'].set('FAN-?')
        a.vars['valence'].set('?')
        a.vars['arousal'].set('+1')
        a.approve_next()
        self.assertEqual(self.errors, [])  # shown in place, not in a dialog
        self.assertEqual(
            a.approval_message.get(), 'Cannot approve yet. Missing: reviewer ID, speaker and listener, valence.'
        )
        marked = {
            key
            for key, targets in a.invalid_targets.items()
            if all(str(w.cget('style')).startswith('Invalid') for w, _, _ in targets)
        }
        self.assertEqual(marked, {'reviewer', 'speaker', 'valence'})
        self.label()
        a.vars['arousal'].set('?')
        a.approve_next()
        self.assertEqual(a.approval_message.get(), 'Cannot approve yet. Missing: arousal.')
        a.vars['arousal'].set('-1')
        self.assertEqual(a.approval_message.get(), '')
        self.assertEqual(core.load_run(self.run)[2], {})

    def test_core_approval_names_missing_items(self):
        with self.assertRaisesRegex(ValueError, 'Missing: reviewer ID, speaker and listener, valence, arousal'):
            core.approve(self.run, 1, ' ')

    def test_boundary_errors_say_why(self):
        a = self.application
        self.select(3)
        cases = [
            (('2.6', '2.1'), 'Start (2.600 s) must be earlier than end (2.100 s).'),
            (('2.0', '9.5'), 'must stay inside the excerpt, from 0 to 8.000 s'),
            (('1.1', '2.7'), 'previous interval starts'),
            (('2.0', '3.6'), 'next interval ends'),
            (('abc', '2.7'), 'must be numbers of seconds'),
        ]
        for (start, end), expected in cases:
            a.vars['start'].set(start)
            a.vars['end'].set(end)
            a.boundaries()
            self.assertIn(expected, self.errors[-1])
        self.assertEqual(len(self.errors), len(cases))
        with self.assertRaisesRegex(ValueError, 'first interval of the excerpt'):
            core.set_boundaries(self.run, 0, 0.1, 0.4)

    def test_unapplied_boundary_edit_is_explained(self):
        a = self.application
        self.label()
        a.vars['end'].set('1.3')
        a.save_labels()
        self.assertIn('edited but not applied', self.errors[-1])


class ExcludeTests(DesktopCase):
    def test_exclude_asks_first_and_cancel_changes_nothing(self):
        a = self.application
        self.select(5)
        before = core.digest(self.run / 'annotations.TextGrid')
        self.confirm.return_value = False
        a.exclude()
        self.assertEqual(self.confirm.call_count, 1)
        self.assertIn('Exclude candidate 3', self.confirm.call_args[0][1])
        self.assertEqual(core.digest(self.run / 'annotations.TextGrid'), before)
        self.assertEqual(a.selected_index(), 5)

    def test_exclude_advances_to_next_pending_and_is_listed(self):
        a = self.application
        self.select(5)
        self.label()
        a.approve_next()
        self.tk.update()
        self.assertEqual(a.selected_index(), 7)
        self.select(3)
        a.exclude()
        self.tk.update()
        self.assertEqual(a.selected_index(), 7, 'the approved candidate 3 is skipped and candidate 1 is not chosen')
        _, rows, _ = core.load_run(self.run)
        self.assertEqual(rows[3]['speaker_speech'], '')
        event = json.loads((self.run / 'activity.jsonl').read_text(encoding='utf-8').splitlines()[-1])
        self.assertEqual((event['action'], event['interval'], event['labels']['speaker_speech']), ('excluded', 4, '?'))
        a.vars['filter'].set('Excluded')
        a.render()
        self.assertEqual(a.tree.get_children(), ('3',))
        self.assertEqual(self.column('review'), ['Excluded'])
        self.assertEqual(self.column('interval'), ['2'])
        a.vars['filter'].set('All')
        a.render()
        self.assertNotIn('3', a.tree.get_children())
        self.assertEqual(self.column('interval'), ['1', '3', '4', '5'])
        a.undo_change()
        self.tk.update()
        a.vars['filter'].set('Excluded')
        a.render()
        self.assertEqual(a.tree.get_children(), ())
        self.assertEqual(self.errors, [])

    def test_excluding_the_last_pending_candidate_reports_completion(self):
        a = self.application
        for index in (1, 3, 5, 7):
            self.select(index)
            self.label()
            a.approve_next()
            self.tk.update()
        self.assertEqual(a.selected_index(), 9)
        a.exclude()
        self.tk.update()
        self.assertEqual(self.infos[-1][0], 'All candidates reviewed')
        self.assertIn('4 approved, 1 excluded', self.infos[-1][1])


class CompletionAndNumberingTests(DesktopCase):
    def test_interval_column_counts_candidates_in_order(self):
        a = self.application
        a.vars['filter'].set('All')
        a.render()
        self.assertEqual(self.column('interval'), ['1', '2', '3', '4', '5'])
        self.select(5)
        self.assertIn('Candidate 3 of 5', a.review_progress.get())
        self.assertIn('TextGrid interval 6', a.detail.get())

    def test_last_approval_reports_completion_instead_of_wrapping(self):
        a = self.application
        self.select(9)
        self.label()
        a.approve_next()
        self.tk.update()
        self.assertEqual(a.selected_index(), 1, 'an earlier pending candidate is still offered')
        for _ in range(4):
            self.label()
            a.approve_next()
            self.tk.update()
        self.assertEqual([title for title, _ in self.infos], ['All candidates reviewed'])
        self.assertIn('All candidates reviewed: 5 approved', a.status.get())
        self.assertTrue(a.review_progress.get().startswith('All candidates reviewed'))
        self.assertEqual(a.selected_index(), 7, 'selection stays on the last approved candidate')
        self.assertEqual(self.errors, [])

    def test_export_coverage_uses_descriptive_column(self):
        a = self.application
        self.select(1)
        self.label()
        a.approve_next()
        self.tk.update()
        dest = core.export(self.run)
        with (dest / 'coverage.csv').open(encoding='utf-8-sig') as f:
            coverage = list(csv.DictReader(f))
        self.assertNotIn('target_16', coverage[0])
        self.assertEqual(sum(r['non_neutral_valence'] == 'True' for r in coverage), 16)
        self.assertTrue(all(r['non_neutral_valence'] == str(r['valence'] != '0') for r in coverage))
