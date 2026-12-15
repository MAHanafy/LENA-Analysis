"""Practice material made of generated sound, so people can learn ADELA without study recordings.

recording() writes a short WAV file of buzzing tones with a matching ITS file. stage1_project() builds a small
Stage 1 project from such files, with made-up family IDs and an assignment, ready for coding practice.

Nothing here is speech. The tones stand in for voices so the controls can be tried: a higher, gliding tone where
the metadata pairs a woman with the child, a flatter one between adults, a low one for a man and a short high one
for the child. Labels chosen while practising mean nothing.
"""

import wave
from pathlib import Path

import numpy as np

RATE = 16000
NAME = 'ADELA practice'
SECONDS = 60

# Pitch of each kind of turn: (start Hz, end Hz, wobble Hz). Child-directed turns glide and wobble more.
VOICES = {
    ('FAN', 'CDS'): (300, 380, 45),
    ('FAN', 'ADS'): (215, 200, 10),
    ('FAN', '?'): (250, 240, 20),
    ('MAN', 'CDS'): (150, 200, 30),
    ('MAN', 'ADS'): (120, 112, 6),
    ('CHN', ''): (420, 380, 30),
}

# Practice recording: conversations of (speaker, start s, end s, LENA turn code, kind of voice).
# They give the suggestion rules something to find: child-directed, adult-directed, conflicting and no evidence.
RECORDING = (
    ('AICF', [('FAN', 3.0, 5.4, 'TIFI', 'CDS'), ('CHN', 5.8, 6.6, 'TIFR', ''), ('FAN', 7.0, 9.2, 'TIFE', 'CDS')]),
    ('AMF', [('FAN', 13.0, 15.6, 'TIFI', 'ADS'), ('MAN', 16.0, 18.8, 'TIMR', 'ADS')]),
    ('AICM', [('MAN', 23.0, 25.2, 'TIMI', 'CDS'), ('CHN', 25.6, 26.5, 'TIMR', '')]),
    (
        'AICF',
        [('CHN', 31.0, 31.8, 'NT', ''), ('FAN', 32.2, 34.6, 'TIFI', '?'), ('MAN', 35.0, 37.4, 'TIMR', 'ADS')],
    ),
    ('AIOCF', [('FAN', 44.0, 46.8, 'NT', '?')]),
    ('AICF', [('FAN', 51.0, 53.0, 'TIFI', 'CDS'), ('CHN', 53.5, 54.3, 'TIFR', '')]),
)

# Stage 1 practice: families (group, family, gold standard?) and the adult turns of each block.
FAMILIES = (('NH', 'NG01', True), ('NH', 'NT01', False), ('HA', 'HG01', True), ('HA', 'HT01', False))
BLOCKS = {
    True: (('FAN', 'MAN', 'FAN', 'MAN'), ('FAN', 'FAN', 'MAN', 'FAN'), ('MAN', 'FAN', 'MAN', 'FAN')),
    False: (('FAN', 'FAN', 'MAN', 'FAN'), ('FAN', 'MAN', 'MAN', 'FAN')),
}


def tone(seconds, start_hz, end_hz, wobble_hz, rate=RATE):
    """A buzzing tone with a gliding pitch and a syllable-like rhythm, at a peak of about 0.3."""
    t = np.arange(int(round(seconds * rate))) / rate
    pitch = start_hz + (end_hz - start_hz) * t / max(seconds, 1e-6) + wobble_hz * np.sin(2 * np.pi * 1.7 * t)
    phase = 2 * np.pi * np.cumsum(pitch) / rate
    signal = sum(np.sin(k * phase) / k for k in range(1, 9))
    rhythm = 0.6 + 0.4 * np.cos(2 * np.pi * 4.0 * t)
    edge = np.minimum(1.0, np.minimum(t, seconds - t) / 0.04)
    signal = signal * rhythm * edge
    return 0.3 * signal / max(np.max(np.abs(signal)), 1e-9)


def write_wav(path, turns, seconds=SECONDS, rate=RATE):
    """turns: (start, end, start Hz, end Hz, wobble Hz). A faint hiss fills the gaps, as in a real room."""
    x = np.random.default_rng(7).normal(0, 0.002, int(seconds * rate))
    for a, b, *pitch in turns:
        piece = tone(b - a, *pitch, rate=rate)
        i = int(round(a * rate))
        x[i : i + len(piece)] += piece[: len(x) - i]
    with wave.open(str(path), 'wb') as w:
        w.setparams((1, 2, rate, 0, 'NONE', 'not compressed'))
        w.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes())


def _time(seconds):
    return f'PT{seconds:.2f}S'


def _segment(speaker, a, b, code):
    info = f'conversationInfo="|RC|1|1|1|AICF|{code}|FI|"'
    if speaker == 'CHN':
        return (
            f'<Segment spkr="CHN" childUttCnt="1" startUtt1="{_time(a)}" endUtt1="{_time(b)}" '
            f'startTime="{_time(a)}" endTime="{_time(b)}" {info}/>'
        )
    words = 'femaleAdultWordCnt' if speaker == 'FAN' else 'maleAdultWordCnt'
    return f'<Segment spkr="{speaker}" startTime="{_time(a)}" endTime="{_time(b)}" {words}="6" {info}/>'


def write_its(path, conversations, seconds=SECONDS):
    """conversations: (LENA conversation type, [(speaker, start, end, turn code), ...])."""
    body, number = [], 0
    for kind, turns in conversations:
        number += 1
        first, last = turns[0][1], turns[-1][2]
        segments = ''.join(_segment(*turn) for turn in turns)
        body.append(
            f'<Conversation num="{number}" type="{kind}" startTime="{_time(first - 0.2)}" '
            f'endTime="{_time(last + 0.2)}">{segments}</Conversation>'
        )
    Path(path).write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<ITS><ProcessingUnit><Recording num="1" startTime="PT0S" endTime="{_time(seconds)}">'
        f'<Pause num="1" startTime="PT0S" endTime="PT1S"/>{"".join(body)}</Recording></ProcessingUnit>'
        f'<Bar><Recording num="1" startTime="PT0S" endTime="{_time(seconds)}"/></Bar></ITS>\n',
        encoding='utf-8',
    )


def recording(folder):
    """Write the practice WAV and ITS files into folder. Returns (wav, its)."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    wav, its = folder / (NAME + '.wav'), folder / (NAME + '.its')
    turns = [(a, b, *VOICES[(speaker, kind)]) for _, items in RECORDING for speaker, a, b, _, kind in items]
    write_wav(wav, turns)
    write_its(its, [(kind, [turn[:4] for turn in items]) for kind, items in RECORDING])
    return wav, its


def _family_recording(path, gold, offset):
    """One minute with two or three blocks of four adult turns, each answered by the child now and then."""
    conversations, turns = [], []
    for b, speakers in enumerate(BLOCKS[gold]):
        t, items = 2.0 + 19.0 * b, []
        for i, speaker in enumerate(speakers):
            kind = 'CDS' if (i + b + offset) % 2 == 0 else 'ADS'
            length = 1.4 + 0.3 * ((i + offset) % 3)
            items.append((speaker, round(t, 2), round(t + length, 2), 'TIFI' if speaker == 'FAN' else 'TIMI'))
            turns.append((t, t + length, *VOICES[(speaker, kind)]))
            t += length + 0.5
            if kind == 'CDS':
                items.append(('CHN', round(t, 2), round(t + 0.7, 2), 'TIFR'))
                turns.append((t, t + 0.7, *VOICES[('CHN', '')]))
                t += 1.2
        conversations.append(('AICF', items))
    write_wav(path.with_suffix('.wav'), turns)
    write_its(path, conversations)


def stage1_project(folder):
    """A practice Stage 1 project in folder/project, with its data, participant sheet, block index and assignment.

    Coders C01 to C04 can practise; the supervisor is S01. Returns the project folder.
    """
    from openpyxl import Workbook

    import assignment
    import blocks
    import stage1_settings

    folder = Path(folder)
    data, project = folder / 'data', folder / 'project'
    for offset, (group, family, gold) in enumerate(FAMILIES):
        session = data / group / family / '2026_01'
        session.mkdir(parents=True, exist_ok=True)
        _family_recording(session / f'{family}_practice.its', gold, offset)
    book = Workbook()
    sheet = book.active
    sheet.append(['Group', 'ID'])
    for group, family, _ in FAMILIES:
        sheet.append([group, family])
    participants = folder / 'Participants.xlsx'
    book.save(participants)
    project.mkdir(parents=True, exist_ok=True)
    value = stage1_settings.defaults(seed=2026)
    value.update(
        data_root=str(data),
        participants=str(participants),
        gs_families=[family for _, family, gold in FAMILIES if gold],
        coders=['C01', 'C02', 'C03', 'C04'],
        block_min_targets=3,
        block_min_targets_fallback=2,
        fallback_if_eligible_below=2,
        gs_total_targets=8,
        gs_targets_per_cell=2,
        gs_cap_per_family_cell=2,
        gs_max_targets_per_block=2,
        pilot_families=1,
        pilot_targets=4,
        practice_targets=4,
        supervisor_check_fraction=0.5,
    )
    stage1_settings.save(project, value)
    blocks.build_index(project)
    assignment.create(project)
    return project
