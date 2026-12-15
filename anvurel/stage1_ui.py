"""Stage 1 tab: project settings, eligible block list, and block and target playback."""

import os
import secrets
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

import blocks
import stage1_settings
import theme
import waveform

MAX_ROWS = 2000
CHOICES = {'stage1_group': ('All', 'NH', 'HA'), 'stage1_split': ('All', 'GS', 'training')}
THRESHOLD_KEYS = (
    ('block_min_targets', 'Minimum targets per block'),
    ('block_min_targets_fallback', 'Fallback minimum'),
    ('fallback_if_eligible_below', 'Use fallback when a family has fewer eligible blocks than'),
)


class Stage1UIMixin:
    def init_stage1(self):
        self.stage1_project = None
        self.stage1_settings = None
        self.stage1_meta = None
        self.stage1_rows = []
        self.stage1_block = None
        self.stage1_items = []
        names = ['stage1_project', 'stage1_data', 'stage1_participants', 'stage1_family'] + [
            k for k, _ in THRESHOLD_KEYS
        ]
        self.stage1_vars = {name: tk.StringVar(value='') for name in names}
        self.stage1_vars['stage1_family'].set('All')
        for name, values in CHOICES.items():
            self.stage1_vars[name] = tk.StringVar(value=values[0])
        self.stage1_summary = tk.StringVar(value='Create or open a Stage 1 project. Recordings are only read.')
        self.stage1_info = tk.StringVar(value='Select a block to see its segments.')

    def make_stage1(self):
        page = self.stage1_tab
        v = self.stage1_vars
        top = ttk.Frame(page)
        top.pack(fill='x')
        ttk.Label(top, text='Project folder').grid(row=0, column=0, sticky='w', padx=(0, 8), pady=3)
        ttk.Entry(top, textvariable=v['stage1_project'], state='readonly').grid(row=0, column=1, sticky='ew', pady=3)
        bar = ttk.Frame(top)
        bar.grid(row=0, column=2, padx=(8, 0))
        ttk.Button(bar, text='New project', command=self.stage1_new).pack(side='left', padx=(0, 4))
        ttk.Button(bar, text='Open project', command=self.stage1_open).pack(side='left')
        for row, (key, label, kind) in enumerate(
            (('stage1_data', 'Data folder (read only)', 'dir'), ('stage1_participants', 'Participant sheet', 'file')), 1
        ):
            ttk.Label(top, text=label).grid(row=row, column=0, sticky='w', padx=(0, 8), pady=3)
            ttk.Entry(top, textvariable=v[key]).grid(row=row, column=1, sticky='ew', pady=3)
            ttk.Button(top, text='Browse', command=lambda key=key, kind=kind: self.stage1_browse(key, kind)).grid(
                row=row, column=2, sticky='w', padx=(8, 0)
            )
        top.columnconfigure(1, weight=1)
        rule = ttk.Frame(page)
        rule.pack(fill='x', pady=4)
        for key, label in THRESHOLD_KEYS:
            ttk.Label(rule, text=label).pack(side='left', padx=(0, 4))
            ttk.Entry(rule, textvariable=v[key], width=5).pack(side='left', padx=(0, 12))
        ttk.Button(rule, text='Save settings and scan blocks', command=self.stage1_scan).pack(side='left')
        coding = ttk.Frame(page)
        coding.pack(fill='x', pady=4)
        ttk.Label(coding, text='Coding', style='Strong.TLabel').pack(side='left', padx=(0, 8))
        for text, command in (
            ('Create assignment', self.coding_create_assignment),
            ('Review queues', self.coding_queues),
            ('Agreement report', self.coding_agreement),
        ):
            ttk.Button(coding, text=text, command=command).pack(side='left', padx=(0, 6))
        filters = ttk.Frame(page)
        filters.pack(fill='x', pady=4)
        for key, label in (('stage1_group', 'Group'), ('stage1_split', 'Split')):
            ttk.Label(filters, text=label).pack(side='left', padx=(0, 4))
            box = ttk.Combobox(filters, textvariable=v[key], values=CHOICES[key], state='readonly', width=9)
            box.pack(side='left', padx=(0, 12))
            box.bind('<<ComboboxSelected>>', lambda e: self.stage1_render())
        ttk.Label(filters, text='Family').pack(side='left', padx=(0, 4))
        self.stage1_family_box = ttk.Combobox(
            filters, textvariable=v['stage1_family'], values=('All',), state='readonly', width=10
        )
        self.stage1_family_box.pack(side='left', padx=(0, 12))
        self.stage1_family_box.bind('<<ComboboxSelected>>', lambda e: self.stage1_render())
        ttk.Label(filters, textvariable=self.stage1_summary, wraplength=theme.px(760)).pack(side='left', padx=8)
        lists = ttk.Frame(page)
        lists.pack(fill='both', expand=True)
        self.stage1_tree = self._stage1_table(
            lists,
            ('family', 'split', 'recording', 'block', 'start', 'duration', 'fan', 'man', 'threshold'),
            ('Family', 'Split', 'Recording', 'Block', 'Start s', 'Length s', 'FAN', 'MAN', 'Minimum'),
            (60, 62, 190, 55, 80, 65, 45, 45, 65),
            side='left',
        )
        self.stage1_tree.bind('<<TreeviewSelect>>', self.stage1_select)
        self.stage1_segments = self._stage1_table(
            lists,
            ('target', 'speaker', 'start', 'end', 'duration', 'role'),
            ('Target', 'Speaker', 'Start s', 'End s', 'Length s', 'Role'),
            (50, 60, 85, 85, 60, 70),
            side='right',
        )
        self.stage1_segments.tag_configure('context', foreground='#6b6b6b')
        self.stage1_segments.bind('<<TreeviewSelect>>', lambda e: self.stage1_draw())
        self.stage1_canvas = tk.Canvas(page, height='84p', background=theme.SURFACE, highlightthickness=0)
        self.stage1_view = None
        self.stage1_canvas.pack(fill='x', pady=5)
        self.stage1_canvas.bind('<Configure>', lambda e: self.stage1_draw())
        ttk.Label(page, textvariable=self.stage1_info, wraplength=theme.px(1150)).pack(anchor='w')
        sound = ttk.Frame(page)
        sound.pack(fill='x', pady=4)
        for label, command in (
            ('Play block', self.stage1_play_block),
            ('Play selected segment', self.stage1_play_segment),
            ('Play segment with context', lambda: self.stage1_play_segment(context=True)),
            ('Stop', self.stop_audio),
        ):
            ttk.Button(sound, text=label, command=command).pack(side='left', padx=(0, 6))
        ttk.Label(
            page,
            text='Targets are FAN or MAN segments of at least the minimum length; other segments are context, shown and playable '
            'but not coded. LENA times and labels are shown as stored, and boundaries are not edited in Stage 1.',
            wraplength=theme.px(1150),
        ).pack(anchor='w', pady=(2, 0))

    def _stage1_table(self, parent, cols, titles, widths, side):
        frame = ttk.Frame(parent)
        frame.pack(side=side, fill='both', expand=True, padx=(0, 6) if side == 'left' else 0)
        tree = ttk.Treeview(frame, columns=cols, show='headings', selectmode='browse', height=8)
        for c, title, width in zip(cols, titles, widths):
            tree.heading(c, text=title)
            tree.column(c, width=theme.px(width), anchor='w')
        scroll = ttk.Scrollbar(frame, orient='vertical', command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(side='left', fill='both', expand=True)
        scroll.pack(side='right', fill='y')
        return tree

    # Project and settings

    def stage1_browse(self, key, kind):
        path = (
            filedialog.askdirectory()
            if kind == 'dir'
            else filedialog.askopenfilename(filetypes=[('Excel workbook', '*.xlsx')])
        )
        if path:
            self.stage1_vars[key].set(path)

    def stage1_new(self):
        path = filedialog.askdirectory(title='Choose an empty folder for the Stage 1 project')
        if path:
            self.guard(lambda: self.stage1_create(path))

    def stage1_create(self, path):
        project = Path(path).resolve()
        project.mkdir(parents=True, exist_ok=True)
        if any(project.iterdir()):
            raise ValueError('Choose an empty folder for a new Stage 1 project, or use Open project.')
        value = stage1_settings.defaults(seed=secrets.randbelow(2**31))
        sheet = Path(__file__).resolve().parent.parent / 'Meetings' / 'Participants.xlsx'
        if sheet.is_file():
            value['participants'] = str(sheet)
        stage1_settings.save(project, value)
        self.stage1_show(project, value)
        self.stage1_summary.set(
            'Project created. Check the data folder, participant sheet and thresholds, then choose Save settings and scan blocks.'
        )

    def stage1_open(self):
        path = filedialog.askdirectory(title='Choose a Stage 1 project folder')
        if path:
            self.guard(lambda: self.stage1_load(path))

    def stage1_load(self, path):
        project = Path(path).resolve()
        value = stage1_settings.load(project)
        self.stage1_show(project, value)
        try:
            _, self.stage1_meta, self.stage1_rows = blocks.load_index(project)
        except ValueError as error:
            self.stage1_summary.set(str(error))
        else:
            self.stage1_after_index()
            return
        self.coding_on_project()

    def stage1_show(self, project, value):
        self.stage1_project, self.stage1_settings = project, value
        self.stage1_meta, self.stage1_rows, self.stage1_block, self.stage1_items = None, [], None, []
        v = self.stage1_vars
        v['stage1_project'].set(str(project))
        v['stage1_data'].set(value['data_root'])
        v['stage1_participants'].set(value['participants'])
        for key, _ in THRESHOLD_KEYS:
            v[key].set(str(value[key]))
        self.stage1_render()

    def stage1_form_settings(self):
        if self.stage1_project is None:
            raise ValueError('Create or open a Stage 1 project first.')
        value = dict(self.stage1_settings)
        value['data_root'] = self.stage1_vars['stage1_data'].get().strip()
        value['participants'] = self.stage1_vars['stage1_participants'].get().strip()
        for key, label in THRESHOLD_KEYS:
            text = self.stage1_vars[key].get().strip()
            if not text.isdigit():
                raise ValueError(f'{label} must be a whole number.')
            value[key] = int(text)
        return stage1_settings.validate(value)

    def stage1_scan(self):
        def action():
            value = self.stage1_form_settings()
            stage1_settings.save(self.stage1_project, value)
            self.stage1_settings = value
            project, jobs = self.stage1_project, max(1, min(8, (os.cpu_count() or 2) - 1))
            self.work(
                lambda: self.events.put(
                    (
                        'stage1_scanned',
                        project,
                        blocks.build_index(
                            project, jobs, lambda i, n, p: self.events.put(('stage1_progress', i, n, str(p)))
                        ),
                    )
                )
            )
            self.stage1_summary.set('Scanning ITS files...')

        self.guard(action)

    def handle_stage1_event(self, event):
        if not event or event[0] not in ('stage1_progress', 'stage1_scanned'):
            return False
        if event[0] == 'stage1_progress':
            i, n, path = event[1:]
            self.stage1_summary.set(f'Scanning {i} of {n}: {Path(path).name}')
        else:
            self.guard(lambda: self.stage1_load(event[1]))
            meta = self.stage1_meta or {}
            problems = len(meta.get('errors', []))
            self.status.set(
                f"Stage 1 scan finished: {meta.get('eligible_blocks', 0)} eligible blocks"
                + (f', {problems} files could not be read (see index.json)' if problems else '')
                + '.'
            )
        return True

    def stage1_after_index(self):
        families = sorted({r['family'] for r in self.stage1_rows})
        self.stage1_family_box.configure(values=('All',) + tuple(families))
        if self.stage1_vars['stage1_family'].get() not in ('All',) + tuple(families):
            self.stage1_vars['stage1_family'].set('All')
        self.stage1_render()
        self.coding_on_project()

    # Block list

    def stage1_filtered(self):
        v = self.stage1_vars
        group, split, family = v['stage1_group'].get(), v['stage1_split'].get(), v['stage1_family'].get()
        return [
            r
            for r in self.stage1_rows
            if (group == 'All' or r['group'] == group)
            and (split == 'All' or r['split'] == split)
            and (family == 'All' or r['family'] == family)
        ]

    def stage1_render(self):
        tree = self.stage1_tree
        tree.delete(*tree.get_children())
        self.stage1_segments.delete(*self.stage1_segments.get_children())
        self.stage1_block, self.stage1_items = None, []
        self.stage1_visible = []
        self.stage1_draw()
        if self.stage1_meta is None:
            return
        rows = self.stage1_filtered()
        for i, r in enumerate(rows[:MAX_ROWS]):
            tree.insert(
                '',
                'end',
                iid=str(i),
                values=(
                    r['family'],
                    r['split'],
                    r['recording_id'],
                    r['block_id'].rsplit(':', 1)[-1],
                    f"{r['start_s']:.2f}",
                    f"{r['duration_s']:.1f}",
                    r['fan_targets'],
                    r['man_targets'],
                    f"{r['threshold']}{' (fallback)' if r['threshold_rule'] == 'fallback' else ''}",
                ),
            )
        self.stage1_visible = rows[:MAX_ROWS]
        meta = self.stage1_meta
        fallback = meta.get('fallback_families', [])
        text = (
            f"{len(rows)} of {len(self.stage1_rows)} eligible blocks shown"
            + (f' (first {MAX_ROWS} listed; filter by family to see the rest)' if len(rows) > MAX_ROWS else '')
            + f" | {meta['families']} families, {meta['recordings']} recordings"
            + (f" | fallback minimum used for {', '.join(fallback)}" if fallback else '')
        )
        self.stage1_summary.set(text)

    def stage1_selected_row(self):
        selection = self.stage1_tree.selection()
        if not selection:
            raise ValueError('Select a block first.')
        return self.stage1_visible[int(selection[0])]

    def stage1_select(self, event=None):
        if not self.stage1_tree.selection():
            return

        def action():
            self.stop_audio()
            row = self.stage1_selected_row()
            items = blocks.block_detail(row, self.stage1_settings)
            self.stage1_block, self.stage1_items = row, items
            tree = self.stage1_segments
            tree.delete(*tree.get_children())
            for i, s in enumerate(items):
                tree.insert(
                    '',
                    'end',
                    iid=str(i),
                    tags=('target' if s['target'] else 'context',),
                    values=(
                        s['target_number'] or '',
                        s['speaker'],
                        f"{s['start']:.3f}",
                        f"{s['end']:.3f}",
                        f"{s['duration']:.3f}",
                        'target' if s['target'] else 'context',
                    ),
                )
            first = next((str(i) for i, s in enumerate(items) if s['target']), None)
            if first is not None:
                tree.selection_set(first)
            self.stage1_info.set(
                f"{row['family']} ({row['group']}, {row['split']}) | {row['recording_id']} | block {row['block_id'].rsplit(':', 1)[-1]} "
                f"({row['conversation_type']}) | {row['start_s']:.2f} to {row['end_s']:.2f} s | "
                f"{row['targets']} targets: {row['fan_targets']} FAN, {row['man_targets']} MAN | {len(items) - row['targets']} context segments"
            )
            self.stage1_draw()

        self.guard(action)

    def stage1_selected_segment(self):
        selection = self.stage1_segments.selection()
        if not self.stage1_block or not selection:
            raise ValueError('Select a block and one of its segments first.')
        return self.stage1_items[int(selection[0])]

    def stage1_draw(self):
        canvas = self.stage1_canvas
        canvas.delete('all')
        self.stage1_view = None
        row = self.stage1_block
        if not row:
            return
        a, b = row['start_s'], row['end_s']
        selection = self.stage1_segments.selection()
        chosen = self.stage1_items[int(selection[0])] if selection else None
        try:
            lo_hi = blocks.envelope(row['wav_path'], a, b, points=max(canvas.winfo_width(), 100))
        except (OSError, ValueError):
            lo_hi = None
        self.stage1_view = waveform.draw_block(canvas, a, b, self.stage1_items, chosen, lo_hi)
        self.stage1_view.block_id = row['block_id']

    # Playback

    def stage1_play(self, start, end):
        import winsound

        self.stop_audio()
        row = self.stage1_block
        dest = self.stage1_project / 'cache' / 'playback.wav'
        blocks.write_clip(row['wav_path'], dest, start, end)
        winsound.PlaySound(str(dest), winsound.SND_FILENAME | winsound.SND_ASYNC)
        views = [
            v
            for v in (self.stage1_view, getattr(self, 'coding_view', None))
            if v is not None and getattr(v, 'block_id', None) == row['block_id']
        ]
        self.start_playhead(views, *blocks.audio_span(row['wav_path'], start, end))

    def stage1_play_block(self):
        def action():
            if not self.stage1_block:
                raise ValueError('Select a block first.')
            self.stage1_play(self.stage1_block['start_s'], self.stage1_block['end_s'])

        self.guard(action)

    def stage1_play_segment(self, context=False):
        def action():
            s = self.stage1_selected_segment()
            pad = self.stage1_settings['context_seconds'] if context else 0.0
            self.stage1_play(s['start'] - pad, s['end'] + pad)

        self.guard(action)
