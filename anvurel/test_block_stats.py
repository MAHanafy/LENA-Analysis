import csv
import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook

import automation
import block_stats as bs


def adult(speaker, a, b, code='NT', words=3):
    attr = 'maleAdultWordCnt' if speaker in ('MAN', 'MAF') else 'femaleAdultWordCnt'
    return (
        f'<Segment spkr="{speaker}" startTime="PT{a}S" endTime="PT{b}S" {attr}="{words}" '
        f'conversationInfo="|RC|1|1|1|AICM|{code}|FI|"/>'
    )


def child(a, b, code='NT'):
    return (
        f'<Segment spkr="CHN" childUttCnt="1" startUtt1="PT{a}S" endUtt1="PT{b}S" '
        f'conversationInfo="|RC|1|1|1|AICM|{code}|FI|"/>'
    )


def other(speaker, a, b):
    return f'<Segment spkr="{speaker}" startTime="PT{a}S" endTime="PT{b}S"/>'


def conversation(num, kind, a, b, body):
    return f'<Conversation num="{num}" type="{kind}" startTime="PT{a}S" endTime="PT{b}S">{body}</Conversation>'


def pause(num, a, b, body=''):
    return f'<Pause num="{num}" startTime="PT{a}S" endTime="PT{b}S">{body}</Pause>'


def its_text(*recordings):
    body = ''.join(
        f'<Recording num="{i + 1}" startTime="PT{a}S" endTime="PT{b}S">{blocks}</Recording>'
        for i, (a, b, blocks) in enumerate(recordings)
    )
    bar = ''.join(f'<Recording startClockTime="2010-01-01T00:00:{i:02d}Z"/>' for i, _ in enumerate(recordings))
    return (
        f'<ITS xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"><ProcessingUnit>{body}</ProcessingUnit>'
        f'<ChildInfo/><Bar>{bar}</Bar></ITS>'
    )


# Two processing recordings, Pause blocks between conversations, and several conversation types.
MIXED = its_text(
    (
        0,
        60,
        conversation(
            1,
            'AICM',
            0,
            10,
            adult('FAN', 0, 1)
            + child(1.2, 2, 'TIFR')
            + adult('FAN', 2.2, 2.5)
            + adult('MAN', 3, 4)
            + other('FAF', 4.1, 6)
            + other('TVN', 6, 7),
        )
        + pause(1, 10, 20, adult('FAN', 11, 13))
        + conversation(2, 'AMF', 20, 30, adult('FAN', 20, 21) + adult('MAN', 21.1, 22) + other('MAF', 22, 24)),
    ),
    (
        100,
        160,
        conversation(3, 'AICF', 100, 110, adult('FAN', 100, 101) + child(101.2, 102))
        + pause(2, 110, 120)
        + conversation(
            4,
            'CIC',
            120,
            130,
            child(120, 121)
            + adult('MAN', 121.2, 121.8, 'TIMR')
            + adult('MAN', 122, 122.599)
            + adult('FAN', 123, 123.6),
        ),
    ),
)


class Fixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding='utf-8')
        return p

    def sheet(self, families):
        wb = Workbook()
        ws = wb.active
        ws.append([None, None, 'ID', 'DOB', 'NumofSessions'])
        for i, (group, family) in enumerate(families, 1):
            ws.append([i, group, family, None, 1])
        ws.append([None, None, None, None, None])
        p = self.root / 'Participants.xlsx'
        wb.save(p)
        return p


class ScanTests(Fixture):
    def setUp(self):
        super().setUp()
        self.path = self.write('x/FAM1_test.its', MIXED)
        self.duration, self.rows, self.fan, self.man = bs.scan_its(self.path)
        self.by_num = {r['block_id'].rsplit(':', 1)[1]: r for r in self.rows}

    def test_blocks_are_conversations_only(self):
        self.assertEqual([r['block_id'] for r in self.rows], [f'FAM1_test:{n}' for n in (1, 2, 3, 4)])
        self.assertEqual([r['block_index'] for r in self.rows], [1, 3, 4, 6])
        self.assertEqual([r['conversation_type'] for r in self.rows], ['AICM', 'AMF', 'AICF', 'CIC'])
        self.assertEqual(self.duration, 120)

    def test_counts_near_adults_only_and_600_ms_boundary(self):
        first, last = self.by_num['1'], self.by_num['4']
        self.assertEqual((first['fan_n'], first['man_n'], first['fan_n_600'], first['man_n_600']), (2, 1, 1, 1))
        self.assertAlmostEqual(first['fan_speech_s'], 1.3)
        self.assertAlmostEqual(first['speech_density'], 0.23)
        self.assertEqual((last['man_n'], last['man_n_600'], last['fan_n_600']), (2, 1, 1))
        self.assertEqual(self.by_num['2']['man_n'], 1)  # MAF is not a target or a count
        self.assertEqual(sum(self.fan) + sum(self.man), 9)

    def test_duration_histogram_bins_exact_edges(self):
        self.assertEqual(bs.HIST_BINS[12], 0.6)
        self.assertEqual((self.man[12], self.man[11], self.fan[12], self.fan[6]), (1, 1, 1, 1))

    def test_predictions_match_read_its(self):
        segments = automation.read_its(self.path)
        expected = {}
        for prefix, aicm_only in bs.PREDICTIONS.items():
            labels = automation.interaction_suggestions(segments, aicm_only=aicm_only)
            for s in segments:
                if s['speaker'] in automation.ADULTS and s['in_conversation'] and s['end'] - s['start'] >= 0.6 - bs.EPS:
                    key = (
                        s['conversation'],
                        f"{prefix}_{s['speaker'].lower()}_{bs.register(labels[s['id']]['label'])}",
                    )
                    expected[key] = expected.get(key, 0) + 1
        found = {
            (r['block_index'], k): r[k]
            for r in self.rows
            for k in bs.BLOCK_COUNTS
            if k.startswith(('pred_fan', 'pred_man', 'aicm_fan', 'aicm_man')) and r[k]
        }
        self.assertEqual(found, expected)
        self.assertEqual(self.by_num['1']['pred_fan_cds'], 1)
        self.assertEqual(self.by_num['2']['pred_ads'], 2)
        self.assertEqual(self.by_num['3']['pred_cds'], 1)
        self.assertEqual(self.by_num['3']['aicm_unknown'], 1)  # aicm_only leaves AICF blocks unknown

    def test_duplicate_block_numbers_are_rejected(self):
        p = self.write(
            'x/dup.its', its_text((0, 20, conversation(1, 'AICM', 0, 5, '') + conversation(1, 'AICM', 6, 9, '')))
        )
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            bs.scan_its(p)


class ThresholdTests(unittest.TestCase):
    def test_eligibility_spread_and_shares(self):
        recordings = [
            dict(group='NH', split='GS', family='A', recording_id='a1'),
            dict(group='NH', split='GS', family='A', recording_id='a2'),
            dict(group='HA', split='training', family='B', recording_id='b1'),
        ]
        rows = [  # fan_n, man_n, fan_600, man_600, pred cds/ads/unknown, aicm cds/ads/unknown, recording
            [4, 2, 3, 1, 3, 1, 0, 2, 0, 2, 0],
            [10, 0, 2, 0, 1, 0, 1, 0, 0, 2, 0],
            [3, 3, 3, 3, 0, 6, 0, 0, 6, 0, 2],
        ]
        blocks = {k: __import__('numpy').array([r[i] for r in rows]) for i, k in enumerate(bs.COMPACT + ['recording'])}
        out = {(r['scope'], r['rule'], r['min_count']): r for r in bs.thresholds(blocks, recordings, (5, 6, 10))}
        r = out['all', 'any_length', 5]
        self.assertEqual((r['eligible_blocks'], r['targets'], r['fan_targets']), (3, 12, 8))
        self.assertEqual(
            (r['eligible_per_recording_min'], r['eligible_per_recording_median'], r['eligible_per_recording_max']),
            (0, 1, 2),
        )
        self.assertEqual(
            (r['pred_cds'], r['pred_cds_share'], r['pred_cds_share_of_known']), (4, round(4 / 12, 4), round(4 / 11, 4))
        )
        r = out['all', 'min_600ms', 5]
        self.assertEqual((r['eligible_blocks'], r['targets'], r['families_under_1_eligible']), (1, 6, 1))
        r = out['NH', 'any_length', 10]
        self.assertEqual((r['eligible_blocks'], r['families'], r['recordings'], r['man_share']), (1, 1, 2, 0))
        r = out['HA-training', 'min_600ms', 6]
        self.assertEqual((r['eligible_blocks'], r['aicm_ads'], r['fan_share']), (1, 6, 0.5))
        self.assertEqual(out['NH-training', 'any_length', 5]['families'], 0)


class RunTests(Fixture):
    def setUp(self):
        super().setUp()
        self.data = self.root / 'data'
        self.write('data/NH/BH35/2010_01/BH35_a.its', MIXED)
        self.write('data/NH/BH35/2010_02/BH35_b.its', MIXED)
        self.write('data/NH/ZZ99/2010_01/ZZ99_a.its', MIXED)
        self.write('data/HA/QQ01/2011_01/QQ01_a.its', MIXED)
        self.write('data/HA/QQ01/2011_02/QQ01_bad.its', '<ITS><ProcessingUnit>')
        self.write('data/CI/CC01/2011_01/CC01_a.its', MIXED)
        gs = sorted(bs.GS_FAMILIES)
        self.participants = self.sheet(
            [('NH' if f in ('BH35', 'DI46', 'FM07', 'S1HR', 'S1RJ', 'WM15') else 'HA', f) for f in gs]
            + [('HA', 'QQ01')]
        )

    def test_end_to_end(self):
        out = self.root / 'out'
        summary = bs.run(self.data, self.participants, out)
        self.assertEqual((summary['recordings'], summary['families'], summary['blocks']), (3, 2, 12))
        self.assertEqual(len(summary['errors']), 1)
        self.assertIn('QQ01_bad', summary['errors'][0])
        self.assertTrue(any('ZZ99' in n for n in summary['notes']))
        names = {p.name for p in out.iterdir()}
        for name in (
            'blocks.csv',
            'recordings.csv',
            'families.csv',
            'thresholds.csv',
            'run_log.txt',
            'blocks_per_recording.png',
            'adults_per_block.png',
            'block_duration.png',
            'segment_duration.png',
            'cds_share_by_threshold.png',
        ):
            self.assertIn(name, names)
        with open(out / 'blocks.csv', newline='') as f:
            blocks = list(csv.DictReader(f))
        self.assertEqual({(b['family'], b['split']) for b in blocks}, {('BH35', 'GS'), ('QQ01', 'training')})
        with open(out / 'families.csv', newline='') as f:
            fam = {r['family']: r for r in csv.DictReader(f)}
        self.assertEqual((fam['BH35']['recordings'], fam['BH35']['blocks'], fam['BH35']['fan_n']), ('2', '8', '10'))
        with open(out / 'thresholds.csv', newline='') as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 9 * 2 * 4)
        self.assertIn('Files that could not be read: 1', (out / 'run_log.txt').read_text())

    def test_refuses_unsafe_output(self):
        with self.assertRaisesRegex(ValueError, 'outside'):
            bs.run(self.data, self.participants, self.data / 'stats')
        (self.root / 'used').mkdir()
        (self.root / 'used' / 'keep.txt').write_text('x')
        with self.assertRaisesRegex(ValueError, 'not empty'):
            bs.run(self.data, self.participants, self.root / 'used')

    def test_missing_gold_standard_family(self):
        sheet = self.sheet([('NH', 'BH35')])
        with self.assertRaisesRegex(ValueError, 'Gold-standard'):
            bs.run(self.data, sheet, self.root / 'out')


if __name__ == '__main__':
    unittest.main()


class PlotTests(RunTests):
    def test_identical_counting_rules_draw_one_row(self):
        from PIL import Image

        captured = {}
        original = bs.plots

        def keep(out, blocks, recordings, hist, rows):
            captured.update(out=out, blocks=blocks, recordings=recordings, hist=hist, rows=rows)
            original(out, blocks, recordings, hist, rows)

        bs.plots = keep
        try:
            bs.run(self.data, self.participants, self.root / 'out')
        finally:
            bs.plots = original
        two = Image.open(self.root / 'out' / 'adults_per_block.png').size[1]
        blocks = dict(captured['blocks'])
        blocks['fan_n_600'], blocks['man_n_600'] = blocks['fan_n'], blocks['man_n']
        same = self.root / 'same'
        same.mkdir()
        bs.plots(same, blocks, captured['recordings'], captured['hist'], captured['rows'])
        self.assertLess(Image.open(same / 'adults_per_block.png').size[1], two * 0.7)
