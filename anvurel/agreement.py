"""Stage 1 agreement among coders and the majority (consensus) export.

Per dimension (speaker, register, addressee, boundary in 4-code and 3-code views, and the combined
speaker-register pair): raw agreement, Cohen's kappa for each coder pair, Fleiss' kappa for items coded
by exactly coders_per_block coders, and confusion matrices of LENA speaker and rule-based suggestions
against the human majority, separately for blind and assisted coding. Kappa is reported, not used as a
pass or fail rule. Every individual vote is kept in the export.

Usage:
    python agreement.py --project FOLDER [--out FOLDER]
"""

import argparse
import csv
import itertools
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import automation
import core
import stage1_labels
import stage1_settings

DIMENSIONS = ('speaker', 'register', 'addressee', 'boundary', 'boundary_3code', 'speaker_register')
COMPARISONS = (('lena_speaker', 'speaker'), ('predicted_register', 'register'), ('predicted_addressee', 'addressee'))


DIMENSION_NAMES = {
    'speaker': 'Speaker',
    'register': 'Register (CDS/ADS)',
    'addressee': 'Addressee',
    'boundary': 'Boundary (4 codes)',
    'boundary_3code': 'Boundary (3 codes)',
    'speaker_register': 'Speaker and register',
}
BANDS = (
    (0.0, 'Poor'),
    (0.20, 'Slight'),
    (0.40, 'Fair'),
    (0.60, 'Moderate'),
    (0.80, 'Substantial'),
    (1.0, 'Almost perfect'),
)


def kappa_band(kappa):
    """Landis and Koch (1977) label for a kappa; a convention for reading, not a pass mark."""
    if kappa is None or kappa == '':
        return 'Not enough data'
    kappa = float(kappa)
    if kappa < 0:
        return 'Poor'
    for upper, name in BANDS[1:]:
        if kappa <= upper:
            return name
    return BANDS[-1][1]


def value(record, dimension):
    if dimension == 'speaker_register':
        return f"{record['speaker']}-{record['register']}"
    return record[dimension] or None  # an empty optional addressee is missing, not a category


def cohen_kappa(pairs):
    """Cohen's kappa for a list of (a, b) labels. None when undefined (no items, or one category only)."""
    if not pairs:
        return None
    n = len(pairs)
    observed = sum(a == b for a, b in pairs) / n
    left, right = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    expected = sum(left[c] * right[c] for c in set(left) | set(right)) / (n * n)
    return None if expected == 1 else (observed - expected) / (1 - expected)


def fleiss_kappa(items):
    """Fleiss' kappa for a list of label lists, each with the same number of raters (at least 2)."""
    if not items:
        return None
    raters = len(items[0])
    if raters < 2 or any(len(i) != raters for i in items):
        raise ValueError('Fleiss kappa needs the same number of raters (at least 2) for every item.')
    categories = sorted({c for i in items for c in i})
    counts = [Counter(i) for i in items]
    n = len(items)
    p_items = [(sum(c[k] ** 2 for k in categories) - raters) / (raters * (raters - 1)) for c in counts]
    p_bar = sum(p_items) / n
    p_cat = [sum(c[k] for c in counts) / (n * raters) for k in categories]
    p_e = sum(p * p for p in p_cat)
    return None if p_e == 1 else (p_bar - p_e) / (1 - p_e)


def majority(votes):
    """The value chosen by at least two coders and more than any other value, else None."""
    counts = Counter(v for v in votes if v is not None).most_common()
    if not counts or counts[0][1] < 2 or (len(counts) > 1 and counts[1][1] == counts[0][1]):
        return None
    return counts[0][0]


def collect(project, settings):
    by_item = defaultdict(dict)
    for record in stage1_labels.all_current(project, settings):
        by_item[record['utterance_id']][record['coder']] = record
    return by_item


def _round(x):
    return '' if x is None else round(x, 4)


def report(project, out=None):
    project = Path(project).resolve()
    settings = stage1_settings.load(project)
    by_item = collect(project, settings)
    if not by_item:
        raise ValueError('No labels have been submitted in this project yet.')
    out = Path(out) if out else project / 'reports' / ('agreement_' + datetime.now().strftime('%Y%m%d_%H%M%S'))
    out.mkdir(parents=True, exist_ok=False)
    k = settings['coders_per_block']
    metrics = []
    for mode in ('all', 'blind', 'assisted'):
        items = {
            u: {c: r for c, r in coders.items() if mode == 'all' or r['mode'] == mode} for u, coders in by_item.items()
        }
        items = {u: c for u, c in items.items() if len(c) >= 2}
        for dim in DIMENSIONS:
            labelled = {
                u: {c: value(r, dim) for c, r in coders.items() if value(r, dim) is not None}
                for u, coders in items.items()
            }
            labelled = {u: c for u, c in labelled.items() if len(c) >= 2}
            pair_votes = defaultdict(list)
            for coders in labelled.values():
                for a, b in itertools.combinations(sorted(coders), 2):
                    pair_votes[a, b].append((coders[a], coders[b]))
            all_pairs = [p for v in pair_votes.values() for p in v]
            full = [list(c.values()) for c in labelled.values() if len(c) == k]
            cohen = {f'{a}-{b}': cohen_kappa(v) for (a, b), v in sorted(pair_votes.items())}
            defined = [x for x in cohen.values() if x is not None]
            metrics.append(
                dict(
                    mode=mode,
                    dimension=dim,
                    items=len(labelled),
                    all_agree=_round(sum(len(set(c.values())) == 1 for c in labelled.values()) / len(labelled))
                    if labelled
                    else '',
                    pairwise_agreement=_round(sum(a == b for a, b in all_pairs) / len(all_pairs)) if all_pairs else '',
                    fleiss_items=len(full),
                    fleiss_kappa=_round(fleiss_kappa(full)) if full else '',
                    mean_cohen_kappa=_round(sum(defined) / len(defined)) if defined else '',
                    cohen_kappa_by_pair=json.dumps({p: _round(x) for p, x in cohen.items()}),
                )
            )
    write(out / 'agreement.csv', metrics)
    consensus, votes = [], []
    held = {
        r['block_id'] for coders in by_item.values() for r in coders.values() if r['confidentiality'] == 'sensitive'
    }
    for _utterance, coders in sorted(by_item.items()):
        first = next(iter(coders.values()))
        row = {
            k2: first[k2]
            for k2 in (
                'group',
                'family',
                'split',
                'recording_id',
                'block_id',
                'target_number',
                'utterance_id',
                'start_s',
                'end_s',
                'duration_s',
                'lena_speaker',
                'predicted_register',
                'predicted_addressee',
            )
        }
        row['coders'] = ' '.join(sorted(coders))
        row['modes'] = ' '.join(sorted({r['mode'] for r in coders.values()}))
        for dim in DIMENSIONS:
            row[f'majority_{dim}'] = majority([value(r, dim) for r in coders.values()]) or ''
        confidentiality = [r['confidentiality'] for r in coders.values()]
        row['confidentiality_flag'] = (
            'sensitive' if 'sensitive' in confidentiality else 'uncertain' if 'uncertain' in confidentiality else ''
        )
        row['held_for_review'] = row['confidentiality_flag'] != '' or row['block_id'] in held
        row['gs_included'] = (
            row['split'] == 'GS'
            and len(coders) >= 2
            and row['majority_speaker'] != ''
            and row['majority_register'] != ''
            and row['majority_speaker_register'] != ''
            and not row['held_for_review']
        )
        consensus.append(row)
        for _coder, r in sorted(coders.items()):
            votes.append(
                {
                    k2: r[k2]
                    for k2 in (
                        'utterance_id',
                        'coder',
                        'mode',
                        'speaker',
                        'speaker_junk_reason',
                        'register',
                        'register_junk_reason',
                        'addressee',
                        'boundary',
                        'boundary_3code',
                        'confidentiality',
                        'seconds_spent',
                        'record_id',
                        'utc',
                    )
                }
                | dict(boundary_reasons=' '.join(r['boundary_reasons']))
            )
    write(out / 'majority.csv', consensus)
    write(out / 'votes.csv', votes)
    confusion = []
    for mode in ('all', 'blind', 'assisted'):
        for source, dim in COMPARISONS:
            table = Counter()
            for row in consensus:
                if mode != 'all' and mode not in row['modes'].split():
                    continue
                if row[f'majority_{dim}']:
                    table[row[source], row[f'majority_{dim}']] += 1
            confusion += [
                dict(mode=mode, comparison=f'{source} vs majority {dim}', predicted=a, human=b, count=n)
                for (a, b), n in sorted(table.items())
            ]
    write(out / 'confusion.csv', confusion)
    summary = dict(
        app_version=automation.VERSION,
        created_utc=datetime.now(timezone.utc).isoformat(),
        utterances=len(consensus),
        votes=len(votes),
        gs_included=sum(r['gs_included'] for r in consensus),
        gs_excluded_no_majority=sum(
            r['split'] == 'GS' and not r['gs_included'] and not r['held_for_review'] for r in consensus
        ),
        held_for_review=sum(r['held_for_review'] for r in consensus),
        kappa_target_speaker_register=settings['kappa_target_speaker_register'],
        **stage1_settings.record(settings),
    )
    core.save_json(out / 'report.json', summary)
    return out, summary, metrics


def write(path, rows):
    if not rows:
        path.write_text('', encoding='utf-8')
        return
    with path.open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--project', required=True)
    parser.add_argument('--out')
    args = parser.parse_args(argv)
    out, summary, _ = report(args.project, args.out)
    print(
        f"{summary['utterances']} utterances, {summary['votes']} votes, {summary['gs_included']} in the GS. Report: {out}"
    )
    return 0


if __name__ == '__main__':
    sys.exit(main())
