"""Words shown to reviewers for the codes stored in TextGrids, suggestions and Stage 1 records.

Files keep the codes (FAN-CDS, +1, B2 ...). Every screen shows the same words for them.
"""

SPEAKER = {
    'FAN-CDS': 'FAN to child',
    'FAN-ADS': 'FAN to adult',
    'MAN-CDS': 'MAN to child',
    'MAN-ADS': 'MAN to adult',
    'FAN-?': 'FAN, listener unknown',
    'MAN-?': 'MAN, listener unknown',
    '?': 'Unknown',
}
VALENCE = {'+1': 'Positive', '0': 'Neutral', '-1': 'Negative', '?': 'Unknown'}
AROUSAL = {'+1': 'High', '-1': 'Low', '?': 'Unknown'}
FIELDS = {'speaker': SPEAKER, 'valence': VALENCE, 'arousal': AROUSAL}

TALKER = {'FAN': 'FAN', 'MAN': 'MAN', 'CHN': 'the child'}
SOURCE = {
    'LENA_target': "LENA's turn code on this segment",
    'LENA_source': "LENA's turn code on the segment before",
    'adjacency': 'who spoke just before',
}
REASON = {
    'LENA_target': "LENA's turn code on this segment",
    'LENA_source': "LENA's turn code on the segment before",
    'adjacency': 'who spoke just before',
    'conflicting CDS/ADS evidence': 'nearby turns that disagree (some child-directed, some adult-directed)',
    'no supported interaction evidence': 'the LENA speaker class only (no nearby turn shows who was addressed)',
    'suggestions disabled': 'the LENA speaker class only (suggestions were switched off)',
    'No ITS speaker or interaction labels': 'sound level only (no ITS file, so the speaker is unknown)',
    'overlapping adult segments': 'overlapping adult segments, so the speaker is unclear',
}

BOUNDARY = {'B0': 'B0 fine', 'B1': 'B1 minor issue', 'B2': 'B2 needs correction', 'B3': 'B3 unusable'}
CONFIDENTIALITY = {'non_sensitive': 'not sensitive', 'sensitive': 'sensitive', 'uncertain': 'uncertain'}


def show(field, code):
    """The word for a stored code; unknown codes are shown as they are."""
    return FIELDS[field].get(code, code)


def code_for(field, text):
    """The stored code for a word shown by show(); a code passes through unchanged."""
    for code, word in FIELDS[field].items():
        if word == text:
            return code
    return text


def pair_text(pair):
    """'FANtoCHN' -> 'FAN to the child'; anything else is returned unchanged."""
    a, sep, b = pair.partition('to')
    if sep and a in TALKER and b in TALKER:
        return f'{TALKER[a]} to {TALKER[b]}'
    return pair


def suggestion_text(evidence):
    """One plain sentence on the automatic suggestion and what it rests on.

    evidence is a suggestions.json entry: proposed_speaker_speech, reason and evidence items.
    """
    reason = evidence.get('reason', '')
    suggested = evidence.get('proposed_speaker_speech')
    if not suggested:
        return 'No automatic suggestion for these boundaries (they were changed or never had one). Label by listening.'
    because = REASON.get(reason, reason[:1].lower() + reason[1:] if reason else 'no recorded reason')
    sentence = f'Suggested: {show("speaker", suggested)}, based on {because}.'
    turns = []
    for item in evidence.get('evidence', [])[:3]:
        source = SOURCE.get(item.get('source', ''), item.get('source', ''))
        gap = item.get('gap_seconds')
        gap = f', {gap:.2f} s apart' if isinstance(gap, (int, float)) else ''
        turns.append(f"{pair_text(item.get('pair', ''))} ({source}{gap})")
    if turns:
        sentence += ' Turns: ' + '; '.join(turns) + '.'
    return sentence + ' Check by listening.'
