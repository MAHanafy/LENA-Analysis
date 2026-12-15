"""Messages for expected problems, and a log for unexpected ones."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import errors


class ErrorTests(unittest.TestCase):
    def test_expected_errors_keep_their_message_and_write_no_log(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(errors, 'LOG_DIR', folder):
            self.assertEqual(errors.describe(ValueError('Choose a WAV file.')), 'Choose a WAV file.')
            self.assertEqual(errors.describe(FileNotFoundError(2, 'No such file')), '[Errno 2] No such file')
            self.assertFalse((Path(folder) / 'anvurel_errors.log').exists())

    def test_unexpected_errors_are_logged_with_traceback(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(errors, 'LOG_DIR', folder):
            try:
                {}['missing']
            except KeyError as error:
                message = errors.describe(error)
            log = Path(folder) / 'anvurel_errors.log'
            self.assertIn('Unexpected problem (KeyError', message)
            self.assertIn(str(log), message)
            text = log.read_text(encoding='utf-8')
            self.assertIn('Traceback', text)
            self.assertIn("{}['missing']", text)

    def test_no_log_folder_still_gives_a_message(self):
        with patch.object(errors, 'LOG_DIR', None):
            self.assertIn('TypeError', errors.describe(TypeError('bad')))
