"""Words shown for stored codes, suggestion sentences, waveform ticks and the theme."""

import tkinter as tk
import unittest

import theme
import ui_text
import waveform


class WordsTests(unittest.TestCase):
    def test_every_code_has_a_word_and_back(self):
        for field, words in ui_text.FIELDS.items():
            for code, word in words.items():
                self.assertEqual(ui_text.code_for(field, ui_text.show(field, code)), code)
        self.assertEqual(ui_text.show('valence', '0'), 'Neutral')
        self.assertEqual(ui_text.show('arousal', '-1'), 'Low')
        self.assertEqual(ui_text.show('speaker', 'FAN-CDS'), 'FAN to child')
        self.assertEqual(ui_text.show('speaker', 'odd'), 'odd')

    def test_suggestion_sentence_has_no_internal_codes(self):
        text = ui_text.suggestion_text(
            dict(
                proposed_speaker_speech='FAN-CDS',
                reason='LENA_target',
                evidence=[dict(source='LENA_target', pair='FANtoCHN', gap_seconds=0.2)],
            )
        )
        self.assertEqual(
            text,
            "Suggested: FAN to child, based on LENA's turn code on this segment. "
            "Turns: FAN to the child (LENA's turn code on this segment, 0.20 s apart). Check by listening.",
        )
        for code in ('LENA_target', 'FANtoCHN', 'FAN-CDS'):
            self.assertNotIn(code, text)

    def test_conflict_and_missing_suggestions(self):
        text = ui_text.suggestion_text(
            dict(proposed_speaker_speech='FAN-?', reason='conflicting CDS/ADS evidence', evidence=[])
        )
        self.assertIn('FAN, listener unknown', text)
        self.assertIn('nearby turns that disagree', text)
        self.assertIn(
            'No automatic suggestion', ui_text.suggestion_text(dict(reason='Boundaries changed', evidence=[]))
        )


class TickTests(unittest.TestCase):
    def test_steps_are_round(self):
        self.assertEqual(waveform.nice_step(3.4, 8), 0.5)
        self.assertEqual(waveform.nice_step(60, 6), 10)
        self.assertEqual(waveform.ticks(1.0, 4.4, 8), [1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0])
        self.assertEqual(waveform.label(2.5, 0.5), '2.5 s')
        self.assertEqual(waveform.label(20, 10), '20 s')


class ThemeTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()

    def tearDown(self):
        self.root.destroy()

    def test_size_is_clamped_and_choice_state_is_not_colour_only(self):
        self.assertEqual(theme.apply(self.root, 40), theme.SIZES[-1])
        self.assertEqual(theme.apply(self.root, 'x'), theme.DEFAULT_SIZE)
        var = tk.StringVar(self.root, value='0')
        buttons = theme.choice_buttons(tk.Frame(self.root), var, [('Positive', '+1'), ('Neutral', '0')])
        self.assertEqual([b.cget('text') for b in buttons], ['Positive', '✓ Neutral'])
        var.set('+1')
        self.assertEqual([b.cget('text') for b in buttons], ['✓ Positive', 'Neutral'])


class ComparisonWordsTests(unittest.TestCase):
    def test_comparison_table_uses_words_and_tier_names(self):
        import comparison_ui

        labels = {'speaker_speech': 'FAN-CDS', 'valence': '+1', 'arousal': ''}
        self.assertEqual(comparison_ui.label_words(labels), 'FAN to child / Positive / (empty)')
        self.assertEqual(
            comparison_ui.summary_words('Different labels: speaker_speech, valence.'),
            'Different labels: speaker and listener, valence.',
        )


if __name__ == '__main__':
    unittest.main()
