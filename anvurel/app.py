"""ADELA desktop annotation assistant with local batch automation."""

import argparse
import json
import math
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
import uuid
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import automation
import batch
import core
import errors
import home_ui
import theme
import ui_text
import waveform
from comparison_ui import ComparisonUIMixin
from guided_ui import GuidedReviewMixin
from home_ui import HomeUIMixin
from stage1_coding_ui import Stage1CodingMixin
from stage1_ui import Stage1UIMixin
from transcript_ui import TranscriptUIMixin

BASE = Path(__file__).resolve().parent


def data_dir():
    """Use writable per-user storage when running from the installer."""
    if getattr(sys, 'frozen', False):
        # The data folder keeps the application's former name, so earlier work and settings carry over.
        root = Path(os.environ.get('LOCALAPPDATA', Path.home() / 'AppData' / 'Local')) / 'ANVUREL'
        root.mkdir(parents=True, exist_ok=True)
        return root
    return BASE.parent / 'outputs' / 'anvurel'


DATA_DIR = data_dir()
errors.LOG_DIR = DATA_DIR / 'logs'
SETTINGS_ENV = 'ANVUREL_SETTINGS'
MISSING_HINTS = {
    'output': 'Previous folder not found, choose again.',
    'praat': 'Previous Praat executable not found, choose again.',
}


def settings_path():
    """Per-user preferences file. ANVUREL_SETTINGS points it elsewhere, which the tests use."""
    override = os.environ.get(SETTINGS_ENV, '').strip()
    if override:
        return Path(override)
    return Path(os.environ.get('LOCALAPPDATA', Path.home() / 'AppData' / 'Local')) / 'ANVUREL' / 'settings.json'


def load_settings():
    """Load workstation preferences without retaining reviewer identities."""
    try:
        value = json.loads(settings_path().read_text(encoding='utf-8'))
        if not isinstance(value, dict):
            return {}
        found = {
            key: value[key] for key in ('output', 'praat') if isinstance(value.get(key), str) and value[key].strip()
        }
        if isinstance(value.get('text_size'), int) and not isinstance(value['text_size'], bool):
            found['text_size'] = theme.clamp_size(value['text_size'])
        if value.get('role') in home_ui.ROLES:
            found['role'] = value['role']
        return found
    except (OSError, ValueError, TypeError):
        return {}


def split_saved_paths(saved):
    """Separate saved paths that still exist from those that were moved or deleted."""
    checks = {'output': Path.is_dir, 'praat': Path.is_file}
    usable, missing = {}, {}
    for key, value in saved.items():
        if key not in checks:
            continue
        (usable if checks[key](Path(value)) else missing)[key] = value
    return usable, missing


class Application(
    HomeUIMixin, GuidedReviewMixin, TranscriptUIMixin, ComparisonUIMixin, Stage1UIMixin, Stage1CodingMixin
):
    def __init__(self, root):
        self.root, self.run, self.rows = root, None, []
        self.meta, self.reviews = {}, {}
        self.events = queue.Queue()
        self.cancel = threading.Event()
        self.busy, self.dirty, self.filling = False, False, False
        self.closing = False
        self.grid_hash, self.file_stamp = None, None
        self.focused_index = None
        self.praat_process, self.batch_path = None, None
        self.praat_baseline = None
        self.praat_completion = None
        self.praat_script_name = ''
        self.praat_backup = None
        settings = load_settings()
        self.text_size = theme.apply(root, settings.get('text_size', theme.DEFAULT_SIZE))
        saved, missing = split_saved_paths(settings)
        defaults = {
            'source': '',
            'its': '',
            'output': '' if 'output' in missing else saved.get('output', str(DATA_DIR / 'automation_runs')),
            'praat': '' if 'praat' in missing else saved.get('praat', str(BASE / 'tools' / 'Praat.exe')),
            'group': 'Auto',
            'offset': '0',
            'length': '300',
            'reviewer': '',
            'speaker': '?',
            'valence': '?',
            'arousal': '?',
            'start': '',
            'end': '',
            'folder': '',
            'batch_group': 'Auto',
            'batch_mode': 'first',
            'filter': 'Needs review',
        }
        self.vars = {k: tk.StringVar(value=v) for k, v in defaults.items()}
        self.group_hint = tk.StringVar(value='')
        self.hints = {key: tk.StringVar(value=MISSING_HINTS[key] if key in missing else '') for key in MISSING_HINTS}
        for key in self.hints:
            self.vars[key].trace_add(
                'write', lambda *args, key=key: self.vars[key].get().strip() and self.hints[key].set('')
            )
        self.excluded = set()
        self.invalid_targets = {key: [] for key in ('reviewer', 'speaker', 'valence', 'arousal')}
        self.approval_message = tk.StringVar(value='')
        for key in self.invalid_targets:
            self.vars[key].trace_add('write', lambda *args, key=key: self.clear_missing(key))
        self.init_home(settings.get('role', 'all'))
        self.init_guided()
        self.init_transcripts(DATA_DIR / 'models')
        self.init_comparison()
        self.init_stage1()
        self.init_stage1_coding()
        self.refine = tk.BooleanVar(value=True)
        self.suggest = tk.BooleanVar(value=True)
        self.autoplay = tk.BooleanVar(value=False)
        self.autoreload = tk.BooleanVar(value=True)
        self.status = tk.StringVar(
            value='Select a recording or scan a folder. Processing stays local.'
            if not missing
            else 'The saved '
            + ' and '.join({'output': 'output folder', 'praat': 'Praat executable'}[k] for k in sorted(missing))
            + ' no longer exist'
            + ('s' if len(missing) == 1 else '')
            + '. Choose again on the Prepare recording tab.'
        )
        self.detail = tk.StringVar(value='Select a candidate to hear its context and review its labels.')
        self.evidence = tk.StringVar(value='No automatic valence or arousal model is included in this release.')
        root.title('ADELA ' + automation.VERSION)
        try:
            root.iconbitmap(default=str(BASE / 'assets' / 'anvurel.ico'))
        except tk.TclError:
            pass
        root.geometry(
            f'{min(theme.px(1280), root.winfo_screenwidth() - theme.px(80))}x{min(theme.px(950), root.winfo_screenheight() - theme.px(90))}'
        )
        root.minsize(
            min(theme.px(1000), root.winfo_screenwidth()), min(theme.px(700), root.winfo_screenheight() - theme.px(60))
        )
        box = ttk.Frame(root, padding=10)
        box.pack(fill='both', expand=True)
        ttk.Label(box, text='ADELA', style='Title.TLabel').pack(anchor='w')
        ttk.Label(
            box,
            text='Prepare folders • inspect suggestions • review in Praat • export approved samples',
            style='Muted.TLabel',
        ).pack(anchor='w', pady=(0, 7))
        self.tabs = ttk.Notebook(box)
        self.tabs.enable_traversal()  # Ctrl+Tab and Ctrl+Shift+Tab move between tabs
        self.tabs.pack(fill='both', expand=True)
        (
            self.home_tab,
            self.prepare_tab,
            self.batch_tab,
            self.guided_tab,
            self.review_tab,
            self.transcript_tab,
            self.compare_tab,
            self.stage1_tab,
            self.coding_tab,
        ) = [ttk.Frame(self.tabs, padding=theme.px(10)) for _ in range(9)]
        for page, name in [
            (self.home_tab, 'Start'),
            (self.prepare_tab, 'Prepare recording'),
            (self.batch_tab, 'Batch preparation'),
            (self.guided_tab, 'Guided review'),
            (self.review_tab, 'Review samples'),
            (self.transcript_tab, 'Transcript'),
            (self.compare_tab, 'Compare reviewers'),
            (self.stage1_tab, 'Stage 1 blocks'),
            (self.coding_tab, 'Stage 1 coding'),
        ]:
            self.tabs.add(page, text=name)
        self.make_home()
        self.make_menu()
        self.make_prepare()
        self.make_batch()
        self.make_review()
        self.make_guided()
        self.make_transcripts()
        self.make_comparison()
        self.make_stage1()
        self.make_stage1_coding()
        if self.role.get() != 'all':
            self.apply_role()
        self.tabs.select(self.home_tab)
        root.after_idle(lambda: theme.focus_first(self.home_tab))
        ttk.Label(box, textvariable=self.status, wraplength=theme.px(1180)).pack(fill='x', pady=(7, 0))
        for key in ('speaker', 'valence', 'arousal', 'start', 'end'):
            self.vars[key].trace_add('write', self.mark_dirty)
        root.bind('<Escape>', lambda e: self.stop_audio())
        for sequence, change in (
            ('<Control-equal>', 1),
            ('<Control-plus>', 1),
            ('<Control-KP_Add>', 1),
            ('<Control-minus>', -1),
            ('<Control-KP_Subtract>', -1),
            ('<Control-Key-0>', 0),
        ):
            root.bind(sequence, lambda e, change=change: self.change_text_size(change))
        for key, fn in [
            ('<Control-s>', self.save_labels),
            ('<Control-Return>', self.approve_next),
            ('<Control-Right>', self.next_candidate),
            ('<Control-Left>', lambda: self.next_candidate(-1)),
            ('<F5>', self.play),
            ('<F6>', self.praat),
        ]:
            root.bind(key, lambda e, fn=fn: fn())
        root.after(300, self.poll)
        root.after(1000, self.watch)
        root.protocol('WM_DELETE_WINDOW', self.close)

    def close(self):
        if self.praat_active():
            self.show_info('Praat review', 'Finish and save the Praat session before closing ADELA.')
            return
        self.cancel.set()
        if self.busy:
            self.closing = True
            self.status.set('Finishing the current excerpt before closing. Batch progress will be saved.')
            return
        self.cancel_autosave()
        if not self.autosave_form():
            self.show_info('Unsaved form', 'Correct the boundary times or reset the form before closing.')
            return
        self.stop_audio()
        self.save_settings()
        for pending in self.root.tk.call('after', 'info'):
            self.root.after_cancel(pending)
        self.root.destroy()

    def change_text_size(self, change):
        size = theme.DEFAULT_SIZE if change == 0 else self.text_size + change
        self.text_size = theme.apply(self.root, size)
        self.status.set(f'Text size {self.text_size} pt. Ctrl+0 returns to {theme.DEFAULT_SIZE} pt.')
        self.redraw_selection()
        if hasattr(self, 'stage1_draw'):
            self.stage1_draw()
        if hasattr(self, 'coding_draw'):
            self.coding_draw()

    def save_settings(self):
        try:
            path = settings_path()
            path.parent.mkdir(parents=True, exist_ok=True)
            values = {key: self.vars[key].get().strip() for key in ('output', 'praat')}
            values = {key: value for key, value in values.items() if value}
            if self.text_size != theme.DEFAULT_SIZE:
                values['text_size'] = self.text_size
            if self.role.get() != 'all':
                values['role'] = self.role.get()
            core.save_json(path, values)
        except (OSError, ValueError) as error:
            self.status.set('Preferences could not be saved: ' + str(error))

    def show_dialog(self, dialog, title, message):
        try:
            self.root.deiconify()
            self.root.lift()
            self.root.attributes('-topmost', True)
            self.root.focus_force()
            self.root.update_idletasks()
        except tk.TclError:
            pass
        try:
            return dialog(title, message, parent=self.root)
        finally:
            try:
                self.root.attributes('-topmost', False)
                self.root.lift()
            except tk.TclError:
                pass

    def show_error(self, title, message):
        self.show_dialog(messagebox.showerror, title, message)

    def show_warning(self, title, message):
        self.show_dialog(messagebox.showwarning, title, message)

    def show_info(self, title, message):
        self.show_dialog(messagebox.showinfo, title, message)

    def entry(self, parent, row, key, label, kind='file'):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky='w', padx=(0, 8), pady=5)
        ttk.Entry(parent, textvariable=self.vars[key]).grid(row=row, column=1, sticky='ew', pady=5)
        ttk.Button(parent, text='Browse', command=lambda: self.browse(key, kind)).grid(row=row, column=2, padx=(8, 0))
        if key in self.hints:
            ttk.Label(parent, textvariable=self.hints[key], foreground='#9b5111').grid(
                row=row, column=3, sticky='w', padx=(8, 0)
            )
        parent.columnconfigure(1, weight=1)

    def button_bar(self, parent, buttons):
        """A row of buttons; a third item 'accent' marks the screen's primary action."""
        bar = ttk.Frame(parent)
        bar.pack(fill='x', pady=5)
        for label, fn, *kind in buttons:
            ttk.Button(bar, text=label, command=fn, style='Accent.TButton' if kind == ['accent'] else 'TButton').pack(
                side='left', padx=(0, 6)
            )
        return bar

    def make_prepare(self):
        page = self.prepare_tab
        fields = ttk.Frame(page)
        fields.pack(fill='x')
        for i, (key, label, kind) in enumerate(
            [
                ('source', 'WAV recording', 'file'),
                ('its', 'Paired ITS optional', 'file'),
                ('output', 'Output folder', 'dir'),
                ('praat', 'Praat executable', 'file'),
            ]
        ):
            self.entry(fields, i, key, label, kind)
        options = ttk.Frame(page)
        options.pack(fill='x', pady=10)
        for key, label, values in [
            ('group', 'Group', ('Auto', 'NH', 'HA', 'Reference')),
            ('offset', 'Start seconds', None),
            ('length', 'Excerpt seconds', None),
        ]:
            ttk.Label(options, text=label).pack(side='left', padx=(0, 6))
            widget = (
                ttk.Combobox(options, textvariable=self.vars[key], values=values, state='readonly', width=12)
                if values
                else ttk.Entry(options, textvariable=self.vars[key], width=12)
            )
            widget.pack(side='left', padx=(0, 16))
            if key == 'group':
                ttk.Label(options, textvariable=self.group_hint, style='Muted.TLabel').pack(side='left', padx=(0, 16))
        self.its_auto = ''
        self.vars['source'].trace_add('write', lambda *args: self.source_changed())
        self.vars['group'].trace_add('write', lambda *args: self.update_group_hint())
        self.update_group_hint()
        ttk.Checkbutton(page, text='Refine adult boundaries using Praat pauses', variable=self.refine).pack(
            anchor='w', pady=3
        )
        ttk.Checkbutton(
            page, text='Suggest CDS/ADS using LENA turn codes and nearby conversation turns', variable=self.suggest
        ).pack(anchor='w', pady=3)
        ttk.Label(
            page,
            text='Suggestions remain unapproved. Conflicting interaction evidence stays uncertain.\nWithout ITS, sounding regions may include noise, TV or child vocalizations.\nThe default excerpt is five minutes; recordings are read in chunks.',
            wraplength=theme.px(1050),
        ).pack(anchor='w', pady=12)
        bar = self.button_bar(page, [('Prepare draft', self.prepare, 'accent'), ('Load existing run', self.choose_run)])
        self.prepare_button = bar.winfo_children()[0]
        ttk.Label(
            page,
            text='Prepare a draft, review its boundaries and labels, then explicitly approve usable samples.\nOld pilot runs remain readable. Independent raters should use separate run folders.',
            wraplength=theme.px(1050),
        ).pack(anchor='w', pady=15)

    def make_batch(self):
        page = self.batch_tab
        fields = ttk.Frame(page)
        fields.pack(fill='x')
        self.entry(fields, 0, 'folder', 'Recording folder', 'dir')
        self.entry(fields, 1, 'output', 'Output folder', 'dir')
        opts = ttk.Frame(page)
        opts.pack(fill='x', pady=8)
        for key, label, values in [
            ('batch_group', 'Group override', ('Auto', 'NH', 'HA', 'Reference')),
            ('batch_mode', 'Excerpts', ('first', 'all')),
        ]:
            ttk.Label(opts, text=label).pack(side='left', padx=(0, 6))
            ttk.Combobox(opts, textvariable=self.vars[key], values=values, state='readonly', width=14).pack(
                side='left', padx=(0, 16)
            )
        ttk.Label(opts, text='Seconds per excerpt').pack(side='left', padx=(0, 6))
        ttk.Entry(opts, textvariable=self.vars['length'], width=10).pack(side='left')
        ttk.Label(
            page,
            text='first = first excerpt of each recording; all = every consecutive chunk. Auto group uses NH/HA folder names.\nRefinement and CDS/ADS settings come from Prepare recording. Scan first to check the workload.',
            wraplength=theme.px(1100),
        ).pack(anchor='w', pady=(0, 8))
        self.button_bar(
            page,
            [
                ('Scan folder', self.scan_folder),
                ('Prepare batch', self.prepare_batch),
                ('Resume batch', self.resume_batch),
                ('Stop after current excerpt', self.cancel.set),
                ('Open selected run', self.open_batch_run),
            ],
        )
        self.batch_tree = self.table(
            page,
            ('source', 'group', 'offset', 'status', 'detail'),
            ('Recording', 'Group', 'Offset s', 'Status', 'Details'),
            (310, 70, 80, 100, 400),
        )
        self.batch_tree.bind('<Double-1>', lambda e: self.open_batch_run())

    def table(self, page, cols, titles, widths):
        frame = ttk.Frame(page)
        frame.pack(fill='both', expand=True)
        tree = ttk.Treeview(frame, columns=cols, show='headings', selectmode='browse', height=9)
        for c, title, width in zip(cols, titles, widths):
            tree.heading(c, text=title)
            tree.column(c, width=theme.px(width), anchor='w')
        scroll = ttk.Scrollbar(frame, orient='vertical', command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(side='left', fill='both', expand=True)
        scroll.pack(side='right', fill='y')
        return tree

    def make_review(self):
        page = self.review_tab
        self.button_bar(
            page,
            [
                ('Load run', self.choose_run),
                ('Open selection in Praat', self.praat),
                ('Finish and save Praat', self.finish_praat),
                ('Reload', self.reload),
                ('Align to speaker tier', self.align),
                ('Run folder', self.folder),
            ],
        )
        filters = ttk.Frame(page)
        filters.pack(fill='x', pady=5)
        ttk.Label(filters, text='Show').pack(side='left', padx=(0, 6))
        combo = ttk.Combobox(
            filters,
            textvariable=self.vars['filter'],
            values=('Needs review', 'Flagged first', 'All', 'Approved', 'Excluded'),
            state='readonly',
            width=18,
        )
        combo.pack(side='left')
        combo.bind('<<ComboboxSelected>>', lambda e: self.render())
        ttk.Checkbutton(filters, text='Auto reload saved TextGrid', variable=self.autoreload).pack(side='left', padx=12)
        ttk.Checkbutton(filters, text='Play after Next', variable=self.autoplay).pack(side='left', padx=8)
        self.tree = self.table(
            page,
            ('interval', 'start', 'end', 'speaker', 'valence', 'arousal', 'flags', 'review'),
            ('Candidate', 'Start s', 'End s', 'Speaker and listener', 'Valence', 'Arousal', 'Flags', 'Review'),
            (70, 75, 75, 170, 80, 80, 240, 95),
        )
        self.tree.tag_configure('approved', foreground='#27603c')
        self.tree.tag_configure('flagged', foreground='#9b5111')
        self.tree.tag_configure('excluded', foreground='#6b6b6b')
        self.tree.bind('<<TreeviewSelect>>', self.select)
        self.canvas = tk.Canvas(page, height='84p', background=theme.SURFACE, highlightthickness=0)
        self.canvas.pack(fill='x', pady=5)
        ttk.Label(page, textvariable=self.detail, wraplength=theme.px(1160)).pack(anchor='w')
        ttk.Label(page, textvariable=self.evidence, wraplength=theme.px(1160)).pack(anchor='w', pady=4)
        form = ttk.Frame(page)
        form.pack(fill='x', pady=5)
        for key, label, width in [
            ('speaker', 'Speaker and listener', 22),
            ('valence', 'Valence', 10),
            ('arousal', 'Arousal', 10),
        ]:
            ttk.Label(form, text=label).pack(side='left', padx=(0, 6))
            combo = self.word_combo(form, key, width)
            combo.pack(side='left', padx=(0, 12))
            self.invalid_targets[key].append((combo, 'TCombobox', 'Invalid.TCombobox'))
        ttk.Button(form, text='Save labels  Ctrl+S', command=self.save_labels).pack(side='left', padx=4)
        ttk.Button(form, text='Play context  F5', command=self.play).pack(side='left', padx=4)
        bounds = ttk.Frame(page)
        bounds.pack(fill='x', pady=4)
        for key, label in [('start', 'Start seconds'), ('end', 'End seconds')]:
            ttk.Label(bounds, text=label).pack(side='left', padx=(0, 5))
            ttk.Entry(bounds, textvariable=self.vars[key], width=12).pack(side='left', padx=(0, 10))
        ttk.Button(bounds, text='Apply boundaries to all tiers', command=self.boundaries).pack(side='left', padx=4)
        ttk.Button(bounds, text='Exclude selected', command=self.exclude).pack(side='left', padx=4)
        bottom = ttk.Frame(page)
        bottom.pack(fill='x', pady=5)
        ttk.Label(bottom, text='Reviewer ID').pack(side='left')
        reviewer = ttk.Entry(bottom, textvariable=self.vars['reviewer'], width=15)
        reviewer.pack(side='left', padx=6)
        self.invalid_targets['reviewer'].append((reviewer, 'TEntry', 'Invalid.TEntry'))
        ttk.Button(bottom, text='Approve and next', style='Accent.TButton', command=self.approve_next).pack(
            side='left', padx=4
        )
        for text, fn in [
            ('Previous', lambda: self.next_candidate(-1)),
            ('Next', self.next_candidate),
            ('Export approved', self.export),
        ]:
            ttk.Button(bottom, text=text, command=fn).pack(side='left', padx=4)
        ttk.Label(bottom, textvariable=self.approval_message, style='Error.TLabel').pack(side='left', padx=8)
        ttk.Label(
            page,
            text='Ctrl+Enter: save, approve, next • Ctrl+arrows: navigate • F6: Praat. Finish Praat before app edits or approval.\nValence and arousal remain human labels. Suggested CDS/ADS is not a validated probability.',
            wraplength=theme.px(1100),
        ).pack(anchor='w', pady=(4, 0))

    def word_combo(self, parent, key, width):
        """A read-only list showing words while the form variable keeps the stored code."""
        words = ui_text.FIELDS[key]
        shown = tk.StringVar(value=ui_text.show(key, self.vars[key].get()))
        combo = ttk.Combobox(parent, textvariable=shown, values=tuple(words.values()), state='readonly', width=width)
        combo.bind('<<ComboboxSelected>>', lambda e: self.vars[key].set(ui_text.code_for(key, shown.get())))
        self.vars[key].trace_add('write', lambda *a: shown.set(ui_text.show(key, self.vars[key].get())))
        combo.shown = shown
        return combo

    def mark_missing(self, keys):
        """Outline the fields that block approval; each clears when it is changed."""
        for key, targets in self.invalid_targets.items():
            for widget, normal, invalid in targets:
                try:
                    widget.configure(style=invalid if key in keys else normal)
                except tk.TclError:
                    pass

    def clear_missing(self, key):
        for widget, normal, _invalid in self.invalid_targets.get(key, ()):
            try:
                widget.configure(style=normal)
            except tk.TclError:
                pass
        if not any(
            str(w.cget('style')).startswith('Invalid')
            for targets in self.invalid_targets.values()
            for w, _, _ in targets
        ):
            self.approval_message.set('')

    def mark_dirty(self, *args):
        if not self.filling:
            self.dirty = True
            self.schedule_draft()

    def guard(self, action):
        try:
            return action()
        except Exception as e:  # noqa: BLE001 - shown to the reviewer; unexpected errors are logged
            self.show_error('ADELA', errors.describe(e))
            return None

    def work(self, task):
        if self.busy:
            raise ValueError('Wait for the current job or stop the batch after its current excerpt.')
        self.busy = True
        self.cancel.clear()
        self.prepare_button.state(['disabled'])

        def worker():
            try:
                task()
            except Exception as e:  # noqa: BLE001 - shown to the reviewer; unexpected errors are logged
                self.events.put(('error', errors.describe(e)))
            finally:
                self.events.put(('idle',))

        threading.Thread(target=worker, daemon=True).start()

    def browse(self, key, kind):
        path = filedialog.askdirectory() if kind == 'dir' else filedialog.askopenfilename()
        if path:
            self.vars[key].set(path)
            if key in ('output', 'praat'):
                self.save_settings()

    def source_changed(self):
        """Fill the paired ITS whenever the WAV path changes, typed or browsed, unless the reviewer chose another ITS."""
        text = self.vars['source'].get().strip().strip('"')
        current = self.vars['its'].get().strip()
        if current in ('', self.its_auto):
            sibling = Path(text).with_suffix('.its') if text else None
            found = str(sibling) if sibling and sibling.suffix and sibling.is_file() else ''
            self.its_auto = found
            self.vars['its'].set(found)
        self.update_group_hint()

    def update_group_hint(self):
        text = self.vars['source'].get().strip().strip('"')
        if self.vars['group'].get() != 'Auto':
            self.group_hint.set('')
        elif not text:
            self.group_hint.set('Auto uses an NH or HA folder in the WAV path')
        else:
            group = batch.infer_group(text)
            self.group_hint.set(
                'Detected: '
                + group
                + (' (from the folder name)' if group != 'Reference' else ' (no NH or HA folder in the path)')
            )

    def prepare(self):
        def action():
            args = {k: v.get() for k, v in self.vars.items()}
            refine, suggest = self.refine.get(), self.suggest.get()
            self.require_output()
            self.save_settings()
            self.status.set('Preparing excerpt, suggestions, quality flags and Praat measurements...')

            def task():
                group = batch.infer_group(args['source']) if args['group'] == 'Auto' else args['group']
                run = core.prepare(
                    args['source'],
                    args['output'],
                    group,
                    float(args['offset']),
                    float(args['length']),
                    args['its'] or None,
                    refine=refine,
                    suggest=suggest,
                )
                self.events.put(('ready', run))

            self.work(task)

        self.guard(action)

    def scan_folder(self):
        def action():
            folder, output = self.vars['folder'].get(), self.vars['output'].get()
            self.require_output()
            self.save_settings()
            self.work(lambda: self.events.put(('scan', batch.scan(folder, output))))
            self.status.set('Scanning headers and WAV/ITS pairs...')

        self.guard(action)

    def prepare_batch(self):
        def action():
            args = {k: v.get() for k, v in self.vars.items()}
            refine, suggest = self.refine.get(), self.suggest.get()
            self.require_output()

            def task():
                path = batch.create(
                    args['folder'],
                    args['output'],
                    chunk=float(args['length']),
                    mode=args['batch_mode'],
                    group=args['batch_group'],
                    refine=refine,
                    suggest=suggest,
                )
                self.events.put(('batch_path', path))
                self.run_batch_task(path)

            self.work(task)
            self.status.set('Creating preparation queue...')

        self.guard(action)

    def run_batch_task(self, path):
        result = batch.run(
            path, progress=lambda i, n, j: self.events.put(('progress', i, n, dict(j))), cancelled=self.cancel.is_set
        )
        self.events.put(('batch_done', path, result))

    def resume_batch(self):
        path = filedialog.askdirectory(title='Choose a batch folder containing batch.json')
        if path:
            self.guard(
                lambda: self.work(lambda: (self.events.put(('batch_path', Path(path))), self.run_batch_task(path)))
            )

    def open_batch_run(self):
        def action():
            selection = self.batch_tree.selection()
            if not selection or not self.batch_path:
                raise ValueError('Select a prepared batch row first.')
            job = batch.load(self.batch_path)['jobs'][int(selection[0])]
            if not job.get('run'):
                raise ValueError('This excerpt has not completed preparation.')
            self.load_run(self.batch_path / job['run'])

        self.guard(action)

    def fill_batch(self, jobs):
        self.batch_tree.delete(*self.batch_tree.get_children())
        for i, j in enumerate(jobs):
            detail = j.get('error') or j.get('run') or f'{j.get("duration", j.get("length", 0)):.1f} seconds'
            self.batch_tree.insert(
                '',
                'end',
                iid=str(i),
                values=(
                    Path(j['source']).name,
                    j['group'],
                    f'{j.get("offset", 0):.1f}',
                    j.get('status', 'paired' if j.get('its') else 'no ITS'),
                    detail,
                ),
            )

    def poll(self):
        try:
            while True:
                ev = self.events.get_nowait()
                if self.handle_transcript_event(ev):
                    continue
                if self.handle_stage1_event(ev):
                    continue
                if ev[0] == 'idle':
                    self.busy = False
                    self.prepare_button.state(['!disabled'])
                    if self.closing:
                        self.close()
                        return
                elif ev[0] == 'error':
                    self.status.set(ev[1])
                    self.show_error('ADELA', ev[1])
                elif ev[0] == 'ready':
                    self.guard(lambda run=ev[1]: self.load_run(run))
                elif ev[0] == 'scan':
                    self.batch_path = None
                    self.fill_batch(ev[1])
                    count = sum(bool(r['its']) for r in ev[1])
                    self.status.set(
                        f'{len(ev[1])} WAV files found; {count} have ITS pairs. Choose first or all excerpts before preparing.'
                    )
                elif ev[0] == 'batch_path':
                    self.batch_path = Path(ev[1])
                    self.fill_batch(batch.load(self.batch_path)['jobs'])
                elif ev[0] == 'progress':
                    i, n, j = ev[1:]
                    self.fill_batch(batch.load(self.batch_path)['jobs'])
                    self.status.set(f'Batch {i}/{n}: {j["status"]} | {Path(j["source"]).name} | {j.get("error", "")}')
                elif ev[0] == 'batch_done':
                    self.batch_path = Path(ev[1])
                    self.fill_batch(ev[2]['jobs'])
                    done = sum(j['status'] == 'done' for j in ev[2]['jobs'])
                    self.status.set(
                        f'Batch saved: {done}/{len(ev[2]["jobs"])} completed. Resume continues unfinished jobs. {self.batch_path}'
                    )
        except queue.Empty:
            pass
        self.root.after(300, self.poll)

    def require_output(self):
        if not self.vars['output'].get().strip():
            raise ValueError('Choose an output folder first (Browse next to Output folder).')

    def require_run(self):
        if self.run is None:
            raise ValueError('Prepare or load a run first.')

    def praat_active(self):
        return self.praat_process is not None and self.praat_process.poll() is None

    def require_editable(self):
        self.require_run()
        if self.praat_active():
            raise ValueError('Finish and save Praat before editing or approving in the app.')

    def choose_run(self):
        if self.praat_active():
            self.show_info('Praat review', 'Finish and save Praat before switching runs.')
            return
        path = filedialog.askdirectory(title='Choose a run folder containing run.json')
        if path:
            self.guard(lambda: self.load_run(path))

    def load_run(self, path):
        if self._transcript_operation is not None and self.busy:
            raise ValueError('Stop transcription and wait for it to finish before switching runs.')
        candidate = Path(path).resolve()
        if self.praat_active():
            raise ValueError('Finish Praat before loading a run.')
        core.load_run(candidate)
        self.cancel_autosave()
        if not self.autosave_form():
            raise ValueError('Save or reset the current form before switching runs.')
        self.stop_audio()
        changed_run = self.run != candidate
        if changed_run:
            self.undo_tokens = []
            self.vars['reviewer'].set('')
            self.vars['filter'].set('All')
            self.tree.selection_remove(*self.tree.selection())
        self.run = candidate
        self.dirty = False
        self.focused_index = None
        self.reload_impl()
        self.tabs.select(self.guided_tab)
        self.draft_notice()

    def reload(self):
        self.cancel_autosave()
        self.dirty = False
        self.guard(self.reload_impl)

    def reload_impl(self):
        self.require_run()
        self.meta, self.rows, self.reviews = core.load_run(self.run)
        self.grid_hash = core.digest(self.run / 'annotations.TextGrid')
        stat = (self.run / 'annotations.TextGrid').stat()
        self.file_stamp = (stat.st_mtime_ns, stat.st_size)
        self.notes = (
            json.loads((self.run / 'suggestions.json').read_text(encoding='utf-8'))
            if (self.run / 'suggestions.json').exists()
            else []
        )
        self.quality = {q['interval'] - 1: q for q in automation.quality_metrics(self.run / 'excerpt.wav', self.rows)}
        self.rate, self.samples = core.mono_audio(self.run / 'excerpt.wav')
        self.filling = True
        for key, value in [
            ('source', self.meta['source']),
            ('its', self.meta.get('its_source') or ''),
            ('group', self.meta['group']),
            ('offset', str(self.meta['source_offset'])),
        ]:
            self.vars[key].set(value)
        self.excluded = self.read_excluded()
        self.filling = False
        self.dirty = False
        self.render()
        self.load_transcript_for_run()
        approved = sum(self.is_approved(r) for r in self.rows)
        count = sum(self.is_candidate(r) for r in self.rows)
        excluded = f' | {len(self.excluded)} excluded' if self.excluded else ''
        self.review_progress.set(f'{approved} of {count} candidates approved. Unknown labels remain for review.')
        self.status.set(
            f'{self.run.name} | {self.meta["group"]} | {count} candidates | {approved} approved{excluded} | source offset {self.meta["source_offset"]:.3f} s'
        )

    @staticmethod
    def is_candidate(row):
        return any(row[t] for t in core.TIERS)

    def is_approved(self, row):
        return core.valid(row) and core.signature(row) in self.reviews

    def read_excluded(self):
        """Intervals excluded in the app whose labels are still empty (an undo brings them back)."""
        indices = set()
        try:
            with (self.run / 'activity.jsonl').open(encoding='utf-8') as stream:
                for line in stream:
                    try:
                        event = json.loads(line)
                    except ValueError:
                        continue
                    if (
                        isinstance(event, dict)
                        and event.get('action') == 'excluded'
                        and isinstance(event.get('interval'), int)
                    ):
                        indices.add(event['interval'] - 1)
        except OSError:
            return set()
        return {i for i in indices if 0 <= i < len(self.rows) and not self.is_candidate(self.rows[i])}

    def display_numbers(self):
        """Number reviewable intervals 1, 2, 3 in time order; excluded ones keep their number."""
        order = [i for i, r in enumerate(self.rows) if self.is_candidate(r) or i in self.excluded]
        return {i: n for n, i in enumerate(order, 1)}

    def pending(self):
        return [i for i, r in enumerate(self.rows) if self.is_candidate(r) and not self.is_approved(r)]

    def advance_after(self, index):
        """Select the next candidate that still needs review, or report that none are left."""
        pending = self.pending()
        if not pending:
            self.all_reviewed()
            return None
        target = str(next((i for i in pending if i > index), pending[0]))
        if target not in self.tree.get_children():
            self.vars['filter'].set('Needs review')
            self.render()
        self.tree.selection_set(target)
        self.tree.see(target)
        return int(target)

    def all_reviewed(self):
        approved = sum(self.is_approved(r) for r in self.rows)
        message = (
            f'All candidates reviewed: {approved} approved'
            + (f', {len(self.excluded)} excluded' if self.excluded else '')
            + '. Choose Export approved when you are ready.'
        )
        self.review_progress.set(message)
        self.status.set(message)
        self.show_info('All candidates reviewed', message)

    def render(self):
        if self.run is None:
            return
        if self.dirty:
            self.status.set('Save or reload edits before changing the review filter.')
            return
        selected = self.tree.selection()
        selected = selected[0] if selected else None
        self.tree.delete(*self.tree.get_children())
        items = []
        show = self.vars['filter'].get()
        numbers = self.display_numbers()
        for i, r in enumerate(self.rows):
            excluded = i in self.excluded
            if (show == 'Excluded') != excluded or not excluded and not self.is_candidate(r):
                continue
            approved = self.is_approved(r)
            flags = sorted(
                set(self.quality.get(i, {}).get('flags', []) + automation.evidence_for(r, self.notes).get('flags', []))
            )
            if show == 'Needs review' and approved:
                continue
            if show == 'Approved' and not approved:
                continue
            items.append((i, r, approved, flags))
        if show == 'Flagged first':
            items.sort(key=lambda x: (not bool(x[3]), x[0]))
        for i, r, approved, flags in items:
            review = 'Excluded' if i in self.excluded else 'Approved' if approved else 'Needs review'
            tag = 'excluded' if i in self.excluded else 'approved' if approved else 'flagged' if flags else ''
            words = [
                ui_text.show(field, r[tier]) if r[tier] else ''
                for field, tier in (('speaker', 'speaker_speech'), ('valence', 'valence'), ('arousal', 'arousal'))
            ]
            self.tree.insert(
                '',
                'end',
                iid=str(i),
                values=(
                    numbers[i],
                    f'{r["start"]:.3f}',
                    f'{r["end"]:.3f}',
                    *words,
                    ', '.join(flags).replace('_', ' '),
                    review,
                ),
                tags=(tag,),
            )
        ids = self.tree.get_children()
        if ids:
            self.tree.selection_set(selected if selected in ids else ids[0])

    def selected_index(self):
        self.require_run()
        if not self.tree.selection():
            raise ValueError('Select a candidate first.')
        return int(self.tree.selection()[0])

    def select(self, event=None):
        if not self.tree.selection():
            return
        index = int(self.tree.selection()[0])
        if self.dirty:
            if self.focused_index is not None and str(self.focused_index) in self.tree.get_children():
                if index != self.focused_index:
                    self.tree.selection_set(str(self.focused_index))
            self.status.set('Unsaved edits retained. Save or Reload before selecting another candidate.')
            return
        self.focused_index = index
        self.stop_audio()
        numbers = self.display_numbers()
        approved = sum(self.is_approved(r) for r in self.rows)
        excluded = f' | {len(self.excluded)} excluded' if self.excluded else ''
        done = 'All candidates reviewed | ' if not self.pending() else ''
        if index in numbers:
            self.review_progress.set(
                f'{done}Candidate {numbers[index]} of {len(numbers)} | {approved} approved{excluded}'
                + (' | this one is excluded' if index in self.excluded else '')
            )
        row = self.rows[index]
        self.filling = True
        for key, tier in [('speaker', 'speaker_speech'), ('valence', 'valence'), ('arousal', 'arousal')]:
            self.vars[key].set(row[tier])
        self.vars['start'].set(f'{row["start"]:.6f}')
        self.vars['end'].set(f'{row["end"]:.6f}')
        self.filling = False
        self.dirty = False
        self.approval_message.set('')
        self.mark_missing(())
        self.detail.set(
            f'TextGrid interval {index + 1} | Excerpt {row["start"]:.3f}–{row["end"]:.3f} s | Original {self.meta["source_offset"] + row["start"]:.3f}–{self.meta["source_offset"] + row["end"]:.3f} s'
        )
        self.evidence.set(ui_text.suggestion_text(automation.evidence_for(row, self.notes)))
        self.draw(row)
        self.update_transcript_selection(row)

    def draw(self, row):
        a = max(0, row['start'] - 1)
        b = min(self.meta['duration'], row['end'] + 1)
        self.wave_views = [
            waveform.draw_interval(canvas, self.samples, self.rate, a, b, row['start'], row['end'])
            for canvas in (self.canvas, self.guided_canvas)
        ]

    def save_labels_impl(self, approve=False):
        self.require_editable()
        idx = self.selected_index()
        _, rows, _ = core.load_run(self.run)
        if rows != self.rows:
            raise ValueError('TextGrid changed externally. Reload before saving.')
        start, end = self.form_times()
        if abs(start - rows[idx]['start']) > 1e-6 or abs(end - rows[idx]['end']) > 1e-6:
            raise ValueError(
                'The start or end time was edited but not applied. Choose Apply boundaries first, or Reset form to discard the change.'
            )
        rows[idx].update(
            speaker_speech=self.vars['speaker'].get(),
            valence=self.vars['valence'].get(),
            arousal=self.vars['arousal'].get(),
        )
        if approve:
            missing = ([] if self.vars['reviewer'].get().strip() else ['reviewer ID']) + core.missing_labels(rows[idx])
            if missing:
                raise ValueError('Cannot approve yet. Missing: ' + ', '.join(missing) + '.')

        def operation():
            core.save_annotations(self.run, rows, self.grid_hash)
            if approve:
                core.approve(self.run, idx, self.vars['reviewer'].get())

        self.record_edit(operation)
        self.reload_impl()
        if str(idx) in self.tree.get_children():
            self.tree.selection_set(str(idx))
        return idx

    def form_times(self):
        try:
            start, end = float(self.vars['start'].get()), float(self.vars['end'].get())
        except ValueError:
            raise ValueError('Start and end must be numbers of seconds, for example 12.5.') from None
        if not all(math.isfinite(value) for value in (start, end)):
            raise ValueError('Start and end must be numbers of seconds, for example 12.5.')
        return start, end

    def save_labels(self):
        self.guard(self.save_labels_impl)

    def approval_missing(self):
        """Form keys and names of what still blocks approval, in form order."""
        row = dict(
            speaker_speech=self.vars['speaker'].get(),
            valence=self.vars['valence'].get(),
            arousal=self.vars['arousal'].get(),
        )
        names = ([] if self.vars['reviewer'].get().strip() else ['reviewer ID']) + core.missing_labels(row)
        keys = {
            'reviewer ID': 'reviewer',
            'speaker and listener': 'speaker',
            'valence': 'valence',
            'arousal': 'arousal',
        }
        return [keys[n] for n in names], names

    def approve_next(self):
        def action():
            self.require_editable()
            keys, names = self.approval_missing()
            if keys:
                self.mark_missing(keys)
                message = 'Cannot approve yet. Missing: ' + ', '.join(names) + '.'
                self.approval_message.set(message)
                self.status.set(message)
                self.root.bell()
                return
            self.approval_message.set('')
            idx = self.save_labels_impl(approve=True)
            following = self.advance_after(idx)
            if self.autoplay.get() and following is not None:
                self.root.after(50, self.play)

        self.guard(action)

    def boundaries(self):
        def action():
            self.require_editable()
            idx = self.selected_index()
            labels = dict(
                speaker_speech=self.vars['speaker'].get(),
                valence=self.vars['valence'].get(),
                arousal=self.vars['arousal'].get(),
            )
            start, end = self.form_times()
            self.record_edit(lambda: core.set_boundaries(self.run, idx, start, end, self.grid_hash, labels=labels))
            self.reload_impl()
            if str(idx) in self.tree.get_children():
                self.tree.selection_set(str(idx))

        self.guard(action)

    def align(self):
        def action():
            self.require_editable()
            if self.dirty:
                raise ValueError('Save or Reload current form edits before aligning tiers.')
            self.record_edit(lambda: core.synchronize_tiers(self.run, core.digest(self.run / 'annotations.TextGrid')))
            self.reload_impl()

        self.guard(action)

    def exclude(self):
        def action():
            self.require_editable()
            idx = self.selected_index()
            _, rows, _ = core.load_run(self.run)
            if rows != self.rows:
                raise ValueError('Reload changed annotations before excluding.')
            if not self.is_candidate(rows[idx]):
                raise ValueError('This interval is already excluded.')
            number = self.display_numbers().get(idx, idx + 1)
            row = rows[idx]
            if not self.show_dialog(
                messagebox.askyesno,
                'Exclude interval',
                f'Exclude candidate {number} ({row["start"]:.3f} to {row["end"]:.3f} s)?\n\n'
                'Its labels are cleared and it leaves the review queue. Undo last change restores it, '
                'and Show: Excluded on the Review samples tab lists excluded intervals.',
            ):
                self.status.set('Exclusion cancelled. Nothing was changed.')
                return
            previous = {t: row[t] for t in core.TIERS}
            row.update(**{t: '' for t in core.TIERS})
            self.record_edit(
                lambda: core.save_annotations(
                    self.run,
                    rows,
                    self.grid_hash,
                    action='excluded',
                    interval=idx + 1,
                    start=row['start'],
                    end=row['end'],
                    labels=previous,
                )
            )
            self.reload_impl()
            if self.vars['filter'].get() == 'Excluded':
                self.vars['filter'].set('All')
                self.render()
            self.advance_after(idx)

        self.guard(action)

    def next_candidate(self, direction=1):
        def action():
            if self.dirty:
                raise ValueError('Save or reload current edits before navigating.')
            ids = self.tree.get_children()
            selected = str(self.selected_index())
            if not ids:
                return
            target = ids[(ids.index(selected) + direction) % len(ids)]
            self.tree.selection_set(target)
            self.tree.see(target)
            if self.praat_active():
                row = self.rows[int(target)]
                core.navigate_praat(self.vars['praat'].get(), self.run, row['start'], row['end'])
            if self.autoplay.get():
                self.root.after(50, self.play)

        self.guard(action)

    def play(self):
        def action():
            row = self.rows[self.selected_index()]
            self.play_range(row['start'], row['end'], context=1.0)

        self.guard(action)

    def praat(self):
        def action():
            self.require_run()
            if self.dirty:
                raise ValueError('Save form edits before opening Praat.')
            self.stop_audio()
            self.cancel_autosave()
            row = self.rows[self.selected_index()]
            if self.praat_active():
                core.navigate_praat(self.vars['praat'].get(), self.run, row['start'], row['end'])
            else:
                if not Path(self.vars['praat'].get()).is_file():
                    raise ValueError('Select your installed Praat executable before opening the editor.')
                if core.running_praat_pids():
                    raise ValueError('Close any existing Praat window before starting the ADELA review session.')
                self.praat_backup = core.backup_annotations(self.run)
                process = core.open_praat(self.vars['praat'].get(), self.run, row['start'], row['end'])
                self.praat_process = process
                self.praat_baseline = core.digest(self.run / 'annotations.TextGrid')
                self.praat_completion = None
                self.praat_script_name = 'open_review.praat'
            self.status.set('Praat review active. Finish and save Praat before editing or approving in this app.')

        self.guard(action)

    def finish_praat(self):
        def action():
            self.require_run()
            if not self.praat_active():
                if self.praat_process is not None:
                    self.handle_praat_exit()
                else:
                    raise ValueError('No app controlled Praat session is open.')
                return
            core.require_single_praat()
            token = uuid.uuid4().hex
            marker = self.run / ('.anvurel-finish-' + token + '.done')
            script = core.review_script(self.run, close=True, completion_path=marker, completion_token=token)
            subprocess.Popen([str(Path(self.vars['praat'].get()).resolve()), '--send', str(script)])
            self.praat_completion = (marker, token)
            self.praat_script_name = script.name
            self.status.set('Saving the dedicated Praat session. The app reloads when it closes.')

        self.guard(action)

    def handle_praat_exit(self):
        if self.praat_process is None or self.praat_process.poll() is None:
            return
        self.praat_process = None
        marker, token = self.praat_completion or (None, None)
        confirmed = False
        if marker is not None:
            try:
                confirmed = marker.read_text(encoding='utf-8').strip() == token
            except OSError:
                pass
            try:
                if marker.resolve().parent == self.run.resolve() and marker.name.startswith('.anvurel-finish-'):
                    marker.unlink(missing_ok=True)
            except OSError:
                pass
        self.praat_completion = None
        script = self.praat_script_name or 'open_review.praat'
        backup = f'\n\nRecovery backup: {self.praat_backup}' if self.praat_backup else ''
        baseline = self.praat_baseline
        self.praat_baseline = None
        changed = False
        try:
            changed = baseline is not None and core.digest(self.run / 'annotations.TextGrid') != baseline
        except OSError:
            pass
        if self.dirty:
            self.status.set('Praat closed while the form has unsaved edits. Review them before reloading.')
            self.show_warning(
                'Praat session ended',
                f'Praat session script: {script}\n\nThe form has unsaved edits. ADELA kept them in place. Check the saved TextGrid before continuing.{backup}',
            )
            return
        if confirmed:
            try:
                self.reload_impl()
                self.status.set('Praat edits were saved and reloaded.')
            except Exception as error:  # noqa: BLE001 - shown to the reviewer; unexpected errors are logged
                self.status.set('Praat save was reported, but the TextGrid could not be reloaded.')
                self.show_warning(
                    'Praat save needs attention',
                    f'Praat reported that it saved the TextGrid, but ADELA could not reload it: {errors.describe(error)}\n\nPraat session script: {script}{backup}',
                )
            return
        if changed:
            try:
                self.reload_impl()
                self.status.set(
                    'Praat closed without a save confirmation. The changed TextGrid was reloaded; check it before continuing.'
                )
            except Exception as error:  # noqa: BLE001 - shown to the reviewer; unexpected errors are logged
                self.status.set('Praat closed without a save confirmation and the changed TextGrid needs attention.')
                self.show_warning(
                    'Praat save needs attention',
                    f'Praat closed without confirming the save. The TextGrid changed but ADELA could not reload it: {errors.describe(error)}\n\nPraat session script: {script}{backup}',
                )
                return
        else:
            self.status.set(
                'Praat closed without Finish and save. Existing labels were kept; Praat edits may not have been saved.'
            )
        self.show_warning(
            'Praat closed without Finish and save',
            f'Praat closed without confirming a save. {"A changed TextGrid was reloaded; check it now." if changed else "The TextGrid did not change, so Praat edits may have been lost."}\n\nPraat session script: {script}{backup}',
        )

    def watch(self):
        try:
            if self.praat_process is not None and self.praat_process.poll() is not None:
                self.handle_praat_exit()
            elif self.run:
                stat = (self.run / 'annotations.TextGrid').stat()
                stamp = (stat.st_mtime_ns, stat.st_size)
                if self.autoreload.get() and stamp != self.file_stamp:
                    if self.dirty:
                        self.status.set(
                            'TextGrid changed externally. Unsaved form retained; Reload discards that form.'
                        )
                    else:
                        try:
                            self.reload_impl()
                        except Exception as e:  # noqa: BLE001 - shown to the reviewer; unexpected errors are logged
                            self.file_stamp = stamp
                            self.status.set(
                                'Saved TextGrid needs attention: '
                                + errors.describe(e)
                                + ' Use Align to speaker tier if appropriate.'
                            )
        except OSError as e:
            self.status.set(str(e))
        self.root.after(1000, self.watch)

    def export(self):
        def action():
            self.require_editable()
            if self.dirty:
                raise ValueError('Save or reload form edits before export.')
            dest = core.export(self.run)
            self.status.set('Export complete: ' + str(dest))
            self.show_info('Export complete', str(dest))

        self.guard(action)

    def folder(self):
        self.guard(lambda: (self.require_run(), os.startfile(self.run)))


def main():
    import multiprocessing

    multiprocessing.freeze_support()  # the Stage 1 block scan reads ITS files in worker processes
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepare', metavar='WAV')
    parser.add_argument('--its')
    parser.add_argument('--output', default=str(DATA_DIR / 'automation_runs'))
    parser.add_argument('--group', choices=['Auto', 'NH', 'HA', 'Reference'], default='Auto')
    parser.add_argument('--offset', type=float, default=0)
    parser.add_argument('--length', type=float, default=300)
    parser.add_argument('--no-refine', action='store_true')
    parser.add_argument('--no-suggest', action='store_true')
    parser.add_argument('--batch', metavar='FOLDER')
    parser.add_argument('--mode', choices=['first', 'all'], default='first')
    parser.add_argument('--resume', metavar='BATCH_FOLDER')
    parser.add_argument('--export', metavar='RUN_FOLDER')
    parser.add_argument('--sync', metavar='RUN_FOLDER')
    parser.add_argument('--load', metavar='RUN_FOLDER')
    parser.add_argument('--pilot', action='store_true', help='Open the latest prepared pilot in this project')
    parser.add_argument('--stage1', metavar='PROJECT', help='Open a Stage 1 project in the Stage 1 blocks tab')
    args = parser.parse_args()
    if args.prepare:
        print(
            core.prepare(
                args.prepare,
                args.output,
                args.group if args.group != 'Auto' else batch.infer_group(args.prepare),
                args.offset,
                args.length,
                args.its,
                refine=not args.no_refine,
                suggest=not args.no_suggest,
            )
        )
    elif args.batch or args.resume:
        path = (
            Path(args.resume)
            if args.resume
            else batch.create(
                args.batch,
                args.output,
                chunk=args.length,
                mode=args.mode,
                group=args.group,
                refine=not args.no_refine,
                suggest=not args.no_suggest,
            )
        )
        print('Batch:', path, flush=True)
        batch.run(path, progress=lambda i, n, j: print(f'{i}/{n}: {j["status"]} {Path(j["source"]).name}', flush=True))
    elif args.export:
        print(core.export(args.export))
    elif args.sync:
        core.synchronize_tiers(args.sync)
        print('Aligned:', args.sync)
    else:
        theme.dpi_aware()
        root = tk.Tk()
        app = Application(root)
        if args.stage1:
            app.tabs.select(app.stage1_tab)
            app.guard(lambda: app.stage1_load(args.stage1))
        elif args.load:
            app.guard(lambda: app.load_run(args.load))
        elif args.pilot:
            pointer = DATA_DIR / 'latest_pilot.json'
            if pointer.exists():
                data = json.loads(pointer.read_text(encoding='utf-8'))
                app.guard(lambda: app.load_run(pointer.parent / data['run']))
            else:
                app.status.set('No saved pilot yet. Prepare a recording or load an existing run.')
        root.mainloop()


if __name__ == '__main__':
    main()
