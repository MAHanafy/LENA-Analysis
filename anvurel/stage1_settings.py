"""Stage 1 project settings: one JSON file that holds every sampling, coding and assignment rule.

Every manifest and export copies the settings and their SHA-256, so each output records the rules it
was made with. Unknown keys and inconsistent values are rejected on load.
"""

import copy
import hashlib
import json
from pathlib import Path

import block_stats

FILE_NAME = 'stage1_settings.json'
SCHEMA = 1

DEFAULTS = {
    'schema': SCHEMA,
    'data_root': r'F:\SynologyDrive\LENA Project\Cougar_union',
    'participants': '',
    'gs_families': sorted(block_stats.GS_FAMILIES),
    'target_speakers': ['FAN', 'MAN'],
    'target_min_seconds': 0.6,
    'block_min_targets': 10,
    'block_min_targets_fallback': 5,
    'fallback_if_eligible_below': 20,
    'pause_refinement': False,
    'context_seconds': 2.0,
    'coders': [f'C{i:02d}' for i in range(1, 7)],
    'correction_reviewer': 'R01',
    'supervisor': 'S01',
    'coders_per_block': 3,
    'supervisor_check_fraction': 0.2,
    'gs_total_targets': 600,
    'gs_targets_per_cell': 150,
    'gs_cap_per_family_cell': 30,
    'gs_max_targets_per_block': 2,
    'pilot_targets': 300,
    'practice_targets': 300,
    'pilot_families': 3,
    'kappa_target_speaker_register': 0.75,
    'seed': None,
}

INTEGERS = (
    'block_min_targets',
    'block_min_targets_fallback',
    'fallback_if_eligible_below',
    'coders_per_block',
    'gs_total_targets',
    'gs_targets_per_cell',
    'gs_cap_per_family_cell',
    'gs_max_targets_per_block',
    'pilot_targets',
    'practice_targets',
    'pilot_families',
)
FRACTIONS = ('supervisor_check_fraction', 'kappa_target_speaker_register')
ADULT_TARGETS = ('FAN', 'MAN')
GS_CELLS = 4  # NH-FAN, NH-MAN, HA-FAN, HA-MAN


def defaults(seed=None):
    value = copy.deepcopy(DEFAULTS)
    value['seed'] = seed
    return value


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate(value):
    """Return a checked copy of a settings dict, or raise ValueError naming every problem."""
    if not isinstance(value, dict):
        raise ValueError('Stage 1 settings must be a JSON object.')
    problems = []
    unknown = sorted(set(value) - set(DEFAULTS))
    missing = sorted(set(DEFAULTS) - set(value))
    if unknown:
        problems.append('unknown settings: ' + ', '.join(unknown))
    if missing:
        problems.append('missing settings: ' + ', '.join(missing))
    if problems:
        raise ValueError('Stage 1 settings: ' + '; '.join(problems) + '.')
    if value['schema'] != SCHEMA:
        problems.append(f'schema must be {SCHEMA}')
    for key in ('data_root', 'participants', 'correction_reviewer', 'supervisor'):
        if not isinstance(value[key], str):
            problems.append(f'{key} must be text')
    for key in INTEGERS:
        if not isinstance(value[key], int) or isinstance(value[key], bool) or value[key] < 1:
            problems.append(f'{key} must be a whole number of at least 1')
    for key in FRACTIONS:
        if not _number(value[key]) or not 0 <= value[key] <= 1:
            problems.append(f'{key} must be between 0 and 1')
    for key in ('target_min_seconds', 'context_seconds'):
        if not _number(value[key]) or not 0 <= value[key] <= 60:
            problems.append(f'{key} must be a number of seconds from 0 to 60')
    if value['pause_refinement'] is not False:
        problems.append('pause_refinement must stay false in Stage 1')
    speakers = value['target_speakers']
    if (
        not isinstance(speakers, list)
        or not speakers
        or any(s not in ADULT_TARGETS for s in speakers)
        or len(set(speakers)) != len(speakers)
    ):
        problems.append('target_speakers must list FAN and/or MAN once each')
    for key in ('gs_families', 'coders'):
        items = value[key]
        if (
            not isinstance(items, list)
            or not all(isinstance(x, str) and x.strip() for x in items)
            or len(set(items)) != len(items)
        ):
            problems.append(f'{key} must be a list of distinct IDs')
    if (
        isinstance(value['coders'], list)
        and isinstance(value['coders_per_block'], int)
        and value['coders_per_block'] > len(value['coders'])
    ):
        problems.append('coders_per_block cannot exceed the number of coders')
    if isinstance(value['coders'], list) and {value['correction_reviewer'], value['supervisor']} & set(value['coders']):
        problems.append('the correction reviewer and supervisor must not also be coders')
    if not problems:
        if value['block_min_targets_fallback'] > value['block_min_targets']:
            problems.append('block_min_targets_fallback cannot exceed block_min_targets')
        if value['gs_targets_per_cell'] * GS_CELLS != value['gs_total_targets']:
            problems.append(f'gs_targets_per_cell × {GS_CELLS} must equal gs_total_targets')
        if value['gs_cap_per_family_cell'] > value['gs_targets_per_cell']:
            problems.append('gs_cap_per_family_cell cannot exceed gs_targets_per_cell')
    if value['seed'] is not None and (not isinstance(value['seed'], int) or isinstance(value['seed'], bool)):
        problems.append('seed must be a whole number')
    if problems:
        raise ValueError('Stage 1 settings: ' + '; '.join(problems) + '.')
    return copy.deepcopy(value)


def encode(value):
    return (json.dumps(validate(value), indent=2, sort_keys=True, allow_nan=False) + '\n').encode('utf-8')


def digest(value):
    return hashlib.sha256(encode(value)).hexdigest()


def load(project):
    path = Path(project) / FILE_NAME
    try:
        value = json.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        raise ValueError(f'No {FILE_NAME} in {project}. Create a Stage 1 project first.') from None
    except ValueError as error:
        raise ValueError(f'{FILE_NAME} is not valid JSON: {error}') from None
    if isinstance(value, dict):
        # Settings added in later versions start at their defaults; the next save writes them out.
        value = {**{k: v for k, v in DEFAULTS.items() if k not in value and k not in ('seed',)}, **value}
    return validate(value)


def save(project, value):
    path = Path(project) / FILE_NAME
    data = encode(value)
    temp = path.with_name('.' + path.name + '.tmp')
    temp.write_bytes(data)
    temp.replace(path)
    return path


def record(value):
    """Settings block copied into every manifest: the full values and their hash."""
    return {'settings_sha256': digest(value), 'settings': validate(value)}
