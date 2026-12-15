"""Stage 1 block mode: find eligible conversational blocks and read their targets and audio.

A block is an ITS <Conversation>. A target is a segment by one of the settings' target speakers
(FAN and/or MAN, near field only) lasting at least target_min_seconds. A block is eligible when it has
at least block_min_targets targets; a family with fewer than fallback_if_eligible_below such blocks
uses block_min_targets_fallback instead. Recordings are only read.

Usage:
    python blocks.py --project D:\\path\\to\\stage1_project [--jobs 4]
"""

import argparse
import csv
import json
import os
import sys
import wave
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

import automation
import block_stats
import core
import stage1_settings

INDEX = 'blocks.csv'
FAMILIES = 'families.csv'
META = 'index.json'
EPS = 1e-6
FIELDS = [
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
    'fan_targets',
    'man_targets',
    'targets',
    'threshold',
    'threshold_rule',
    'its_path',
    'wav_path',
]
FAMILY_FIELDS = [
    'group',
    'family',
    'split',
    'recordings',
    'blocks_at_main_threshold',
    'threshold',
    'threshold_rule',
    'eligible_blocks',
    'targets',
]


def is_target(speaker, start, end, settings):
    return speaker in settings['target_speakers'] and end - start >= settings['target_min_seconds'] - EPS


def _blocks(path):
    """Yield (block_index, Conversation element, recording low, recording high) while streaming an ITS file.

    block_index counts Conversation and Pause elements inside processing recordings, as automation.read_its
    and block_stats.scan_its do, so block IDs agree across the scanner, the statistics and the review app.
    """
    current, counter = None, 0
    for event, e in ET.iterparse(path, events=('start', 'end')):
        name = automation.tag(e)
        if name == 'Recording':
            if event == 'start':
                current = dict(element=e, low=None)
            else:
                current = None
                e.clear()
        elif event == 'end' and name in ('Conversation', 'Pause') and current is not None:
            counter += 1
            if current['low'] is None:
                attrib = current['element'].attrib
                current.update(low=automation.seconds(attrib['startTime']), high=automation.seconds(attrib['endTime']))
            if name == 'Conversation':
                yield counter, e, current['low'], current['high']
            e.clear()


def segments(block, low, high):
    """Every timed segment of a block, in time order: talkers and context alike."""
    result = []
    for e in block:
        if automation.tag(e) != 'Segment' or 'startTime' not in e.attrib or 'endTime' not in e.attrib:
            continue
        a, b = automation.seconds(e.attrib['startTime']), automation.seconds(e.attrib['endTime'])
        if not (low - 0.01 <= a < b <= high + 0.01):
            raise ValueError('ITS segment does not use the expected absolute elapsed timeline.')
        result.append(dict(speaker=e.get('spkr', ''), start=a, end=b))
    return sorted(result, key=lambda s: (s['start'], s['end']))


def scan_recording(path, settings):
    """Block rows (all Conversations) of one ITS file with target counts."""
    recording_id, rows = Path(path).stem, []
    for index, block, low, high in _blocks(path):
        start, end = automation.seconds(block.attrib['startTime']), automation.seconds(block.attrib['endTime'])
        counts = Counter(
            s['speaker'] for s in segments(block, low, high) if is_target(s['speaker'], s['start'], s['end'], settings)
        )
        rows.append(
            dict(
                recording_id=recording_id,
                block_id=f"{recording_id}:{block.get('num', '')}",
                block_index=index,
                conversation_type=block.get('type', ''),
                start_s=round(start, 3),
                end_s=round(end, 3),
                duration_s=round(end - start, 3),
                fan_targets=counts['FAN'],
                man_targets=counts['MAN'],
                targets=counts['FAN'] + counts['MAN'],
            )
        )
    duplicates = [k for k, n in Counter(r['block_id'] for r in rows).items() if n > 1]
    if duplicates:
        raise ValueError(f'Duplicate Conversation num values, e.g. {duplicates[0]}')
    return rows


def _scan(item):
    group, family, path, settings = item
    try:
        return (group, family, path), scan_recording(path, settings), None
    except Exception as error:  # noqa: BLE001 - one broken file is reported; the scan continues
        return (group, family, path), None, f'{type(error).__name__}: {error}'


def wav_for(its):
    for candidate in (its.with_suffix('.wav'), its.with_suffix('.WAV')):
        if candidate.is_file():
            return candidate
    return None


def build_index(project, jobs=1, progress=None):
    """Scan the in-scope families and write blocks.csv, families.csv and index.json into the project."""
    project = Path(project).resolve()
    settings = stage1_settings.load(project)
    data = Path(settings['data_root']).resolve()
    if not data.is_dir():
        raise ValueError(f'Data folder not found: {data}')
    if project == data or data in project.parents:
        raise ValueError('Keep the Stage 1 project outside the data folder; recordings are read only.')
    if not settings['participants'] or not Path(settings['participants']).is_file():
        raise ValueError('Choose the participant sheet (Participants.xlsx) in the Stage 1 settings.')
    families = block_stats.read_participants(settings['participants'])
    gs = set(settings['gs_families'])
    notes = [f'Gold-standard family {f} is not in the participant sheet.' for f in sorted(gs - set(families))]
    files, scan_notes = block_stats.discover(data, families)
    notes += scan_notes
    items = [(g, f, p, settings) for g, f, p in files]
    if jobs > 1 and len(items) > 1:
        pool = ProcessPoolExecutor(max_workers=jobs)
        results = pool.map(_scan, items, chunksize=2)
    else:
        pool, results = None, map(_scan, items)
    rows, errors, recordings = [], [], Counter()
    low = min(settings['block_min_targets'], settings['block_min_targets_fallback'])
    try:
        for i, ((group, family, path), found, error) in enumerate(results, 1):
            if progress:
                progress(i, len(items), path)
            if error:
                errors.append(f'{path}: {error}')
                continue
            wav = wav_for(Path(path))
            if wav is None:
                notes.append(f'{Path(path).name}: no matching WAV; its blocks are skipped.')
                continue
            recordings[family] += 1
            split = 'GS' if family in gs else 'training'
            for row in found:
                if row['targets'] >= low:
                    rows.append(
                        dict(row, group=group, family=family, split=split, its_path=str(path), wav_path=str(wav))
                    )
    finally:
        if pool:
            pool.shutdown()
    by_family = defaultdict(list)
    for row in rows:
        by_family[row['family']].append(row)
    main, fallback, below = (
        settings[k] for k in ('block_min_targets', 'block_min_targets_fallback', 'fallback_if_eligible_below')
    )
    family_rows, eligible = [], []
    for family, group in sorted(families.items(), key=lambda x: (x[1], x[0])):
        if family not in recordings:
            continue
        found = by_family.get(family, [])
        at_main = sum(r['targets'] >= main for r in found)
        threshold, rule = (main, 'main') if at_main >= below else (fallback, 'fallback')
        chosen = [dict(r, threshold=threshold, threshold_rule=rule) for r in found if r['targets'] >= threshold]
        eligible += chosen
        family_rows.append(
            dict(
                group=group,
                family=family,
                split='GS' if family in gs else 'training',
                recordings=recordings[family],
                blocks_at_main_threshold=at_main,
                threshold=threshold,
                threshold_rule=rule,
                eligible_blocks=len(chosen),
                targets=sum(r['targets'] for r in chosen),
            )
        )
    eligible.sort(key=lambda r: (r['group'], r['family'], r['recording_id'], r['block_index']))
    _write_csv(project / INDEX, eligible, FIELDS)
    _write_csv(project / FAMILIES, family_rows, FAMILY_FIELDS)
    meta = dict(
        app_version=automation.VERSION,
        created_utc=datetime.now(timezone.utc).isoformat(),
        data_root=str(data),
        participants=str(Path(settings['participants']).resolve()),
        recordings=sum(recordings.values()),
        families=len(family_rows),
        eligible_blocks=len(eligible),
        fallback_families=sorted(f['family'] for f in family_rows if f['threshold_rule'] == 'fallback'),
        index_sha256=core.digest(project / INDEX),
        notes=notes,
        errors=errors,
        **stage1_settings.record(settings),
    )
    core.save_json(project / META, meta)
    return meta


def _write_csv(path, rows, fields):
    temp = path.with_name('.' + path.name + '.tmp')
    with temp.open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)
    temp.replace(path)


INTEGER_FIELDS = ('block_index', 'fan_targets', 'man_targets', 'targets', 'threshold')
FLOAT_FIELDS = ('start_s', 'end_s', 'duration_s')


def load_index(project):
    """Settings, index metadata and eligible block rows; refuses an index made under other settings."""
    project = Path(project)
    settings = stage1_settings.load(project)
    try:
        meta = json.loads((project / META).read_text(encoding='utf-8'))
    except FileNotFoundError:
        raise ValueError('This project has no block index yet. Choose Save settings and scan blocks.') from None
    if meta.get('settings_sha256') != stage1_settings.digest(settings):
        raise ValueError(
            'The Stage 1 settings changed after the last scan. Choose Save settings and scan blocks to update the block list.'
        )
    if core.digest(project / INDEX) != meta.get('index_sha256'):
        raise ValueError(f'{INDEX} changed after the scan. Choose Save settings and scan blocks to rebuild it.')
    with (project / INDEX).open(newline='', encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        row.update({k: int(row[k]) for k in INTEGER_FIELDS})
        row.update({k: float(row[k]) for k in FLOAT_FIELDS})
    return settings, meta, rows


def block_detail(row, settings):
    """All segments of one block, numbered, with targets marked. Context segments are shown, never coded."""
    for index, block, low, high in _blocks(row['its_path']):
        if index == row['block_index']:
            items = segments(block, low, high)
            if abs(automation.seconds(block.attrib['startTime']) - row['start_s']) > 0.01:
                raise ValueError('The ITS file changed since the scan. Choose Save settings and scan blocks again.')
            number = 0
            for s in items:
                s['duration'] = s['end'] - s['start']
                s['target'] = is_target(s['speaker'], s['start'], s['end'], settings)
                if s['target']:
                    number += 1
                s['target_number'] = number if s['target'] else None
            if number != row['targets']:
                raise ValueError('The ITS file changed since the scan. Choose Save settings and scan blocks again.')
            return items
    raise ValueError(f"Block {row['block_id']} was not found in {row['its_path']}.")


def recording_targets(its_path, settings, wanted=None):
    """Targets of many blocks of one recording in a single pass: {block_index: [target dicts]}."""
    result = {}
    for index, block, low, high in _blocks(its_path):
        if wanted is not None and index not in wanted:
            continue
        number, items = 0, []
        for s in segments(block, low, high):
            if is_target(s['speaker'], s['start'], s['end'], settings):
                number += 1
                items.append(dict(s, duration=s['end'] - s['start'], target=True, target_number=number))
        result[index] = items
    return result


def audio_span(wav, start, end):
    """Clamp a span to the recording and return it with the recording duration."""
    duration = core.audio_info(wav)['duration']
    a, b = max(0.0, start), min(duration, end)
    if b <= a:
        raise ValueError('This span lies outside the recording audio.')
    return a, b


def write_clip(wav, dest, start, end):
    """Copy a span of the original WAV to a playback file; the original is only read."""
    a, b = audio_span(wav, start, end)
    Path(dest).parent.mkdir(parents=True, exist_ok=True)
    return core.copy_audio(wav, dest, a, b)


def envelope(wav, start, end, points=1200):
    """Min and max sample values in up to `points` bins over a span, for drawing a waveform."""
    a, b = audio_span(wav, start, end)
    with wave.open(str(wav), 'rb') as w:
        rate, channels, width = w.getframerate(), w.getnchannels(), w.getsampwidth()
        if width != 2:
            return np.zeros(0), np.zeros(0)
        w.setpos(round(a * rate))
        x = np.frombuffer(w.readframes(round((b - a) * rate)), '<i2').astype(np.float32) / 32768
    if channels > 1:
        x = x[: len(x) // channels * channels].reshape(-1, channels).mean(axis=1)
    if not len(x):
        return np.zeros(0), np.zeros(0)
    edges = np.linspace(0, len(x), min(points, len(x)) + 1).astype(int)
    lo = np.minimum.reduceat(x, edges[:-1])
    hi = np.maximum.reduceat(x, edges[:-1])
    return lo, hi


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--project', required=True, help='Stage 1 project folder holding stage1_settings.json.')
    parser.add_argument('--jobs', type=int, default=max(1, min(8, (os.cpu_count() or 2) - 1)))
    args = parser.parse_args(argv)
    meta = build_index(
        args.project,
        args.jobs,
        lambda i, n, p: print(f'\r{i}/{n} {Path(p).name[:60]:<60}', end='', file=sys.stderr, flush=True),
    )
    print(
        f"\n{meta['eligible_blocks']} eligible blocks in {meta['families']} families "
        f"({len(meta['fallback_families'])} on the fallback threshold). Unreadable files: {len(meta['errors'])}."
    )
    return 1 if meta['errors'] else 0


if __name__ == '__main__':
    sys.exit(main())
