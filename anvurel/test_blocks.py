"""Stage 1 settings, block index, block detail, playback clips and the Stage 1 tab, on synthetic data."""

import json
import os
import tempfile
import time
import tkinter as tk
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

import numpy as np
from openpyxl import Workbook

import app
import automation
import blocks
import core
import stage1_settings

RATE = 8000
SECONDS = 60


def seg(speaker, a, b):
    return f'<Segment spkr="{speaker}" startTime="PT{a}S" endTime="PT{b}S"/>'


def conversation(num, a, b, body, kind='AICM'):
    return f'<Conversation num="{num}" type="{kind}" startTime="PT{a}S" endTime="PT{b}S">{body}</Conversation>'


def write_its(path, conversations):
    body = ''.join(conversations)
    path.write_text(
        f'<ITS><ProcessingUnit><Recording num="1" startTime="PT0S" endTime="PT{SECONDS}S">'
        f'<Pause num="1" startTime="PT0S" endTime="PT1S"/>{body}</Recording></ProcessingUnit>'
        f'<Bar><Recording num="1" startTime="PT0S" endTime="PT{SECONDS}S"/></Bar></ITS>',
        encoding='utf-8',
    )


def write_wav(path):
    t = np.arange(RATE * SECONDS) / RATE
    x = (0.2 * np.sin(2 * np.pi * 220 * t) * 32767).astype('<i2')
    with wave.open(str(path), 'wb') as w:
        w.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
        w.writeframes(x.tobytes())


def block_with(num, a, fan, man=0, short=0):
    """A block starting at `a` with `fan` FAN and `man` MAN targets, `short` sub-600 ms FAN segments,
    and context (CHN, FAF, TVN) that must never count as targets."""
    items, t = [], a + 0.1
    for speaker, n, length in (('FAN', fan, 0.8), ('MAN', man, 0.9), ('FAN', short, 0.4)):
        for _ in range(n):
            items.append(seg(speaker, round(t, 2), round(t + length, 2)))
            t += length + 0.1
    items += [
        seg('CHN', round(t, 2), round(t + 0.7, 2)),
        seg('FAF', round(t + 0.8, 2), round(t + 1.8, 2)),
        seg('TVN', round(t + 1.9, 2), round(t + 2.9, 2)),
    ]
    return conversation(num, a, round(t + 3, 2), ''.join(items))


class Project(unittest.TestCase):
    """Data: NH BH35 (GS) and NH AB12, HA CI40 (GS) and HA ZZ99; NH XX00 is not in the sheet."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        settings_patch = patch.dict(os.environ, {'ANVUREL_SETTINGS': str(root / 'user' / 'settings.json')})
        settings_patch.start()
        self.addCleanup(settings_patch.stop)
        self.data, self.project = root / 'data', root / 'project'
        layout = {
            ('NH', 'BH35'): [[block_with(2, 2, 3), block_with(3, 12, 2, 1), block_with(4, 22, 3, 0, 2)]],
            ('NH', 'AB12'): [[block_with(2, 2, 1, 1), block_with(3, 12, 1, 1)], [block_with(2, 2, 5)]],
            ('HA', 'CI40'): [[block_with(2, 2, 1, 1, 3), block_with(3, 12, 2)]],
            ('HA', 'ZZ99'): [[block_with(2, 2, 4), block_with(3, 12, 3), block_with(4, 22, 1)]],
            ('NH', 'XX00'): [[block_with(2, 2, 6)]],
        }
        self.its = []
        for (group, family), recordings in layout.items():
            folder = self.data / group / family / '2020_01'
            folder.mkdir(parents=True)
            for i, conversations in enumerate(recordings):
                its = folder / f'{family}_{i}.its'
                write_its(its, conversations)
                write_wav(its.with_suffix('.wav'))
                self.its.append(its)
        book = Workbook()
        sheet = book.active
        sheet.append(['Group', 'ID'])
        for group, family in (('NH', 'BH35'), ('NH', 'AB12'), ('HA', 'CI40'), ('HA', 'ZZ99')):
            sheet.append([group, family])
        self.sheet = root / 'Participants.xlsx'
        book.save(self.sheet)
        self.project.mkdir()
        value = stage1_settings.defaults(seed=7)
        value.update(
            data_root=str(self.data),
            participants=str(self.sheet),
            block_min_targets=3,
            block_min_targets_fallback=2,
            fallback_if_eligible_below=2,
        )
        stage1_settings.save(self.project, value)
        self.settings = value

    def tearDown(self):
        self.temp.cleanup()

    def recordings_digest(self):
        return {p: core.digest(p) for its in self.its for p in (its, its.with_suffix('.wav'))}


class SettingsTests(unittest.TestCase):
    def test_defaults_are_valid_and_hash_is_stable(self):
        value = stage1_settings.defaults(seed=1)
        self.assertEqual(stage1_settings.validate(value), value)
        self.assertEqual(stage1_settings.digest(value), stage1_settings.digest(dict(value)))
        self.assertNotEqual(stage1_settings.digest(value), stage1_settings.digest(dict(value, seed=2)))
        self.assertEqual(
            (
                value['block_min_targets'],
                value['block_min_targets_fallback'],
                value['gs_total_targets'],
                len(value['coders']),
                value['coders_per_block'],
            ),
            (10, 5, 600, 6, 3),
        )

    def test_inconsistent_settings_are_rejected_with_reasons(self):
        bad = [
            (dict(gs_targets_per_cell=100), 'must equal gs_total_targets'),
            (dict(pause_refinement=True), 'pause_refinement'),
            (dict(coders_per_block=7), 'cannot exceed the number of coders'),
            (dict(block_min_targets_fallback=12), 'fallback cannot exceed'),
            (dict(target_speakers=['FAN', 'FAF']), 'target_speakers'),
            (dict(supervisor='C01'), 'must not also be coders'),
            (dict(surprise=1), 'unknown settings: surprise'),
        ]
        for change, message in bad:
            with self.assertRaisesRegex(ValueError, message):
                stage1_settings.validate(dict(stage1_settings.defaults(), **change))


class IndexTests(Project):
    def test_eligible_blocks_thresholds_and_fallback(self):
        before = self.recordings_digest()
        meta = blocks.build_index(self.project)
        self.assertEqual(self.recordings_digest(), before, 'recordings are read only')
        _, meta, rows = blocks.load_index(self.project)
        by_family = {}
        for r in rows:
            by_family.setdefault(r['family'], []).append(r)
        # BH35: three blocks with 3 targets each (short FAN and context do not count): main minimum 3.
        self.assertEqual([r['targets'] for r in by_family['BH35']], [3, 3, 3])
        self.assertEqual({r['threshold_rule'] for r in by_family['BH35']}, {'main'})
        # AB12: one block at the main minimum (5 targets), so the fallback 2 applies and both 2-target blocks join.
        self.assertEqual(sorted(r['targets'] for r in by_family['AB12']), [2, 2, 5])
        self.assertEqual({(r['threshold'], r['threshold_rule']) for r in by_family['AB12']}, {(2, 'fallback')})
        # CI40: no block reaches 3, fallback 2 keeps both two-target blocks.
        self.assertEqual([r['targets'] for r in by_family['CI40']], [2, 2])
        # ZZ99: two blocks reach 3, main rule; the 1-target block is dropped.
        self.assertEqual([r['targets'] for r in by_family['ZZ99']], [4, 3])
        self.assertNotIn('XX00', by_family)
        self.assertTrue(any('XX00' in n for n in meta['notes']))
        self.assertEqual(meta['fallback_families'], ['AB12', 'CI40'])
        self.assertEqual({r['split'] for r in by_family['BH35'] + by_family['CI40']}, {'GS'})
        self.assertEqual({r['split'] for r in by_family['AB12'] + by_family['ZZ99']}, {'training'})
        self.assertEqual(meta['settings'], self.settings)
        self.assertEqual(meta['settings_sha256'], stage1_settings.digest(self.settings))

    def test_block_index_matches_review_app_numbering(self):
        blocks.build_index(self.project)
        _, _, rows = blocks.load_index(self.project)
        row = next(r for r in rows if r['family'] == 'ZZ99' and r['targets'] == 3)
        segments = automation.read_its(row['its_path'])
        adults = [s for s in segments if s['conversation'] == row['block_index'] and s['speaker'] in ('FAN', 'MAN')]
        self.assertEqual(len(adults), 3)
        self.assertTrue(all(row['start_s'] <= s['start'] < s['end'] <= row['end_s'] for s in adults))

    def test_changed_settings_require_a_rescan(self):
        blocks.build_index(self.project)
        stage1_settings.save(self.project, dict(self.settings, block_min_targets=4))
        with self.assertRaisesRegex(ValueError, 'settings changed after the last scan'):
            blocks.load_index(self.project)

    def test_project_inside_the_data_folder_is_refused(self):
        inside = self.data / 'project'
        inside.mkdir()
        stage1_settings.save(inside, self.settings)
        with self.assertRaisesRegex(ValueError, 'outside the data folder'):
            blocks.build_index(inside)

    def test_parallel_scan_matches_serial_scan(self):
        blocks.build_index(self.project, jobs=1)
        serial = (self.project / blocks.INDEX).read_bytes()
        blocks.build_index(self.project, jobs=2)
        self.assertEqual((self.project / blocks.INDEX).read_bytes(), serial)

    def test_block_detail_marks_targets_and_keeps_context(self):
        blocks.build_index(self.project)
        settings, _, rows = blocks.load_index(self.project)
        row = next(r for r in rows if r['family'] == 'CI40' and r['block_index'] == 2)
        items = blocks.block_detail(row, settings)
        targets = [s for s in items if s['target']]
        self.assertEqual([s['target_number'] for s in targets], [1, 2])
        self.assertEqual([s['speaker'] for s in targets], ['FAN', 'MAN'])
        context = [s['speaker'] for s in items if not s['target']]
        self.assertEqual(sorted(context), ['CHN', 'FAF', 'FAN', 'FAN', 'FAN', 'TVN'])

    def test_clip_copies_exact_samples_and_clamps_to_recording(self):
        wav = self.its[0].with_suffix('.wav')
        dest = self.project / 'cache' / 'clip.wav'
        a, b = blocks.write_clip(wav, dest, 58.5, 62.0)
        self.assertEqual((a, b), (58.5, 60.0))
        with wave.open(str(wav), 'rb') as src, wave.open(str(dest), 'rb') as clip:
            src.setpos(round(58.5 * RATE))
            self.assertEqual(clip.readframes(clip.getnframes()), src.readframes(round(1.5 * RATE)))
        lo, hi = blocks.envelope(wav, 2, 4, points=100)
        self.assertEqual(len(lo), 100)
        self.assertAlmostEqual(float(hi.max()), 0.2, places=2)


class TabTests(Project):
    def setUp(self):
        super().setUp()
        self.errors, self.played = [], []
        patch.object(
            app.messagebox, 'showerror', side_effect=lambda title, text, **kw: self.errors.append(str(text))
        ).start()
        patch('winsound.PlaySound', side_effect=lambda path, flags: self.played.append(path)).start()
        self.addCleanup(patch.stopall)
        self.tk = tk.Tk()
        self.tk.withdraw()
        self.application = app.Application(self.tk)

    def tearDown(self):
        try:
            self.application.close()
        finally:
            try:
                self.tk.destroy()
            except tk.TclError:
                pass
            super().tearDown()

    def wait(self):
        a = self.application
        for _ in range(600):
            self.tk.update()
            if not a.busy and a.events.empty():
                return
            time.sleep(0.05)
        self.fail('scan did not finish')

    def test_new_project_scan_filter_select_and_play(self):
        a = self.application
        fresh = Path(self.temp.name) / 'fresh'
        a.stage1_create(fresh)
        settings = json.loads((fresh / stage1_settings.FILE_NAME).read_text(encoding='utf-8'))
        self.assertIsInstance(settings['seed'], int)
        self.assertEqual(a.stage1_vars['block_min_targets'].get(), '10')
        v = a.stage1_vars
        v['stage1_data'].set(str(self.data))
        v['stage1_participants'].set(str(self.sheet))
        for key, value in (
            ('block_min_targets', '3'),
            ('block_min_targets_fallback', '2'),
            ('fallback_if_eligible_below', '2'),
        ):
            v[key].set(value)
        a.stage1_scan()
        self.wait()
        self.assertEqual(self.errors, [])
        self.assertEqual(len(a.stage1_tree.get_children()), 10)
        self.assertIn('fallback minimum used for AB12, CI40', a.stage1_summary.get())
        self.assertEqual(
            a.coding_coder_box.cget('values'),
            tuple(stage1_settings.DEFAULTS['coders']),
            'the coding tab follows a scan',
        )
        v['stage1_split'].set('GS')
        a.stage1_render()
        self.assertEqual({a.stage1_tree.set(i, 'family') for i in a.stage1_tree.get_children()}, {'BH35', 'CI40'})
        v['stage1_split'].set('All')
        v['stage1_family'].set('CI40')
        a.stage1_render()
        self.assertEqual(len(a.stage1_tree.get_children()), 2)
        a.stage1_tree.selection_set('0')
        self.tk.update()
        self.assertEqual(len(a.stage1_segments.get_children()), 8)
        self.assertEqual(a.stage1_segments.set(a.stage1_segments.selection()[0], 'role'), 'target')
        self.assertIn('2 targets: 1 FAN, 1 MAN', a.stage1_info.get())
        a.stage1_play_segment(context=True)
        with wave.open(self.played[-1], 'rb') as clip:
            self.assertAlmostEqual(clip.getnframes() / RATE, 0.8 + 2 * 2.0, places=3)
        a.stage1_play_block()
        with wave.open(self.played[-1], 'rb') as clip:
            row = a.stage1_block
            self.assertAlmostEqual(clip.getnframes() / RATE, row['end_s'] - row['start_s'], places=3)
        self.assertTrue(
            Path(self.played[-1]).is_relative_to(fresh.resolve()), "playback copies stay in the project cache"
        )
        self.assertEqual(self.errors, [])

    def test_open_project_and_threshold_validation(self):
        a = self.application
        blocks.build_index(self.project)
        a.stage1_load(self.project)
        self.assertEqual(len(a.stage1_tree.get_children()), 10)
        a.stage1_vars['block_min_targets'].set('ten')
        a.stage1_scan()
        self.assertEqual(self.errors, ['Minimum targets per block must be a whole number.'])
        a.stage1_vars['block_min_targets'].set('1')
        a.stage1_scan()
        self.assertIn('fallback cannot exceed', self.errors[-1])
        self.assertEqual(stage1_settings.load(self.project), self.settings, 'invalid values are not saved')

    def test_nonempty_folder_is_not_a_new_project(self):
        with self.assertRaisesRegex(ValueError, 'empty folder'):
            self.application.stage1_create(self.project)


if __name__ == '__main__':
    unittest.main()
