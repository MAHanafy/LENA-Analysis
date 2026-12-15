"""Help inside ADELA: the user guide in the browser, help for the current screen, hover tips, practice material
made of generated sound, and a problem report."""

import os
import platform
import sys
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import ttk

import automation
import core
import errors
import guide
import home_ui
import practice
import theme

# The guide page and section that F1 and "Help for this screen" open for each screen.
SCREEN_HELP = {
    'home_tab': ('getting-started.md', None),
    'prepare_tab': ('pilot-review.md', 'prepare-a-recording'),
    'batch_tab': ('pilot-review.md', 'prepare-a-whole-folder'),
    'guided_tab': ('pilot-review.md', 'listen-label-and-approve'),
    'review_tab': ('pilot-review.md', 'the-review-table'),
    'transcript_tab': ('transcripts.md', None),
    'compare_tab': ('supervisor.md', 'compare-two-reviewers'),
    'stage1_tab': ('supervisor.md', 'set-up-a-stage-1-project'),
    'coding_tab': ('stage1-coding.md', None),
}

# Hover tips, by the text of the button or check box they explain.
TIPS = {
    # Start page
    'Prepare a recording': 'Make a draft from one WAV recording and its ITS file.',
    'Open a prepared run': 'Continue a run prepared earlier. Choose its folder, the one that contains run.json.',
    'Try a practice recording': 'Open a one-minute recording of generated tones to learn the review screen. '
    'Nothing you do with it counts.',
    'Start coding': 'Open your Stage 1 coding blocks.',
    'Practice coding with sample blocks': 'Open a small Stage 1 project of generated tones to learn the coding form. '
    'Nothing you code there counts.',
    'Stage 1 project': 'Set up a Stage 1 project, scan its blocks and assign coders.',
    'Prepare a whole folder': 'Prepare every recording in a folder.',
    'Compare reviewers': 'Compare two independent reviews of the same excerpt.',
    'Help for this screen (F1)': 'Open the user guide at the page for this screen.',
    # Preparing
    'Browse': 'Choose the file or folder instead of typing its path.',
    'Refine adult boundaries using Praat pauses': 'Split imported adult segments at pauses and trim quiet edges. '
    'Clear it to keep the ITS boundaries.',
    'Suggest CDS/ADS using LENA turn codes and nearby conversation turns': 'Draft the speaker and listener label '
    'from the ITS turns. A suggestion is never approved by itself.',
    'Prepare draft': 'Cut the excerpt, import the adult segments, add suggestions and measurements, '
    'then open it on the Review tab.',
    'Load existing run': 'Continue a run prepared earlier. Choose its folder, the one that contains run.json.',
    'Scan folder': 'List the WAV files in the folder with their ITS pairs and groups. Nothing is prepared yet.',
    'Prepare batch': 'Prepare every listed recording. Progress is saved after each excerpt.',
    'Resume batch': 'Continue a saved batch: choose the folder that contains batch.json. '
    'Finished excerpts are skipped.',
    'Stop after current excerpt': 'Let the current excerpt finish, then stop. Resume batch continues later.',
    'Open selected run': 'Review the selected excerpt once it has finished.',
    # Reviewing
    'Approve and next': 'Approve this candidate under your reviewer ID and go to the next one (Ctrl+Enter). '
    'Every label is needed.',
    'Save labels': 'Save the labels without approving (Ctrl+S).',
    'Save labels  Ctrl+S': 'Save the labels without approving.',
    'Exclude interval': 'Take this candidate out of the review. Undo last change brings it back.',
    'Exclude selected': 'Take the selected interval out of the review. Undo last change brings it back.',
    'Undo last change': 'Restore the annotations and approvals from before your last saved change in this session.',
    'Export approved': 'Write the approved clips and their records to a new export folder.',
    'Restore saved form': 'Bring back the form that was saved automatically, for example before ADELA closed.',
    'Reset form': 'Discard the unsaved form and show the saved labels again.',
    'Load run': 'Open another prepared run.',
    'Previous': 'Go to the previous candidate (Ctrl+Left). Valid edits are saved first.',
    'Next': 'Go to the next candidate (Ctrl+Right). Valid edits are saved first.',
    'Review list': 'See every interval of the run in a table, on the Table and Praat page.',
    'Open in Praat': 'Edit this candidate in Praat (F6).',
    'Open selection in Praat': 'Edit the selected interval in Praat (F6).',
    'Finish and save Praat': 'Save the TextGrid in Praat, end the Praat session and reload the annotations.',
    'Play interval': 'Play the candidate.',
    'Play context': 'Play the candidate with one second before and after (F5).',
    'Play context  F5': 'Play the selected interval with one second before and after.',
    'Stop': 'Stop the audio (Esc).',
    'Loop interval': 'Repeat the candidate until you stop it.',
    'Play after Next': 'Play each candidate with its context as soon as you move to it.',
    'Apply boundaries': 'Move the candidate to the start and end seconds typed beside this button.',
    'Apply boundaries to all tiers': 'Move the interval to the typed start and end seconds on all three tiers.',
    'Reload': 'Read the annotations again from the run folder. Unsaved form edits are discarded.',
    'Align to speaker tier': 'Rebuild the valence and arousal intervals from the speaker tier. '
    'Conflicting labels become unknown, and a backup is kept.',
    'Run folder': 'Open the run folder in File Explorer.',
    'Auto reload saved TextGrid': 'Reload by itself when the TextGrid is saved outside ADELA, for example in Praat.',
    # Transcripts
    'Import JSON, SRT, or VTT': 'Attach a timed transcript to this excerpt. First choose whether its times '
    'count from the excerpt or from the original recording.',
    'Allow model download': 'Let ADELA download the chosen speech model once. Leave it cleared to use only '
    'models already on this computer.',
    'Generate transcript': 'Make a draft transcript on this computer with the chosen speech model.',
    'Stop transcription': 'Stop after the current step. The previous transcript is kept.',
    'Play text segment': 'Play the audio of the selected transcript segment.',
    'Show matching annotation': 'Select the candidate that overlaps this text the most.',
    'Refresh transcript': "Read this run's transcript again.",
    # Comparing
    'Compare reviews': 'Compare the two review folders, span by span.',
    'Save report': 'Save the comparison in a new folder. Neither review is changed.',
    'Open first review': 'Open the selected difference in the first review.',
    'Play difference': 'Play the audio of the selected difference.',
    # Stage 1
    'New project': 'Create a Stage 1 project in an empty folder.',
    'Open project': 'Open a Stage 1 project folder.',
    'Save settings and scan blocks': 'Save the settings and read every ITS file to list the blocks. '
    'Recordings are only read.',
    'Play block': 'Play the selected block.',
    'Play selected segment': 'Play the selected segment.',
    'Play segment with context': 'Play the selected segment with the context seconds before and after.',
    'Review queues': 'Sensitive and uncertain utterances for the supervisor, and boundaries that need correction.',
    'Create assignment': 'Draw the gold-standard, pilot and practice samples once and give the blocks to coders.',
    'Agreement report': 'Agreement between coders, with kappa values, saved in a new folder.',
    'Play whole block': 'Play the selected block from start to end. The form unlocks when it starts.',
    'Play target': 'Play the selected target.',
    'Play target with context': 'Play the selected target with the context seconds before and after.',
    'truncated start': 'Boundary reason: the target cuts off the beginning of the utterance.',
    'truncated end': 'Boundary reason: the target cuts off the end of the utterance.',
    'excess silence': 'Boundary reason: the target holds a long silence.',
    'second speaker': 'Boundary reason: another voice is in the target.',
    'mixed register': 'Boundary reason: part of the target is child-directed and part adult-directed.',
    'noise': 'Boundary reason: noise covers part of the speech.',
    'fragment': 'Boundary reason: the target holds only a fragment of speech.',
    'Submit and next target': 'Save the label and go to the next target that is not coded yet.',
}

PRACTICE_RUN = (
    'This practice recording is made of generated tones, not speech, so its labels mean nothing. Try the '
    'controls: play a candidate, choose its labels, type any reviewer ID such as PRACTICE, and approve it. '
    'Practice runs are kept apart from your work.'
)
PRACTICE_STAGE1 = (
    'This practice project has four made-up families whose blocks are generated tones, not speech. Coder C01 '
    'is chosen for you; C02 to C04 have their own blocks. Choose a block, play the whole block, then label its '
    'numbered targets. Practice labels stay in the practice folder.'
)


class Tooltip:
    """A short explanation shown when the pointer rests on a widget."""

    DELAY = 600

    def __init__(self, widget, text):
        self.widget, self.text, self.window, self.pending = widget, text, None, None
        widget.bind('<Enter>', self.schedule, add='+')
        for sequence in ('<Leave>', '<ButtonPress>', '<KeyPress>', '<Destroy>'):
            widget.bind(sequence, self.hide, add='+')

    def schedule(self, event=None):
        self.cancel()
        try:
            self.pending = self.widget.winfo_toplevel().after(self.DELAY, self.show)
        except tk.TclError:
            self.pending = None

    def cancel(self):
        if self.pending:
            try:
                self.widget.winfo_toplevel().after_cancel(self.pending)
            except tk.TclError:
                pass
            self.pending = None

    def show(self):
        self.pending = None
        try:
            if self.window is not None or not self.widget.winfo_viewable():
                return
            window = self.window = tk.Toplevel(self.widget)
            window.wm_overrideredirect(True)
            window.attributes('-topmost', True)
            window.configure(background=theme.FIELD_LINE)
            tk.Label(
                window,
                text=self.text,
                justify='left',
                wraplength=theme.px(320),
                background=theme.SURFACE,
                foreground=theme.INK,
                font='TkTooltipFont',
                padx=theme.px(8),
                pady=theme.px(5),
            ).pack(padx=1, pady=1)
            window.update_idletasks()
            width, height = window.winfo_reqwidth(), window.winfo_reqheight()
            x = min(self.widget.winfo_rootx(), self.widget.winfo_screenwidth() - width - 4)
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + theme.px(4)
            if y + height > self.widget.winfo_screenheight():
                y = self.widget.winfo_rooty() - height - theme.px(4)
            window.geometry(f'+{max(0, x)}+{max(0, y)}')
        except tk.TclError:
            self.window = None

    def hide(self, event=None):
        self.cancel()
        if self.window is not None:
            try:
                self.window.destroy()
            except tk.TclError:
                pass
            self.window = None


def attach_tips(root, tips=TIPS):
    """Give every button and check box whose text has a tip its Tooltip. Returns them, for checks."""
    attached = []

    def walk(widget):
        if isinstance(widget, (ttk.Button, ttk.Checkbutton)):
            text = str(widget.cget('text'))
            if text in tips:
                widget.tooltip = Tooltip(widget, tips[text])
                attached.append(widget)
        for child in widget.winfo_children():
            walk(child)

    walk(root)
    return attached


def problem_summary(app):
    """What Help > Report a problem shows: version, system, settings found and recent errors.

    No audio, labels or file paths are included, except the log's own location; the home folder is shortened.
    """
    frozen = getattr(sys, 'frozen', False)
    screen = app.screen_title()

    def state(key):
        value = app.vars[key].get().strip()
        return 'not chosen' if not value else 'found' if Path(value).exists() else 'not found'

    log = errors.log_path()
    lines = [
        f'ADELA {automation.VERSION} ({"installed" if frozen else "running from the source folder"})',
        f'System: {platform.platform()}',
        f'Python {sys.version.split()[0]}, Tk {app.root.tk.call("info", "patchlevel")}',
        f'Screen: {app.root.winfo_screenwidth()} x {app.root.winfo_screenheight()}, '
        f'scaling {round(theme.SCALE * 100)}%, text size {app.text_size}',
        f'Tabs shown for: {home_ui.ROLES.get(app.role.get(), app.role.get())}',
        f'Current screen: {screen}',
        f'Output folder: {state("output")}',
        f'Praat program: {state("praat")}',
        f'A run is open: {"yes" if app.run else "no"}',
        f'Error log: {log if log else "not kept"}',
        '',
    ]
    recent = errors.recent()
    lines += ['Recent problems, newest last:', ''] + recent if recent else ['No problems are recorded in the log.']
    text = '\n'.join(lines)
    for folder, name in ((os.environ.get('LOCALAPPDATA', ''), '%LOCALAPPDATA%'), (str(Path.home()), '%USERPROFILE%')):
        if folder:
            text = text.replace(folder, name)
    return text


class HelpUIMixin:
    def init_help(self, data_dir):
        self.help_dir = Path(data_dir) / 'help'
        self.practice_dir = Path(data_dir) / 'practice'
        self.tooltips = []

    def make_help_link(self, parent):
        button = ttk.Button(
            parent, text='Help for this screen (F1)', style='Link.TButton', command=self.show_screen_help
        )
        self.help_link = button
        return button

    def attach_tips(self):
        self.tooltips = attach_tips(self.root)

    def open_guide(self, page='README.md', section=None):
        """Build the guide into the help folder and open a page of it in the default browser."""

        def action():
            guide.build(self.help_dir)
            target = guide.page_file(self.help_dir, page, section)
            if not webbrowser.open(target.as_uri()):
                raise ValueError(f'No web browser could open the guide. Open this file yourself: {target}')
            self.status.set('The user guide opened in your web browser.')
            return target

        return self.guard(action)

    def screen_name(self):
        current = self.current_page()
        return next((name for name in SCREEN_HELP if str(getattr(self, name)) == current), 'home_tab')

    def show_screen_help(self):
        page, section = SCREEN_HELP[self.screen_name()]
        return self.open_guide(page, section)

    def report_problem(self):
        text = problem_summary(self)
        window = tk.Toplevel(self.root)
        window.title('Report a problem')
        window.transient(self.root)
        window.configure(background=theme.GROUND)
        body = ttk.Frame(window, padding=theme.px(14))
        body.pack(fill='both', expand=True)
        ttk.Label(
            body,
            text='Send this summary to the person who maintains ADELA for your team, with what you were doing when '
            'the problem happened. It contains no audio and no labels. Read it first, and remove anything you would '
            'not share, such as file names with participant IDs. You can type in the box.',
            wraplength=theme.px(620),
        ).pack(anchor='w', pady=(0, theme.px(8)))
        box = tk.Text(
            body,
            wrap='word',
            width=80,
            height=18,
            relief='flat',
            padx=theme.px(10),
            pady=theme.px(8),
            font='TkTextFont',
            background=theme.SURFACE,
            foreground=theme.INK,
        )
        box.insert('1.0', text)
        box.pack(fill='both', expand=True)
        message = tk.StringVar(master=window, value='')

        def copy():
            window.clipboard_clear()
            window.clipboard_append(box.get('1.0', 'end').strip())
            message.set('Copied. Paste it into an email or message.')

        def folder():
            path = errors.log_path()
            if path is None:
                message.set('No log is kept in this session.')
                return
            path.parent.mkdir(parents=True, exist_ok=True)
            os.startfile(path.parent)

        bar = ttk.Frame(window, padding=(theme.px(14), 0, theme.px(14), theme.px(14)))
        bar.pack(fill='x')
        ttk.Button(bar, text='Copy summary', style='Accent.TButton', command=copy).pack(side='left')
        ttk.Button(bar, text='Open log folder', command=folder).pack(side='left', padx=theme.px(6))
        ttk.Label(bar, textvariable=message, style='Muted.TLabel').pack(side='left', padx=theme.px(6))
        ttk.Button(bar, text='Close', command=window.destroy).pack(side='right')
        window.bind('<Escape>', lambda event: window.destroy())
        window.copy, window.box = copy, box
        return window

    def practice_recording(self):
        """Write the practice recording, prepare it like any other, and open it in Review > Guided review."""

        def action():
            if self.praat_active():
                raise ValueError('Finish and save Praat before opening the practice recording.')
            wav, its = practice.recording(self.practice_dir / 'recording')
            output = self.practice_dir / 'runs'
            self.status.set('Preparing the practice recording...')

            def task():
                run = core.prepare(wav, output, 'Reference', 0.0, practice.SECONDS, str(its))
                self.events.put(('practice_run', run))

            self.work(task)

        self.guard(action)

    def practice_stage1(self):
        """Open the practice Stage 1 project, making it the first time, with coder C01 chosen."""

        def action():
            folder = self.practice_dir / 'stage1'
            project = folder / 'project'
            if not (project / 'assignment.json').is_file():
                project = practice.stage1_project(folder)
            self.stage1_load(project)
            self.coding_coder.set('C01')
            self.coding_refresh()
            self.open_tab(self.coding_tab)
            self.status.set('Practice Stage 1 project open. Practice labels stay in the practice folder.')
            self.show_info('Practice Stage 1 coding', PRACTICE_STAGE1)

        self.guard(action)

    def handle_help_event(self, event):
        if event[0] != 'practice_run':
            return False
        self.guard(lambda: self.load_run(event[1]))
        if self.run == Path(event[1]).resolve():
            self.status.set('Practice recording open. Nothing you do with it counts.')
            self.show_info('Practice recording', PRACTICE_RUN)
        return True
