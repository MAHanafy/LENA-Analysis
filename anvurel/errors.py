"""Turn an exception into a message for the reviewer, and keep the details of unexpected ones in a log file.

Expected problems (a missing file, an invalid value) are explained by their own message. Anything else is a bug:
its traceback is appended to the log so it can be reported, and the message says where the log is.
"""

import json
import subprocess
import traceback
import wave
import zipfile
from datetime import datetime, timezone
from pathlib import Path

EXPECTED = (ValueError, OSError, subprocess.SubprocessError, wave.Error, zipfile.BadZipFile)
LOG_DIR = None  # set by the application; None writes no log


def log_path():
    return Path(LOG_DIR) / 'anvurel_errors.log' if LOG_DIR else None


def record(error):
    """Append the traceback of an unexpected error to the log. Returns the log path, or None when it cannot be written."""
    path = log_path()
    if path is None:
        return None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('a', encoding='utf-8') as f:
            f.write(json.dumps({'utc': datetime.now(timezone.utc).isoformat(), 'type': type(error).__name__}) + '\n')
            f.write(''.join(traceback.format_exception(type(error), error, error.__traceback__)) + '\n')
        return path
    except OSError:
        return None


def describe(error):
    """The message to show for an error."""
    text = str(error) or type(error).__name__
    if isinstance(error, EXPECTED):
        return text
    path = record(error)
    where = f' Details were saved to {path}.' if path else ''
    return f'Unexpected problem ({type(error).__name__}: {text}).{where} Please report it with that file.'


def recent(count=3, tail=65536):
    """The last few problems in the log, oldest first, each as its time and type line followed by its traceback."""
    path = log_path()
    if path is None or not path.is_file():
        return []
    try:
        with path.open('rb') as f:
            f.seek(max(0, path.stat().st_size - tail))
            text = f.read().decode('utf-8', errors='replace')
    except OSError:
        return []
    entries, current = [], None
    for line in text.splitlines():
        if line.startswith('{"utc"'):
            current = [line]
            entries.append(current)
        elif current is not None:
            current.append(line)
    return ['\n'.join(entry).strip() + '\n' for entry in entries[-count:]]
