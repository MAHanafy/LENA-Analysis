"""Stage 1 sampling, coder assignment, agreement statistics and the majority export."""

import csv
import json
import shutil
import tkinter as tk
import unittest
from collections import Counter
from unittest.mock import patch

import agreement
import app
import assignment
import blocks
import stage1_labels as labels
import stage1_settings
from test_blocks import Project
from test_stage1_labels import complete


class KappaTests(unittest.TestCase):
    def test_cohen_kappa_worked_example(self):
        pairs = [('y', 'y')] * 20 + [('y', 'n')] * 5 + [('n', 'y')] * 10 + [('n', 'n')] * 15
        self.assertAlmostEqual(agreement.cohen_kappa(pairs), 0.4)
        self.assertIsNone(agreement.cohen_kappa([('a', 'a')] * 3), 'undefined with a single category')

    def test_fleiss_kappa_worked_example(self):
        # Fleiss (1971) style table used in many textbooks: 10 items, 14 raters, 5 categories; kappa 0.210.
        table = [
            [0, 0, 0, 0, 14],
            [0, 2, 6, 4, 2],
            [0, 0, 3, 5, 6],
            [0, 3, 9, 2, 0],
            [2, 2, 8, 1, 1],
            [7, 7, 0, 0, 0],
            [3, 2, 6, 3, 0],
            [2, 5, 3, 2, 2],
            [6, 5, 2, 1, 0],
            [0, 2, 2, 3, 7],
        ]
        items = [[c for c, n in enumerate(row) for _ in range(n)] for row in table]
        self.assertAlmostEqual(agreement.fleiss_kappa(items), 0.20993, places=4)
        self.assertAlmostEqual(agreement.fleiss_kappa([['a', 'a', 'a'], ['b', 'b', 'b']]), 1.0)

    def test_majority_needs_two_votes_and_a_unique_winner(self):
        self.assertEqual(agreement.majority(['CDS', 'CDS', 'ADS']), 'CDS')
        self.assertIsNone(agreement.majority(['CDS', 'ADS', 'JUNK']))
        self.assertEqual(agreement.majority([None, 'child', 'child']), 'child')
        self.assertIsNone(agreement.majority(['child', 'adult']))


class AssignmentCase(Project):
    def setUp(self):
        super().setUp()
        value = dict(
            self.settings,
            coders=['C01', 'C02', 'C03', 'C04'],
            gs_total_targets=8,
            gs_targets_per_cell=2,
            gs_cap_per_family_cell=2,
            gs_max_targets_per_block=2,
            pilot_families=1,
            pilot_targets=4,
            practice_targets=4,
            supervisor_check_fraction=0.5,
        )
        stage1_settings.save(self.project, value)
        self.settings = value
        blocks.build_index(self.project)
        _, _, rows = blocks.load_index(self.project)
        self.rows = {r['block_id']: r for r in rows}


class AssignmentTests(AssignmentCase):
    def test_sampling_and_assignment_rules(self):
        before = self.recordings_digest()
        data = assignment.create(self.project)
        self.assertEqual(self.recordings_digest(), before)
        gs = data['gs_targets']
        cells = Counter(p['cell'] for p in gs)
        # The synthetic GS families have few MAN targets: those cells fall short and say so.
        self.assertEqual((cells['NH-FAN'], cells['HA-FAN']), (2, 2))
        self.assertLessEqual(max(cells.values()), 2)
        short = sorted(c for c in ('NH-FAN', 'NH-MAN', 'HA-FAN', 'HA-MAN') if cells[c] < 2)
        self.assertTrue(short)
        self.assertEqual(sorted(n.split(':')[0] for n in data['notes'] if n.startswith(('NH-', 'HA-'))), short)
        self.assertIn(f"{short[0]}: {cells[short[0]]} of 2", ' '.join(data['notes']))
        self.assertTrue(all(self.rows[p['block_id']]['split'] == 'GS' for p in gs))
        self.assertLessEqual(max(Counter(p['block_id'] for p in gs).values()), 2)
        self.assertLessEqual(max(Counter((p['family'], p['cell']) for p in gs).values()), 2)
        gs_families = set(self.settings['gs_families'])
        self.assertFalse(gs_families & set(data['pilot_families'] + data['practice_families']))
        self.assertFalse(set(data['pilot_families']) & set(data['practice_families']))
        for unit in data['units']:
            self.assertEqual(len(set(unit['coders'])), 3)
        load = Counter(c for u in data['units'] for c in u['coders'])
        self.assertLessEqual(max(load.values()) - min(load.values()), 1)
        practice = {a['block_id'] for a in data['assignments']['C01'] if a['set'] == 'practice'}
        self.assertTrue(practice)
        for coder, items in data['assignments'].items():
            self.assertEqual({a['block_id'] for a in items if a['set'] == 'practice'}, practice)
            self.assertEqual({a['mode'] for a in items if a['set'] == 'gs'} - {'blind'}, set())
            self.assertEqual(items[0]['set'], 'practice', 'practice comes first')
        self.assertEqual(len(data['supervisor_checks']), round(len(data['units']) * 0.5))
        self.assertEqual(data['settings_sha256'], stage1_settings.digest(self.settings))
        with (self.project / assignment.MANIFEST).open(encoding='utf-8') as f:
            header = f.readline()
            rows = list(csv.DictReader(f))
        self.assertIn(f"seed={self.settings['seed']}", header)
        self.assertEqual(sum(r['set'] == 'gs' for r in rows), len(gs))
        with self.assertRaisesRegex(ValueError, 'already exists'):
            assignment.create(self.project)

    def test_same_seed_gives_same_assignment(self):
        copy = self.project.parent / 'copy'
        shutil.copytree(self.project, copy)
        a, b = assignment.create(self.project), assignment.create(copy)
        for key in ('gs_targets', 'units', 'assignments', 'supervisor_checks', 'pilot_families'):
            self.assertEqual(a[key], b[key])

    def test_pilot_is_half_blind_per_coder(self):
        data = assignment.create(self.project)
        for coder, items in data['assignments'].items():
            modes = Counter(a['mode'] for a in items if a['set'] == 'pilot')
            self.assertLessEqual(abs(modes['blind'] - modes['assisted']), 1)

    def test_reassign_moves_unfinished_blocks_to_free_coders(self):
        data = assignment.create(self.project)
        before = {u['block_id']: list(u['coders']) for u in data['units']}
        moved = assignment.reassign(self.project, 'C01')
        after = assignment.load(self.project)
        self.assertEqual(len(moved), sum('C01' in c for c in before.values()))
        for unit in after['units']:
            self.assertNotIn('C01', unit['coders'])
            self.assertEqual(len(set(unit['coders'])), 3)
        self.assertEqual({a['set'] for a in after['assignments']['C01']}, {'practice'})
        self.assertEqual(after['changes'][-1]['coder'], 'C01')


class AgreementTests(AssignmentCase):
    def test_report_majority_and_votes(self):
        data = assignment.create(self.project)
        unit = next(u for u in data['units'] if u['set'] == 'gs')
        row = self.rows[unit['block_id']]
        targets = {t['target_number']: t for t in blocks.block_detail(row, self.settings) if t['target']}
        first, *rest = unit['targets']
        plans = {first: [dict(register='CDS'), dict(register='CDS'), dict(register='ADS')]}
        for n in rest:
            plans[n] = [
                dict(register='CDS'),
                dict(register='ADS'),
                dict(register='JUNK', register_junk_reason='tv_media'),
            ]
        for n, changes in plans.items():
            for coder, change in zip(unit['coders'], changes):
                labels.submit(
                    self.project,
                    self.settings,
                    coder,
                    row,
                    targets[n],
                    complete(**change),
                    'blind',
                    dict(register='unknown', addressee='unknown', reason=''),
                    5,
                )
        out, summary, metrics = agreement.report(self.project)
        with (out / 'majority.csv').open(encoding='utf-8') as f:
            consensus = {r['utterance_id']: r for r in csv.DictReader(f)}
        decided = consensus[f"{unit['block_id']}:{first}"]
        self.assertEqual(
            (decided['majority_register'], decided['majority_speaker_register'], decided['gs_included']),
            ('CDS', 'FAN-CDS', 'True'),
        )
        for n in rest:
            undecided = consensus[f"{unit['block_id']}:{n}"]
            self.assertEqual((undecided['majority_register'], undecided['gs_included']), ('', 'False'))
        with (out / 'votes.csv').open(encoding='utf-8') as f:
            self.assertEqual(len(list(csv.DictReader(f))), 3 * len(unit['targets']), 'every vote is kept')
        speaker = next(m for m in metrics if m['mode'] == 'all' and m['dimension'] == 'speaker')
        self.assertEqual((speaker['all_agree'], speaker['pairwise_agreement']), (1.0, 1.0))
        register = next(m for m in metrics if m['mode'] == 'all' and m['dimension'] == 'register')
        self.assertEqual(register['fleiss_items'], len(unit['targets']))
        self.assertEqual(summary['gs_included'], 1)
        report = json.loads((out / 'report.json').read_text(encoding='utf-8'))
        self.assertEqual(report['settings_sha256'], stage1_settings.digest(self.settings))

    def test_sensitive_items_are_held(self):
        data = assignment.create(self.project)
        unit = next(u for u in data['units'] if u['set'] == 'gs')
        row = self.rows[unit['block_id']]
        target = next(
            t
            for t in blocks.block_detail(row, self.settings)
            if t['target'] and t['target_number'] == unit['targets'][0]
        )
        for coder, conf in zip(unit['coders'], ('sensitive', 'non_sensitive', 'non_sensitive')):
            labels.submit(
                self.project,
                self.settings,
                coder,
                row,
                target,
                complete(confidentiality=conf),
                'blind',
                dict(register='unknown', addressee='unknown', reason=''),
                5,
            )
        out, summary, _ = agreement.report(self.project)
        self.assertEqual((summary['held_for_review'], summary['gs_included']), (1, 0))


class CodingFollowsAssignmentTests(AssignmentCase):
    def setUp(self):
        super().setUp()
        self.errors = []
        patch.object(
            app.messagebox, 'showerror', side_effect=lambda title, text, **kw: self.errors.append(str(text))
        ).start()
        patch.object(app.messagebox, 'askyesno', return_value=True).start()
        self.infos = []
        patch.object(
            app.messagebox, 'showinfo', side_effect=lambda title, text, **kw: self.infos.append(str(text))
        ).start()
        patch('winsound.PlaySound').start()
        self.addCleanup(patch.stopall)
        self.tk = tk.Tk()
        self.tk.withdraw()
        self.application = app.Application(self.tk)
        self.application.stage1_load(self.project)

    def tearDown(self):
        try:
            self.application.close()
        finally:
            try:
                self.tk.destroy()
            except tk.TclError:
                pass
            super().tearDown()

    def test_coder_sees_only_assigned_blocks_and_targets(self):
        a = self.application
        a.coding_create_assignment()
        self.assertEqual(self.errors, [])
        self.assertIn('gold-standard targets', self.infos[-1])
        data = assignment.load(self.project)
        a.coding_coder.set('C02')
        a.coding_show.set('All')
        a.coding_refresh()
        mine = data['assignments']['C02']
        self.assertEqual(
            [a.coding_tree.set(i, 'block') for i in a.coding_tree.get_children()], [e['block_id'] for e in mine]
        )
        gs_index = next(i for i, e in enumerate(mine) if e['set'] == 'gs')
        a.coding_tree.selection_set(str(gs_index))
        self.tk.update()
        self.assertEqual([t['target_number'] for t in a.coding_targets], mine[gs_index]['targets'])
        self.assertEqual(a.coding_mode(), 'blind')
        a.coding_create_assignment()
        self.assertIn('already has an assignment', self.errors[-1])


if __name__ == '__main__':
    unittest.main()


class AgreementWindowTests(CodingFollowsAssignmentTests):
    def test_agreement_report_opens_as_tables_with_bands(self):
        self.assertEqual(agreement.kappa_band(0.85), 'Almost perfect')
        self.assertEqual(agreement.kappa_band(0.4), 'Fair')
        self.assertEqual(agreement.kappa_band(-0.1), 'Poor')
        self.assertEqual(agreement.kappa_band(''), 'Not enough data')
        a = self.application
        a.coding_create_assignment()
        data = assignment.load(self.project)
        unit = next(u for u in data['units'] if u['set'] == 'gs')
        row = self.rows[unit['block_id']]
        target = next(
            t
            for t in blocks.block_detail(row, self.settings)
            if t['target'] and t['target_number'] == unit['targets'][0]
        )
        for coder, register in zip(unit['coders'], ('CDS', 'CDS', 'ADS')):
            labels.submit(
                self.project,
                self.settings,
                coder,
                row,
                target,
                complete(register=register),
                'blind',
                dict(register='unknown', addressee='unknown', reason=''),
                5,
            )
        a.coding_agreement()
        self.tk.update()
        self.assertEqual(self.errors, [])
        window = a.coding_agreement_window
        dims, pairs = window.report_tables
        names = [dims.set(i, 'dimension') for i in dims.get_children()]
        self.assertIn('Register (CDS/ADS)', names)
        self.assertEqual(len(pairs.get_children()) % len(names), 0)
        self.assertTrue(all(dims.item(i, 'tags') for i in dims.get_children()))
        window.report_mode.set('assisted')
        self.tk.update()
        self.assertEqual({dims.set(i, 'strength') for i in dims.get_children()}, {'Not enough data'})
        window.destroy()
