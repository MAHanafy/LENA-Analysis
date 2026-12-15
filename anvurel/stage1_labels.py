"""Stage 1 coding scheme: field values, validation, append-only label storage and review queues.

Each coder's labels are appended to labels/<coder>.jsonl in the project; nothing is rewritten. A new
submission for the same target supersedes the earlier one, and both stay in the file. Original LENA
labels and times are stored alongside the human fields and are never changed.
"""

import json
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import automation
import blocks
import stage1_settings

SPEAKER = ('FAN', 'MAN', 'JUNK')
REGISTER = ('CDS', 'ADS', 'JUNK')
JUNK_REASONS = ('child_voice', 'tv_media', 'overlapping_adults', 'non_speech', 'muffled_unclear', 'non_english')
ADDRESSEE = ('child', 'adult', 'pet', 'self', 'unclear')
BOUNDARY = ('B0', 'B1', 'B2', 'B3')
BOUNDARY_REASONS = (
    'truncated_start',
    'truncated_end',
    'excess_silence',
    'second_speaker',
    'mixed_register',
    'noise',
    'fragment',
)
CONFIDENTIALITY = ('non_sensitive', 'sensitive', 'uncertain')
FIELDS = (
    'speaker',
    'speaker_junk_reason',
    'register',
    'register_junk_reason',
    'addressee',
    'boundary',
    'boundary_reasons',
    'confidentiality',
    'notes',
)
MODES = ('blind', 'assisted')
LABEL_DIR = 'labels'


def three_code(boundary):
    """Three-code boundary view: B2 and B3 merge into B2."""
    return 'B2' if boundary in ('B2', 'B3') else boundary


def mode_for(row):
    """Gold-standard blocks are coded blind, training blocks assisted (pilot assignments override this)."""
    return 'blind' if row['split'] == 'GS' else 'assisted'


def blank():
    return dict(
        speaker='',
        speaker_junk_reason='',
        register='',
        register_junk_reason='',
        addressee='',
        boundary='',
        boundary_reasons=[],
        confidentiality='',
        notes='',
    )


def problems(values, split):
    """Everything still missing or inconsistent, in form order, as short phrases."""
    found = []
    if values['speaker'] not in SPEAKER:
        found.append('speaker')
    elif values['speaker'] == 'JUNK' and values['speaker_junk_reason'] not in JUNK_REASONS:
        found.append('speaker junk reason')
    if values['register'] not in REGISTER:
        found.append('register')
    elif values['register'] == 'JUNK' and values['register_junk_reason'] not in JUNK_REASONS:
        found.append('register junk reason')
    if values['addressee'] not in ADDRESSEE + ('',) or (split == 'GS' and not values['addressee']):
        found.append('addressee (required for gold-standard blocks)' if split == 'GS' else 'addressee')
    if values['boundary'] not in BOUNDARY:
        found.append('boundary code')
    reasons = values['boundary_reasons']
    if (
        not isinstance(reasons, list)
        or any(r not in BOUNDARY_REASONS for r in reasons)
        or len(set(reasons)) != len(reasons)
    ):
        found.append('boundary reasons')
    elif values['boundary'] in ('B1', 'B2', 'B3') and not reasons:
        found.append(f"a boundary reason for {values['boundary']}")
    if values['confidentiality'] not in CONFIDENTIALITY:
        found.append('confidentiality')
    if not isinstance(values['notes'], str) or len(values['notes']) > 2000:
        found.append('notes (at most 2000 characters)')
    return found


def clean(values):
    """Drop junk reasons and boundary reasons that do not apply, so stored records stay unambiguous."""
    value = dict(values)
    if value['speaker'] != 'JUNK':
        value['speaker_junk_reason'] = ''
    if value['register'] != 'JUNK':
        value['register_junk_reason'] = ''
    if value['boundary'] == 'B0':
        value['boundary_reasons'] = []
    value['notes'] = value['notes'].strip()
    return value


def predictions(row):
    """LENA-turn suggestions for the targets of one block, keyed by target number."""
    for index, block, low, high in blocks._blocks(row['its_path']):
        if index != row['block_index']:
            continue
        segments = automation.block_segments(block, 0, index, low, high)  # ids only need to be unique here
        labels = automation.interaction_suggestions(segments)
        return {
            (round(s['start'], 3), round(s['end'], 3), s['speaker']): labels[s['id']]
            for s in segments
            if s['speaker'] in ('FAN', 'MAN')
        }
    raise ValueError(f"Block {row['block_id']} was not found in {row['its_path']}.")


def suggestion_for(target, table):
    found = table.get((round(target['start'], 3), round(target['end'], 3), target['speaker']))
    if not found:
        return dict(register='unknown', addressee='unknown', reason='no suggestion')
    tail = found['label'].rsplit('-', 1)[-1]
    register = tail if tail in ('CDS', 'ADS') else 'unknown'
    addressee = {'CDS': 'child', 'ADS': 'adult'}.get(register, 'unknown')
    return dict(register=register, addressee=addressee, reason=found.get('reason', ''))


def _path(project, coder):
    return Path(project) / LABEL_DIR / f'{coder}.jsonl'


def read(project, coder):
    path = _path(project, coder)
    if not path.exists():
        return []
    records = []
    for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
        if line.strip():
            try:
                records.append(json.loads(line))
            except ValueError:
                raise ValueError(
                    f'{path.name} line {number} is damaged. Restore it from backup before coding.'
                ) from None
    return records


def current(records):
    """Latest record per (block, target)."""
    latest = {}
    for r in records:
        latest[(r['block_id'], r['target_number'])] = r
    return latest


def submit(project, settings, coder, row, target, values, mode, suggestion, seconds_spent):
    """Validate and append one label record. Returns the stored record."""
    if coder not in settings['coders']:
        raise ValueError(f'{coder} is not in the coder roster.')
    if mode not in MODES:
        raise ValueError('Mode must be blind or assisted.')
    if not target.get('target'):
        raise ValueError('Context segments are not coded.')
    missing = problems(values, row['split'])
    if missing:
        raise ValueError('Cannot submit yet. Missing or invalid: ' + ', '.join(missing) + '.')
    values = clean(values)
    previous = current(read(project, coder)).get((row['block_id'], target['target_number']))
    record = dict(
        record_id=uuid.uuid4().hex,
        utc=datetime.now(timezone.utc).isoformat(),
        coder=coder,
        mode=mode,
        group=row['group'],
        family=row['family'],
        split=row['split'],
        recording_id=row['recording_id'],
        block_id=row['block_id'],
        target_number=target['target_number'],
        utterance_id=f"{row['block_id']}:{target['target_number']}",
        start_s=round(target['start'], 3),
        end_s=round(target['end'], 3),
        duration_s=round(target['end'] - target['start'], 3),
        lena_speaker=target['speaker'],
        predicted_register=suggestion['register'],
        predicted_addressee=suggestion['addressee'],
        prediction_reason=suggestion['reason'],
        **values,
        boundary_3code=three_code(values['boundary']),
        seconds_spent=round(max(0.0, float(seconds_spent)), 1),
        supersedes=previous['record_id'] if previous else None,
        settings_sha256=stage1_settings.digest(settings),
        app_version=automation.VERSION,
    )
    path = _path(project, coder)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a', encoding='utf-8', newline='\n') as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + '\n')
        stream.flush()
        os.fsync(stream.fileno())
    return record


def all_current(project, settings):
    result = []
    for coder in settings['coders']:
        result.extend(current(read(project, coder)).values())
    return result


def review_queue(project, settings):
    """Utterances marked sensitive or uncertain, and the blocks they flag, for the supervisor."""
    items = [r for r in all_current(project, settings) if r['confidentiality'] in ('sensitive', 'uncertain')]
    flagged = sorted({r['block_id'] for r in items if r['confidentiality'] == 'sensitive'})
    return sorted(
        items, key=lambda r: (r['confidentiality'] != 'sensitive', r['block_id'], r['target_number'])
    ), flagged


def correction_queue(project, settings):
    """Utterances coded B2 (correctable boundary) for the correction reviewer."""
    return sorted(
        (r for r in all_current(project, settings) if r['boundary'] == 'B2'),
        key=lambda r: (r['block_id'], r['target_number'], r['coder']),
    )


class Timer:
    """Seconds spent on the current target, counted from when it was shown."""

    def __init__(self):
        self.started = None

    def start(self):
        self.started = time.monotonic()

    def elapsed(self):
        return 0.0 if self.started is None else time.monotonic() - self.started
