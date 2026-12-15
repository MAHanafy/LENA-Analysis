"""Stage 1 sampling and coder assignment, reproducible from the project's seed.

Selects gold-standard (GS) targets per cell (NH-FAN, NH-MAN, HA-FAN, HA-MAN) with per-family and
per-block caps, a pilot set from a few training families and a practice set from other training
families. GS and pilot blocks each go to coders_per_block coders, balancing workload, pair overlap and
family spread; practice blocks go to every coder. A share of GS and pilot blocks is marked for the
supervisor's check. Everything is written to assignment.json and selection_manifest.csv.

Usage:
    python assignment.py --project FOLDER --create
    python assignment.py --project FOLDER --reassign C04
"""

import argparse
import csv
import itertools
import json
import random
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import automation
import blocks
import core
import stage1_labels
import stage1_settings

FILE_NAME = 'assignment.json'
MANIFEST = 'selection_manifest.csv'
GROUPS = ('NH', 'HA')
SPEAKERS = ('FAN', 'MAN')


def _targets_by_block(rows, settings):
    """{block_id: [targets]} for the given rows, reading each recording once."""
    wanted = defaultdict(set)
    for row in rows:
        wanted[row['its_path']].add(row['block_index'])
    found = {}
    for its, indices in sorted(wanted.items()):
        per_block = blocks.recording_targets(its, settings, indices)
        for row in rows:
            if row['its_path'] == its:
                found[row['block_id']] = per_block.get(row['block_index'], [])
    return found


def _interleave(groups, rng):
    """Shuffle each list, then take one item from each list in turn (spreads picks across sessions)."""
    lists = [list(g) for g in groups]
    for g in lists:
        rng.shuffle(g)
    rng.shuffle(lists)
    result = []
    while any(lists):
        for g in lists:
            if g:
                result.append(g.pop())
    return result


def sample_gs(rows, targets, settings, rng):
    """GS targets per cell with caps. Returns (picks, shortfall notes)."""
    per_block = Counter()
    picks, notes = [], []
    gs_rows = {r['block_id']: r for r in rows if r['split'] == 'GS'}
    for group, speaker in itertools.product(GROUPS, SPEAKERS):
        by_family = defaultdict(lambda: defaultdict(list))
        for block_id, row in gs_rows.items():
            if row['group'] != group:
                continue
            for t in targets.get(block_id, []):
                if t['speaker'] == speaker:
                    by_family[row['family']][row['recording_id']].append((block_id, t['target_number']))
        queues = {f: _interleave(recs.values(), rng) for f, recs in by_family.items()}
        families = sorted(queues)
        rng.shuffle(families)
        taken, need = Counter(), settings['gs_targets_per_cell']
        cell = []
        while len(cell) < need:
            progress = False
            for family in families:
                if len(cell) >= need:
                    break
                queue = queues[family]
                while queue and taken[family] < settings['gs_cap_per_family_cell']:
                    block_id, number = queue.pop()
                    if per_block[block_id] < settings['gs_max_targets_per_block']:
                        per_block[block_id] += 1
                        taken[family] += 1
                        cell.append(
                            dict(block_id=block_id, target_number=number, cell=f'{group}-{speaker}', family=family)
                        )
                        progress = True
                        break
            if not progress:
                break
        if len(cell) < need:
            notes.append(f'{group}-{speaker}: {len(cell)} of {need} GS targets available under the caps.')
        picks += cell
    return picks, notes


def _whole_blocks(rows, family_order, need, rng, targets):
    """Whole blocks from the given families, in turn, until at least `need` targets are included."""
    queues = {
        f: _interleave(
            [
                [r for r in rows if r['family'] == f and r['recording_id'] == rec]
                for rec in sorted({r['recording_id'] for r in rows if r['family'] == f})
            ],
            rng,
        )
        for f in family_order
    }
    chosen, total = [], 0
    while total < need and any(queues.values()):
        for f in family_order:
            if queues[f] and total < need:
                row = queues[f].pop()
                chosen.append(row)
                total += len(targets[row['block_id']])
    return chosen, total


def _choose_coders(coders, k, load, pairs, family_load, family, rng):
    best, best_key = None, None
    for combo in itertools.combinations(coders, k):
        key = (
            sum(load[c] for c in combo),
            sum(pairs[frozenset(p)] for p in itertools.combinations(combo, 2)),
            sum(family_load[c, family] for c in combo),
            rng.random(),
        )
        if best_key is None or key < best_key:
            best, best_key = combo, key
    return list(best)


def create(project):
    project = Path(project).resolve()
    settings, meta, rows = blocks.load_index(project)
    if (project / FILE_NAME).exists():
        raise ValueError(f'{FILE_NAME} already exists. Assignments are made once; use --reassign for coder changes.')
    if settings['seed'] is None:
        raise ValueError('Set a seed in the Stage 1 settings before sampling.')
    rng = random.Random(settings['seed'])
    gs_rows = [r for r in rows if r['split'] == 'GS']
    training = [r for r in rows if r['split'] == 'training']
    targets = _targets_by_block(gs_rows, settings)
    gs, notes = sample_gs(rows, targets, settings, rng)
    families = sorted({r['family'] for r in training})
    rng.shuffle(families)
    pilot_families = sorted(families[: settings['pilot_families']])
    practice_families = families[settings['pilot_families'] :]
    pilot_rows = [r for r in training if r['family'] in pilot_families]
    practice_rows = [r for r in training if r['family'] in practice_families]
    targets.update(_targets_by_block(pilot_rows + practice_rows, settings))
    pilot, pilot_n = _whole_blocks(pilot_rows, pilot_families, settings['pilot_targets'], rng, targets)
    practice, practice_n = _whole_blocks(
        practice_rows, sorted(practice_families), settings['practice_targets'], rng, targets
    )
    for name, n, need in (
        ('pilot', pilot_n, settings['pilot_targets']),
        ('practice', practice_n, settings['practice_targets']),
    ):
        if n < need:
            notes.append(f'{name}: {n} of {need} targets available.')
    by_id = {r['block_id']: r for r in rows}
    gs_blocks = defaultdict(list)
    for pick in gs:
        gs_blocks[pick['block_id']].append(pick['target_number'])
    units = [dict(block_id=b, set='gs', targets=sorted(n)) for b, n in sorted(gs_blocks.items())]
    units += [
        dict(block_id=r['block_id'], set='pilot', targets=[t['target_number'] for t in targets[r['block_id']]])
        for r in pilot
    ]
    rng.shuffle(units)
    coders, k = settings['coders'], settings['coders_per_block']
    load, pairs, family_load = Counter(), Counter(), Counter()
    assignments = {c: [] for c in coders}
    pilot_modes = Counter()
    for unit in units:
        family = by_id[unit['block_id']]['family']
        chosen = _choose_coders(coders, k, load, pairs, family_load, family, rng)
        unit['coders'] = chosen
        for c in chosen:
            load[c] += len(unit['targets'])
            family_load[c, family] += 1
            if unit['set'] == 'gs':
                mode = 'blind'
            else:  # pilot: alternate per coder so half of each coder's pilot blocks are blind
                mode = ('blind', 'assisted')[pilot_modes[c] % 2]
                pilot_modes[c] += 1
            assignments[c].append(dict(block_id=unit['block_id'], set=unit['set'], mode=mode, targets=unit['targets']))
        for pair in itertools.combinations(chosen, 2):
            pairs[frozenset(pair)] += 1
    for r in practice:
        for c in coders:
            assignments[c].append(
                dict(
                    block_id=r['block_id'],
                    set='practice',
                    mode='assisted',
                    targets=[t['target_number'] for t in targets[r['block_id']]],
                )
            )
    for c in coders:
        rng.shuffle(assignments[c])
        # practice first, so coders train before production blocks
        assignments[c].sort(key=lambda a: a['set'] != 'practice')
    checks = sorted(
        rng.sample([u['block_id'] for u in units], round(len(units) * settings['supervisor_check_fraction']))
    )
    data = dict(
        version=1,
        app_version=automation.VERSION,
        created_utc=datetime.now(timezone.utc).isoformat(),
        seed=settings['seed'],
        index_sha256=meta['index_sha256'],
        **stage1_settings.record(settings),
        pilot_families=pilot_families,
        practice_families=sorted(practice_families),
        gs_targets=gs,
        units=units,
        assignments=assignments,
        supervisor_checks=checks,
        notes=notes,
        changes=[],
    )
    core.save_json(project / FILE_NAME, data)
    write_manifest(project, data, by_id)
    return data


def write_manifest(project, data, by_id):
    rows = []
    for unit in data['units']:
        r = by_id[unit['block_id']]
        for n in unit['targets']:
            rows.append(
                dict(
                    set=unit['set'],
                    group=r['group'],
                    family=r['family'],
                    split=r['split'],
                    recording_id=r['recording_id'],
                    block_id=unit['block_id'],
                    target_number=n,
                    utterance_id=f"{unit['block_id']}:{n}",
                    coders=' '.join(unit['coders']),
                    supervisor_check=unit['block_id'] in data['supervisor_checks'],
                )
            )
    seen = set()
    for _coder, items in data['assignments'].items():
        for a in items:
            if a['set'] == 'practice' and a['block_id'] not in seen:
                seen.add(a['block_id'])
                r = by_id[a['block_id']]
                rows += [
                    dict(
                        set='practice',
                        group=r['group'],
                        family=r['family'],
                        split=r['split'],
                        recording_id=r['recording_id'],
                        block_id=a['block_id'],
                        target_number=n,
                        utterance_id=f"{a['block_id']}:{n}",
                        coders='all',
                        supervisor_check=False,
                    )
                    for n in a['targets']
                ]
    fields = [
        'set',
        'group',
        'family',
        'split',
        'recording_id',
        'block_id',
        'target_number',
        'utterance_id',
        'coders',
        'supervisor_check',
    ]
    with (Path(project) / MANIFEST).open('w', newline='', encoding='utf-8') as f:
        f.write(
            f"# seed={data['seed']} settings_sha256={data['settings_sha256']} created_utc={data['created_utc']}"
            f" threshold={data['settings']['block_min_targets']} fallback={data['settings']['block_min_targets_fallback']}\n"
        )
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def load(project):
    path = Path(project) / FILE_NAME
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding='utf-8'))
    settings = stage1_settings.load(project)
    if data.get('settings_sha256') != stage1_settings.digest(settings):
        raise ValueError(
            'The Stage 1 settings changed after the assignment was made. Restore them, or start a new project.'
        )
    return data


def reassign(project, leaving):
    """Give a departing coder's unfinished production blocks to coders not already on each block."""
    project = Path(project)
    data = load(project)
    if data is None:
        raise ValueError('This project has no assignment yet.')
    if leaving not in data['assignments']:
        raise ValueError(f'{leaving} has no assignments.')
    done = stage1_labels.current(stage1_labels.read(project, leaving))
    rng = random.Random(f"{data['seed']}:{leaving}:{len(data['changes'])}")
    load_now = Counter(
        {c: sum(len(a['targets']) for a in items) for c, items in data['assignments'].items() if c != leaving}
    )
    moved, kept = [], []
    for a in data['assignments'][leaving]:
        finished = all((a['block_id'], n) in done for n in a['targets'])
        if finished or a['set'] == 'practice':
            kept.append(a)
            continue
        unit = next(u for u in data['units'] if u['block_id'] == a['block_id'])
        options = [c for c in data['assignments'] if c != leaving and c not in unit['coders']]
        if not options:
            raise ValueError(f"No coder is free to take {a['block_id']}.")
        target = min(options, key=lambda c: (load_now[c], rng.random()))
        load_now[target] += len(a['targets'])
        unit['coders'] = [target if c == leaving else c for c in unit['coders']]
        data['assignments'][target].append(dict(a))
        moved.append((a['block_id'], target))
    data['assignments'][leaving] = kept
    data['changes'].append(
        dict(
            utc=datetime.now(timezone.utc).isoformat(),
            action='reassign',
            coder=leaving,
            moved=[dict(block_id=b, to=c) for b, c in moved],
        )
    )
    core.save_json(project / FILE_NAME, data)
    _, _, rows = blocks.load_index(project)
    write_manifest(project, data, {r['block_id']: r for r in rows})
    return moved


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--project', required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--create', action='store_true')
    group.add_argument('--reassign', metavar='CODER')
    args = parser.parse_args(argv)
    if args.create:
        data = create(args.project)
        print(
            f"{len(data['gs_targets'])} GS targets, {len(data['units'])} blocks for {len(data['assignments'])} coders. "
            + ' '.join(data['notes'])
        )
    else:
        print(f'{len(reassign(args.project, args.reassign))} blocks moved.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
