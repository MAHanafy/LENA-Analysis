"""Stage 1 block statistics: count conversational blocks and adult target utterances in ITS files.

Read-only. Scans the in-scope NH and HA families, then writes CSV tables and PNG plots used to choose
the minimum number of adult utterances a block needs before it is sampled for coding.

A block is an ITS <Conversation> element. A target is a FAN or MAN segment (near-field adult, so not
FAF or MAF) of at least 600 ms.
Predicted CDS/ADS labels come from automation.interaction_suggestions, run on each block's segments.

Usage:
    python block_stats.py --data "F:\\SynologyDrive\\LENA Project\\Cougar_union"
        --participants ..\\Meetings\\Participants.xlsx --out ..\\outputs\\block_stats_20261214
"""

import argparse
import csv
import os
import statistics
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path

import numpy as np

import automation

GROUPS = ('NH', 'HA')
GS_FAMILIES = frozenset('BH35 DI46 FM07 S1HR S1RJ WM15 CI40 CK67 CW41 MM28 SA73 SC42 SN01 WK31'.split())
TARGET_SECONDS = 0.6
EPS = 1e-6
THRESHOLDS = (5, 10, 15, 20)
RULES = {'any_length': ('fan_n', 'man_n'), 'min_600ms': ('fan_n_600', 'man_n_600')}
REGISTERS = ('cds', 'ads', 'unknown')
HIST_BINS = np.round(np.arange(201) * 0.05, 2)  # segment duration bin starts, 0 to 10 s
PREDICTIONS = {'pred': False, 'aicm': True}  # column prefix: aicm_only

BLOCK_COUNTS = (
    ['fan_n', 'man_n', 'fan_n_600', 'man_n_600', 'fan_speech_s', 'man_speech_s']
    + [f'{p}_{r}' for p in PREDICTIONS for r in REGISTERS]
    + [f'{p}_{s}_{r}' for p in PREDICTIONS for s in ('fan', 'man') for r in REGISTERS]
)
BLOCK_FIELDS = (
    [
        'group',
        'family',
        'split',
        'recording_id',
        'block_id',
        'block_index',
        'conversation_type',
        'start_s',
        'end_s',
        'duration_s',
    ]
    + BLOCK_COUNTS[:6]
    + ['speech_density']
    + BLOCK_COUNTS[6:]
)
TOTALS = ['blocks', 'block_duration_s'] + BLOCK_COUNTS
RECORDING_FIELDS = ['group', 'family', 'split', 'recording_id', 'its_path', 'recording_duration_s'] + TOTALS
FAMILY_FIELDS = ['group', 'family', 'split', 'recordings', 'recording_duration_s'] + TOTALS


def register(label):
    """'FAN-CDS' -> 'cds'; 'FAN-?' -> 'unknown'."""
    tail = label.rsplit('-', 1)[-1]
    return tail.lower() if tail in ('CDS', 'ADS') else 'unknown'


def block_row(block, segments, recording_id, index):
    adults = [s for s in segments if s['speaker'] in automation.ADULTS]
    start, end = automation.seconds(block.attrib['startTime']), automation.seconds(block.attrib['endTime'])
    row = dict(
        recording_id=recording_id,
        block_id=f"{recording_id}:{block.get('num', '')}",
        block_index=index,
        conversation_type=block.get('type', ''),
        start_s=round(start, 3),
        end_s=round(end, 3),
        duration_s=round(end - start, 3),
    )
    row.update({k: 0 for k in BLOCK_COUNTS})
    targets = []
    for s in adults:
        key, length = s['speaker'].lower(), s['end'] - s['start']
        row[key + '_n'] += 1
        row[key + '_speech_s'] += length
        if length >= TARGET_SECONDS - EPS:
            row[key + '_n_600'] += 1
            targets.append(s)
    for prefix, aicm_only in PREDICTIONS.items():
        labels = automation.interaction_suggestions(segments, aicm_only=aicm_only)
        for s in targets:
            r = register(labels[s['id']]['label'])
            row[f'{prefix}_{r}'] += 1
            row[f"{prefix}_{s['speaker'].lower()}_{r}"] += 1
    speech = row['fan_speech_s'] + row['man_speech_s']
    row['speech_density'] = round(speech / row['duration_s'], 4) if row['duration_s'] > 0 else ''
    row['fan_speech_s'], row['man_speech_s'] = round(row['fan_speech_s'], 3), round(row['man_speech_s'], 3)
    return (
        row,
        [s['end'] - s['start'] for s in adults if s['speaker'] == 'FAN'],
        [s['end'] - s['start'] for s in adults if s['speaker'] == 'MAN'],
    )


def scan_its(path):
    """Stream one ITS file. Returns (recording duration, block rows, FAN and MAN segment histograms).

    Segment ids, block numbering and recording indices match automation.read_its, so suggestions are
    identical to the ones the review app shows.
    """
    recording_id = Path(path).stem
    rows, fan_h, man_h = [], np.zeros(len(HIST_BINS), int), np.zeros(len(HIST_BINS), int)
    processing, conversation, duration, current = 0, 0, 0.0, None
    for event, e in ET.iterparse(path, events=('start', 'end')):
        name = automation.tag(e)
        if name == 'Recording':
            if event == 'start':
                current = dict(element=e, blocks=False)  # summary copies under <Bar> hold no blocks
            else:
                if current['blocks']:
                    processing += 1
                    duration += current['high'] - current['low']
                current = None
                e.clear()
        elif event == 'end' and name in ('Conversation', 'Pause') and current is not None:
            conversation += 1
            if not current['blocks']:
                attrib = current['element'].attrib
                current.update(
                    blocks=True, low=automation.seconds(attrib['startTime']), high=automation.seconds(attrib['endTime'])
                )
            segments = automation.block_segments(e, processing, conversation, current['low'], current['high'])
            if name == 'Conversation':
                row, fan, man = block_row(e, segments, recording_id, conversation)
                rows.append(row)
                for h, values in ((fan_h, fan), (man_h, man)):
                    if values:
                        h += np.bincount(
                            np.minimum(
                                np.searchsorted(HIST_BINS, np.add(values, EPS), 'right') - 1, len(HIST_BINS) - 1
                            ),
                            minlength=len(HIST_BINS),
                        )
            e.clear()
    if not processing:
        raise ValueError('No processing recordings found in ITS.')
    duplicates = [k for k, n in Counter(r['block_id'] for r in rows).items() if n > 1]
    if duplicates:
        raise ValueError(f'Duplicate Conversation num values, e.g. {duplicates[0]}')
    return round(duration, 3), rows, fan_h, man_h


def read_participants(path):
    """Family ID -> group, from the participant sheet (columns: group, then ID)."""
    from openpyxl import load_workbook

    book = load_workbook(path, read_only=True, data_only=True)
    families, id_col = {}, None
    try:
        for values in book.active.iter_rows(values_only=True):
            values = [str(v).strip() if v is not None else '' for v in values]
            if id_col is None:
                if 'ID' in values:
                    id_col = values.index('ID')
                continue
            if id_col and values[id_col] and values[id_col - 1] in GROUPS:
                families[values[id_col]] = values[id_col - 1]
    finally:
        book.close()  # read-only workbooks keep the file open until closed
    if not families:
        raise ValueError(f'No NH or HA families found in {path}')
    return families


def discover(data, families):
    """In-scope ITS files and a list of notes about folders that were skipped."""
    files, notes = [], []
    for group in GROUPS:
        folder = Path(data) / group
        present = sorted(p.name for p in folder.iterdir() if p.is_dir()) if folder.is_dir() else []
        for name in present:
            if families.get(name) != group:
                notes.append(f'Skipped {group}/{name}: not listed as {group} in the participant sheet.')
                continue
            its = sorted(p for p in (folder / name).rglob('*') if p.suffix.lower() == '.its')
            if not its:
                notes.append(f'{group}/{name}: no ITS files.')
            files += [(group, name, p) for p in its]
        notes += [
            f'Missing folder for {group}/{f}.' for f, g in sorted(families.items()) if g == group and f not in present
        ]
    return files, notes


def split_of(family):
    return 'GS' if family in GS_FAMILIES else 'training'


def _scan(item):
    group, family, path = item
    try:
        return item, scan_its(path), None
    except Exception as error:  # noqa: BLE001 - a broken file is reported, the scan continues
        return item, None, f'{type(error).__name__}: {error}'


def scan_all(files, jobs, progress=None):
    if jobs == 1:
        results = map(_scan, files)
    else:
        pool = ProcessPoolExecutor(max_workers=jobs)
        results = pool.map(_scan, files, chunksize=2)
    try:
        for i, result in enumerate(results, 1):
            if progress:
                progress(i, len(files), result[0][2])
            yield result
    finally:
        if jobs != 1:
            pool.shutdown()


COMPACT = ['fan_n', 'man_n', 'fan_n_600', 'man_n_600'] + [f'{p}_{r}' for p in PREDICTIONS for r in REGISTERS]


class Tables:
    """Accumulates per-file results. Block rows go straight to blocks.csv; only a compact numeric copy
    of each block is kept in memory for the threshold table and plots."""

    def __init__(self, data, blocks_csv):
        self.data, self.recordings, self.families = Path(data), [], {}
        self.hist = {(g, s): np.zeros(len(HIST_BINS), int) for g in GROUPS for s in ('FAN', 'MAN')}
        self.parts, self.n_blocks = [], 0
        self.writer = csv.DictWriter(blocks_csv, fieldnames=BLOCK_FIELDS, extrasaction='ignore')
        self.writer.writeheader()

    def add(self, group, family, path, duration, rows, fan_h, man_h):
        meta = dict(group=group, family=family, split=split_of(family))
        for r in rows:
            r.update(meta)
        self.writer.writerows(rows)
        self.n_blocks += len(rows)
        rec = dict(
            meta,
            recording_id=Path(path).stem,
            its_path=str(Path(path).relative_to(self.data)),
            recording_duration_s=duration,
            blocks=len(rows),
        )
        for k in ['block_duration_s'] + BLOCK_COUNTS:
            rec[k] = round(sum(r['duration_s' if k == 'block_duration_s' else k] for r in rows), 3)
        fam = self.families.setdefault(family, dict(meta, recordings=0, recording_duration_s=0.0))
        fam['recordings'] += 1
        for k in ['recording_duration_s'] + TOTALS:
            fam[k] = round(fam.get(k, 0) + rec[k], 3)
        part = np.array([[r[k] for k in COMPACT] + [len(self.recordings)] for r in rows], dtype=np.int64)
        self.parts.append((part.reshape(-1, len(COMPACT) + 1), np.array([r['duration_s'] for r in rows], float)))
        self.recordings.append(rec)
        self.hist[group, 'FAN'] += fan_h
        self.hist[group, 'MAN'] += man_h

    def family_rows(self):
        return sorted(self.families.values(), key=lambda f: (f['group'], f['family']))

    def blocks(self):
        """Block counts as columns (numpy arrays), with group, split and family per block."""
        counts = np.concatenate([p for p, _ in self.parts]) if self.parts else np.zeros((0, len(COMPACT) + 1), int)
        cols = {k: counts[:, i] for i, k in enumerate(COMPACT)}
        rec = counts[:, -1]
        cols['recording'] = rec
        cols['duration_s'] = np.concatenate([d for _, d in self.parts]) if self.parts else np.zeros(0)
        for key in ('group', 'split', 'family'):
            cols[key] = np.array([r[key] for r in self.recordings] or [''], dtype=object)[rec]
        return cols


def share(part, whole):
    return round(part / whole, 4) if whole else ''


def spread(values):
    return (int(min(values)), float(statistics.median(values)), int(max(values))) if len(values) else ('', '', '')


def thresholds(blocks, recordings, thresholds=THRESHOLDS):
    """Eligible blocks and their targets for each scope, counting rule and minimum count.

    blocks: columns from Tables.blocks(). recordings: recording rows in the order Tables.add saw them.
    """
    groups = np.array([r['group'] for r in recordings], dtype=object)
    splits = np.array([r['split'] for r in recordings], dtype=object)
    scopes = [('all', None, None)] + [(g, g, None) for g in GROUPS] + [(s, None, s) for s in ('GS', 'training')]
    scopes += [(f'{g}-{s}', g, s) for g in GROUPS for s in ('GS', 'training')]
    out = []
    for scope, group, split in scopes:
        rec_keep = np.ones(len(recordings), bool)
        if group:
            rec_keep &= groups == group
        if split:
            rec_keep &= splits == split
        rec_index = np.flatnonzero(rec_keep)
        family_names = sorted({recordings[i]['family'] for i in rec_index})
        family_of = {f: j for j, f in enumerate(family_names)}
        rec_family = np.array([family_of[recordings[i]['family']] for i in rec_index], int)
        in_scope = rec_keep[blocks['recording']] if len(recordings) else np.zeros(0, bool)
        for rule, (fan, man) in RULES.items():
            for n in thresholds:
                eligible = in_scope & (blocks[fan] + blocks[man] >= n)
                per_rec = np.bincount(blocks['recording'][eligible], minlength=len(recordings))[rec_index]
                per_fam = np.bincount(rec_family, weights=per_rec, minlength=len(family_names)).astype(int)
                total = lambda k, eligible=eligible: int(blocks[k][eligible].sum())
                targets, fan_t = total('fan_n_600') + total('man_n_600'), total('fan_n_600')
                row = dict(
                    scope=scope,
                    rule=rule,
                    min_count=n,
                    families=len(family_names),
                    recordings=len(rec_index),
                    blocks=int(in_scope.sum()),
                    eligible_blocks=int(eligible.sum()),
                )
                for label, counts in (('recording', per_rec), ('family', per_fam)):
                    for stat, v in zip(('min', 'median', 'max'), spread(counts)):
                        row[f'eligible_per_{label}_{stat}'] = v
                for k in (1, 5, 10):
                    row[f'families_under_{k}_eligible'] = int((per_fam < k).sum())
                row.update(
                    targets=targets,
                    fan_targets=fan_t,
                    man_targets=targets - fan_t,
                    fan_share=share(fan_t, targets),
                    man_share=share(targets - fan_t, targets),
                )
                for prefix in PREDICTIONS:
                    cds, ads, unknown = (total(f'{prefix}_{r}') for r in REGISTERS)
                    row.update(
                        {
                            f'{prefix}_cds': cds,
                            f'{prefix}_ads': ads,
                            f'{prefix}_unknown': unknown,
                            f'{prefix}_cds_share': share(cds, targets),
                            f'{prefix}_cds_share_of_known': share(cds, cds + ads),
                        }
                    )
                out.append(row)
    return out


def write_csv(path, rows, fields=None):
    fields = fields or (list(rows[0]) if rows else [])
    with open(path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)


BLUE, ORANGE, INK, MUTED = '#257de0', '#f47230', '#191919', '#666666'


def _axes(plt, nrows=1, title=''):
    fig, axes = plt.subplots(nrows, 2, figsize=(10, 3.6 * nrows), squeeze=False, sharey='row')
    fig.suptitle(title, color=INK, x=0.01, ha='left', fontsize=12)
    for ax in axes.flat:
        ax.grid(axis='y', color='#e6e6e6', linewidth=0.6)
        ax.set_axisbelow(True)
        for side in ('top', 'right'):
            ax.spines[side].set_visible(False)
        for side in ('left', 'bottom'):
            ax.spines[side].set_color('#bbbbbb')
        ax.tick_params(colors=MUTED, labelsize=8)
    return fig, axes


def plots(out, blocks, recordings, hist, threshold_rows):
    import matplotlib

    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import matplotlib.ticker

    def save(fig, name):
        fig.tight_layout()
        fig.savefig(Path(out) / name, dpi=150)
        plt.close(fig)

    fig, axes = _axes(plt, title='Conversational blocks per recording')
    for ax, g in zip(axes[0], GROUPS):
        values = [r['blocks'] for r in recordings if r['group'] == g]
        ax.hist(values, bins=30, color=BLUE, edgecolor='white', linewidth=0.8)
        ax.set_title(f'{g} ({len(values)} recordings)', color=INK, fontsize=10, loc='left')
        ax.set_xlabel('Blocks per recording', color=MUTED, fontsize=9)
    axes[0][0].set_ylabel('Recordings', color=MUTED, fontsize=9)
    save(fig, 'blocks_per_recording.png')

    cap = 40
    rules = list(RULES.items())
    same_rules = len(rules) == 2 and all(np.array_equal(blocks[x], blocks[y]) for x, y in zip(rules[0][1], rules[1][1]))
    if same_rules:  # the 600 ms rule removes nothing: one row, said in the title, instead of two identical rows
        rules = rules[:1]
    title = f'FAN and MAN utterances per block (counts above {cap} shown at {cap})'
    if same_rules:
        title += '\nEvery utterance is at least 600 ms, so both counting rules give these counts'
    fig, axes = _axes(plt, len(rules), title)
    for i, (rule, (fan, man)) in enumerate(rules):
        for ax, g in zip(axes[i], GROUPS):
            keep = blocks['group'] == g
            for key, color, name in ((fan, BLUE, 'FAN'), (man, ORANGE, 'MAN')):
                ax.hist(
                    np.minimum(blocks[key][keep], cap),
                    bins=np.arange(cap + 2) - 0.5,
                    histtype='step',
                    color=color,
                    linewidth=2,
                    label=name,
                )
            ax.set_yscale('log')
            ax.yaxis.set_major_locator(matplotlib.ticker.LogLocator(base=10, subs=(1.0, 2.0, 5.0)))
            ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f'{v:g}'))
            ax.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
            name = g if same_rules else f"{g}, {'any length' if rule == 'any_length' else 'at least 600 ms'}"
            ax.set_title(name, color=INK, fontsize=10, loc='left')
            ax.set_xlabel('Utterances in block', color=MUTED, fontsize=9)
        axes[i][0].set_ylabel('Blocks (log scale)', color=MUTED, fontsize=9)
    axes[0][1].legend(frameon=False, fontsize=8)
    save(fig, 'adults_per_block.png')

    fig, axes = _axes(plt, title='Block duration')
    bins = np.logspace(0, 3.5, 50)
    for ax, g in zip(axes[0], GROUPS):
        ax.hist(
            np.maximum(blocks['duration_s'][blocks['group'] == g], 1),
            bins=bins,
            color=BLUE,
            edgecolor='white',
            linewidth=0.5,
        )
        ax.set_xscale('log')
        ax.set_title(g, color=INK, fontsize=10, loc='left')
        ax.set_xlabel('Seconds (log scale)', color=MUTED, fontsize=9)
    axes[0][0].set_ylabel('Blocks', color=MUTED, fontsize=9)
    save(fig, 'block_duration.png')

    fig, axes = _axes(plt, title='FAN and MAN segment duration (last bin includes 10 s and longer)')
    for ax, g in zip(axes[0], GROUPS):
        for speaker, color in (('FAN', BLUE), ('MAN', ORANGE)):
            ax.step(HIST_BINS, hist[g, speaker], where='post', color=color, linewidth=2, label=speaker)
        ax.axvline(TARGET_SECONDS, color=INK, linewidth=1, linestyle='--')
        ax.text(TARGET_SECONDS + 0.1, ax.get_ylim()[1] * 0.92, '600 ms', color=INK, fontsize=8)
        ax.set_xlim(0, 5)
        ax.set_title(g, color=INK, fontsize=10, loc='left')
        ax.set_xlabel('Seconds (0 to 5 shown)', color=MUTED, fontsize=9)
    axes[0][0].set_ylabel('Segments', color=MUTED, fontsize=9)
    axes[0][1].legend(frameon=False, fontsize=8)
    save(fig, 'segment_duration.png')

    def series(g, rule, key):
        rows = [r for r in threshold_rows if r['scope'] == g and r['rule'] == rule and r['targets']]
        return [r['min_count'] for r in rows], [key(r) for r in rows]

    known = lambda r: r['pred_cds_share_of_known'] if r['pred_cds_share_of_known'] != '' else np.nan
    unknown = lambda r: r['pred_unknown'] / r['targets']
    same = all(
        series(g, 'any_length', known) == series(g, 'min_600ms', known)
        and series(g, 'any_length', unknown) == series(g, 'min_600ms', unknown)
        for g in GROUPS
    )
    title = 'Predicted CDS share of targets with a known register, by minimum block size'
    if same:
        title += '\nBoth counting rules give the same values'
    fig, axes = _axes(plt, title=title)
    lines = [('any_length', BLUE, 'CDS share of known' if same else 'CDS share of known, count any length')]
    if not same:
        lines.append(('min_600ms', ORANGE, 'CDS share of known, count 600 ms+'))
    for ax, g in zip(axes[0], GROUPS):
        for rule, color, name in lines:
            x, y = series(g, rule, known)
            ax.plot(x, y, color=color, linewidth=2, marker='o', markersize=5, label=name)
        x, y = series(g, 'any_length', unknown)
        ax.plot(
            x,
            y,
            color=MUTED,
            linewidth=1.5,
            linestyle='--',
            marker='o',
            markersize=4,
            label='Unknown register, share of all',
        )
        ax.set_ylim(0, 1)
        ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1))
        ax.set_xticks(THRESHOLDS)
        ax.set_title(g, color=INK, fontsize=10, loc='left')
        ax.set_xlabel('Minimum FAN + MAN utterances per block', color=MUTED, fontsize=9)
    axes[0][0].set_ylabel('Share of targets', color=MUTED, fontsize=9)
    axes[0][1].legend(frameon=False, fontsize=8)
    save(fig, 'cds_share_by_threshold.png')


def run(data, participants, out, jobs=1, progress=None):
    data, out = Path(data).resolve(), Path(out).resolve()
    if out == data or data in out.parents:
        raise ValueError('The output folder must be outside the data folder.')
    if out.exists() and any(out.iterdir()):
        raise ValueError(f'Output folder is not empty: {out}')
    out.mkdir(parents=True, exist_ok=True)
    families = read_participants(participants)
    missing_gs = sorted(GS_FAMILIES - set(families))
    if missing_gs:
        raise ValueError('Gold-standard families missing from the participant sheet: ' + ', '.join(missing_gs))
    files, notes = discover(data, families)
    started, errors = datetime.now(), []
    with open(out / 'blocks.csv', 'w', newline='', encoding='utf-8') as f:
        tables = Tables(data, f)
        for (group, family, path), result, error in scan_all(files, jobs, progress):
            if error:
                errors.append(f'{path}: {error}')
            else:
                tables.add(group, family, path, *result)
    recordings, family_rows, hist = tables.recordings, tables.family_rows(), tables.hist
    blocks = tables.blocks()
    threshold_rows = thresholds(blocks, recordings)
    write_csv(out / 'recordings.csv', recordings, RECORDING_FIELDS)
    write_csv(out / 'families.csv', family_rows, FAMILY_FIELDS)
    write_csv(out / 'thresholds.csv', threshold_rows)
    write_csv(
        out / 'segment_durations.csv',
        [
            dict(bin_start_s=round(b, 2), **{f'{g}_{s}': int(hist[g, s][i]) for g in GROUPS for s in ('FAN', 'MAN')})
            for i, b in enumerate(HIST_BINS)
        ],
    )
    if tables.n_blocks:
        plots(out, blocks, recordings, hist, threshold_rows)
    by_group = Counter(r['group'] for r in recordings)
    log = [
        f'Block statistics, ANVUREL {automation.VERSION}',
        f'Started {started:%Y-%m-%d %H:%M:%S}',
        f'Finished {datetime.now():%Y-%m-%d %H:%M:%S}',
        f'Data: {data}',
        f'Participants: {Path(participants).resolve()}',
        f'Families in scope: {len(family_rows)} '
        f"({', '.join(f'{g} {sum(f['group'] == g for f in family_rows)}' for g in GROUPS)})",
        f"Recordings read: {len(recordings)} ({', '.join(f'{g} {by_group[g]}' for g in GROUPS)})",
        f'Blocks: {tables.n_blocks}',
        f'Target minimum duration: {TARGET_SECONDS} s',
        'Gold-standard families: ' + ', '.join(sorted(GS_FAMILIES)),
        '',
        'Notes:',
    ] + (notes or ['none'])
    log += ['', f'Files that could not be read: {len(errors)}'] + errors
    (out / 'run_log.txt').write_text('\n'.join(log) + '\n', encoding='utf-8')
    return dict(
        blocks=tables.n_blocks, recordings=len(recordings), families=len(family_rows), errors=errors, notes=notes
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--data', required=True, help='Folder that holds the NH and HA folders (read only).')
    parser.add_argument('--participants', required=True, help='Participants.xlsx listing the in-scope families.')
    parser.add_argument('--out', required=True, help='New or empty output folder.')
    parser.add_argument(
        '--jobs',
        type=int,
        default=max(1, min(8, (os.cpu_count() or 2) - 1)),
        help='Files read in parallel (default: CPU count minus one, at most 8).',
    )
    args = parser.parse_args(argv)

    def progress(i, n, path):
        print(f'\r{i}/{n} {Path(path).name[:60]:<60}', end='', file=sys.stderr, flush=True)

    summary = run(args.data, args.participants, args.out, args.jobs, progress)
    print(
        f"\nRead {summary['recordings']} recordings from {summary['families']} families: "
        f"{summary['blocks']} blocks. Unreadable files: {len(summary['errors'])}. Output: {args.out}"
    )
    return 1 if summary['errors'] else 0


if __name__ == '__main__':
    sys.exit(main())
