"""Stage 1 coding tab: roster coder ID, block-first listening, blind or assisted form; supervisor queues and reports."""

import json
import os
import tkinter as tk
from tkinter import messagebox, ttk

import agreement
import assignment
import blocks
import stage1_labels as labels
import theme
import ui_text
import waveform

SHOW = ('To code', 'Started', 'Done', 'All')


class Stage1CodingMixin:
    def init_stage1_coding(self):
        self.coding_coder = tk.StringVar(value='')
        self.coding_show = tk.StringVar(value=SHOW[0])
        self.coding_family = tk.StringVar(value='All')
        self.coding_status = tk.StringVar(
            value='Choose Open project and the Stage 1 project folder, then choose your coder ID.'
        )
        self.coding_info = tk.StringVar(value='')
        self.coding_vars = {key: tk.StringVar(value='') for key in labels.FIELDS if key != 'boundary_reasons'}
        self.coding_reasons = {r: tk.BooleanVar(value=False) for r in labels.BOUNDARY_REASONS}
        self.coding_rows, self.coding_block, self.coding_items, self.coding_targets = [], None, [], []
        self.coding_played = set()
        self.coding_predictions = {}
        self.coding_assignment, self.coding_entries, self.coding_entry = None, [], None
        self.coding_widgets = []
        self.coding_timer = labels.Timer()
        self.coding_view = None
        self.coding_message = tk.StringVar(value='')
        self.coding_row_labels = {}

    def make_stage1_coding(self):
        page = self.coding_page = self._coding_scroll_area()
        top = ttk.Frame(page)
        top.pack(fill='x')
        ttk.Button(top, text='Open project', command=self.stage1_open).pack(side='left', padx=(0, 12))
        ttk.Label(top, text='Coder ID').pack(side='left', padx=(0, 4))
        self.coding_coder_box = ttk.Combobox(top, textvariable=self.coding_coder, values=(), state='readonly', width=8)
        self.coding_coder_box.pack(side='left', padx=(0, 12))
        self.coding_coder_box.bind('<<ComboboxSelected>>', lambda e: self.coding_refresh())
        ttk.Label(top, text='Show').pack(side='left', padx=(0, 4))
        show = ttk.Combobox(top, textvariable=self.coding_show, values=SHOW, state='readonly', width=9)
        show.pack(side='left', padx=(0, 12))
        show.bind('<<ComboboxSelected>>', lambda e: self.coding_refresh())
        ttk.Label(top, text='Family').pack(side='left', padx=(0, 4))
        self.coding_family_box = ttk.Combobox(
            top, textvariable=self.coding_family, values=('All',), state='readonly', width=9
        )
        self.coding_family_box.pack(side='left', padx=(0, 12))
        self.coding_family_box.bind('<<ComboboxSelected>>', lambda e: self.coding_refresh())
        status = ttk.Label(top, textvariable=self.coding_status, wraplength=theme.px(700))
        status.pack(side='left', fill='x', expand=True)
        # Wrap the message in the room left beside the controls, so a narrow window does not cut it off.
        status.bind('<Configure>', lambda e: status.configure(wraplength=max(theme.px(200), e.width - 4)))
        lists = ttk.Frame(page)
        lists.pack(fill='both', expand=True, pady=4)
        self.coding_tree = self._stage1_table(
            lists,
            ('family', 'split', 'set', 'block', 'mode', 'targets', 'coded'),
            ('Family', 'Split', 'Set', 'Block', 'Mode', 'Targets', 'Coded'),
            (55, 60, 60, 190, 65, 50, 60),
            side='left',
        )
        self.coding_tree.bind('<<TreeviewSelect>>', self.coding_select_block)
        self.coding_target_tree = self._stage1_table(
            lists,
            ('target', 'start', 'end', 'length', 'lena', 'suggestion', 'status'),
            ('Target', 'Start s', 'End s', 'Length s', 'LENA', 'Suggested', 'Status'),
            (50, 80, 80, 60, 50, 80, 70),
            side='right',
        )
        self.coding_target_tree.bind('<<TreeviewSelect>>', self.coding_select_target)
        # Short lists by default leave room for the form on a laptop; they grow in a taller window.
        for tree in (self.coding_tree, self.coding_target_tree):
            tree.configure(height=5)
        self.coding_canvas = tk.Canvas(page, height='80p', background=theme.SURFACE, highlightthickness=0)
        self.coding_canvas.pack(fill='x', pady=3)
        self.coding_canvas.bind('<Configure>', lambda e: self.coding_draw())
        info = ttk.Label(page, textvariable=self.coding_info, wraplength=theme.px(1150))
        info.pack(anchor='w')
        self.coding_wrapped.append(info)
        sound = ttk.Frame(page)
        sound.pack(fill='x', pady=3)
        for text, command in (
            ('Play whole block', self.coding_play_block),
            ('Play target', self.coding_play_target),
            ('Play target with context', lambda: self.coding_play_target(context=True)),
            ('Stop', self.stop_audio),
        ):
            ttk.Button(sound, text=text, command=command).pack(side='left', padx=(0, 6))
        form = ttk.Frame(page)
        form.pack(fill='x')

        def row_label(row, title, key):
            label = ttk.Label(form, text=title)
            label.grid(row=row, column=0, sticky='w', padx=(0, 6), pady=2)
            self.coding_row_labels[key] = label

        def radios(row, title, key, values, reason_key=None, captions=None):
            row_label(row, title, key)
            box = ttk.Frame(form)
            box.grid(row=row, column=1, sticky='w')
            theme.choice_buttons(
                box,
                self.coding_vars[key],
                [((captions or {}).get(v, v), v) for v in values],
                widgets=self.coding_widgets,
            )
            if reason_key:
                ttk.Label(box, text='Junk reason').pack(side='left', padx=(12, 4))
                c = ttk.Combobox(
                    box,
                    textvariable=self.coding_vars[reason_key],
                    values=('',) + labels.JUNK_REASONS,
                    state='readonly',
                    width=18,
                )
                c.pack(side='left')
                self.coding_widgets.append(c)

        radios(0, 'Speaker', 'speaker', labels.SPEAKER, 'speaker_junk_reason')
        radios(1, 'Register', 'register', labels.REGISTER, 'register_junk_reason')
        radios(2, 'Addressee', 'addressee', labels.ADDRESSEE)
        radios(3, 'Boundary', 'boundary', labels.BOUNDARY, captions=ui_text.BOUNDARY)
        row_label(4, 'Boundary reasons', 'boundary_reasons')
        box = ttk.Frame(form)
        box.grid(row=4, column=1, sticky='w')
        for reason in labels.BOUNDARY_REASONS:
            c = ttk.Checkbutton(box, text=reason.replace('_', ' '), variable=self.coding_reasons[reason])
            c.pack(side='left', padx=2)
            self.coding_widgets.append(c)
        radios(5, 'Confidentiality', 'confidentiality', labels.CONFIDENTIALITY, captions=ui_text.CONFIDENTIALITY)
        row_label(6, 'Notes', 'notes')
        notes = ttk.Entry(form, textvariable=self.coding_vars['notes'], width=90)
        notes.grid(row=6, column=1, sticky='w')
        self.coding_widgets.append(notes)
        actions = ttk.Frame(page)
        actions.pack(fill='x', pady=4)
        submit = ttk.Button(actions, text='Submit and next target', style='Accent.TButton', command=self.coding_submit)
        submit.pack(side='left')
        self.coding_widgets.append(submit)
        ttk.Label(actions, textvariable=self.coding_message, style='Error.TLabel').pack(side='left', padx=10)
        for key, var in self.coding_vars.items():
            var.trace_add('write', lambda *a, key=key: self.coding_clear_mark(key))
        for var in self.coding_reasons.values():
            var.trace_add('write', lambda *a: self.coding_clear_mark('boundary_reasons'))
        tips = ttk.Label(
            page,
            text='Play the whole block first; the form unlocks after that. Addressee is required for gold-standard blocks. '
            'Do not write sensitive details in notes. Blind blocks show no LENA label or suggestion until you submit.',
            wraplength=theme.px(1150),
        )
        tips.pack(anchor='w')
        self.coding_wrapped.append(tips)
        self._coding_follow_focus_and_wheel(page)
        self.coding_lock(True)

    def _coding_scroll_area(self):
        """Put the coding tab in a scrolling area, so the form and Submit stay reachable on a short screen.

        When the window is tall enough the area fills it and the block lists grow, as before.
        """
        scroll = self.coding_scroll = tk.Canvas(self.coding_tab, highlightthickness=0, borderwidth=0)
        scroll.configure(background=theme.GROUND)
        bar = ttk.Scrollbar(self.coding_tab, orient='vertical', command=scroll.yview)
        bar.pack(side='right', fill='y')
        scroll.pack(side='left', fill='both', expand=True)
        scroll.configure(yscrollcommand=bar.set)
        # The outer frame is at least as tall as the visible area, and taller when the content needs more room.
        outer = ttk.Frame(scroll)
        outer.columnconfigure(0, weight=1)
        page = ttk.Frame(outer)
        page.grid(row=0, column=0, sticky='nsew')
        window = scroll.create_window((0, 0), window=outer, anchor='nw')
        outer.bind('<Configure>', lambda event: scroll.configure(scrollregion=scroll.bbox('all')))
        self.coding_wrapped = []

        def resize(event):
            scroll.itemconfigure(window, width=event.width)
            outer.rowconfigure(0, minsize=event.height)
            for label in self.coding_wrapped:
                label.configure(wraplength=max(theme.px(240), event.width - theme.px(20)))

        scroll.bind('<Configure>', resize)
        return page

    def _coding_follow_focus_and_wheel(self, page):
        scroll = self.coding_scroll

        def wheel(event):
            scroll.yview_scroll(-int(event.delta / 120), 'units')

        def show(event):
            # Scroll a control reached with Tab into view.
            widget, total = event.widget, page.master.winfo_height()
            if total <= scroll.winfo_height():
                return
            top = widget.winfo_rooty() - page.master.winfo_rooty()
            bottom = top + widget.winfo_height()
            seen = scroll.canvasy(0)
            if top < seen or bottom - top > scroll.winfo_height():
                scroll.yview_moveto(top / total)
            elif bottom > seen + scroll.winfo_height():
                scroll.yview_moveto((bottom - scroll.winfo_height()) / total)

        def bind(widget):
            # Lists, boxes and fields keep their own wheel behaviour.
            if not isinstance(widget, (ttk.Entry, ttk.Combobox, ttk.Treeview, ttk.Scrollbar)):
                widget.bind('<MouseWheel>', wheel, add='+')
            widget.bind('<FocusIn>', show, add='+')
            for child in widget.winfo_children():
                bind(child)

        bind(page)
        scroll.bind('<MouseWheel>', wheel, add='+')

    # State

    def coding_ready(self):
        if self.stage1_project is None or self.stage1_meta is None:
            raise ValueError(
                'Open a Stage 1 project first with Open project. A project without a block list needs its blocks '
                'scanned on the Supervisor tab.'
            )
        if not self.coding_coder.get():
            raise ValueError('Choose your coder ID first.')

    def coding_lock(self, locked):
        for widget in self.coding_widgets:
            try:
                widget.configure(
                    state='disabled' if locked else ('readonly' if isinstance(widget, ttk.Combobox) else 'normal')
                )
            except tk.TclError:
                pass

    def coding_on_project(self):
        """Called when a Stage 1 project or index is (re)loaded."""
        roster = tuple(self.stage1_settings['coders']) if self.stage1_settings else ()
        self.coding_coder_box.configure(values=roster)
        if self.coding_coder.get() not in roster:
            self.coding_coder.set('')
        families = sorted({r['family'] for r in self.stage1_rows})
        self.coding_family_box.configure(values=('All',) + tuple(families))
        self.coding_played = set()
        self.coding_assignment = None
        if self.stage1_meta is not None:
            try:
                self.coding_assignment = assignment.load(self.stage1_project)
            except ValueError as error:
                self.coding_status.set(str(error))
        self.coding_refresh()

    def coding_records(self):
        return labels.current(labels.read(self.stage1_project, self.coding_coder.get()))

    def coding_refresh(self):
        tree = self.coding_tree
        tree.delete(*tree.get_children())
        self.coding_target_tree.delete(*self.coding_target_tree.get_children())
        self.coding_block, self.coding_items, self.coding_targets, self.coding_rows = None, [], [], []
        self.coding_lock(True)
        self.coding_draw()
        if self.stage1_meta is None or not self.coding_coder.get():
            return
        records = self.coding_records()
        by_id = {r['block_id']: r for r in self.stage1_rows}
        if self.coding_assignment:
            entries = [dict(e) for e in self.coding_assignment['assignments'].get(self.coding_coder.get(), [])]
        else:
            entries = [
                dict(
                    block_id=r['block_id'],
                    set='open',
                    mode=labels.mode_for(r),
                    targets=list(range(1, r['targets'] + 1)),
                )
                for r in self.stage1_rows
            ]
        show, family = self.coding_show.get(), self.coding_family.get()
        self.coding_entries = []
        for entry in entries:
            row = by_id.get(entry['block_id'])
            if row is None:
                continue
            n = sum((entry['block_id'], t) in records for t in entry['targets'])
            state = 'Done' if n >= len(entry['targets']) else 'Started' if n else 'To code'
            if (show != 'All' and state != show and not (show == 'To code' and state == 'Started')) or (
                family != 'All' and row['family'] != family
            ):
                continue
            self.coding_rows.append(row)
            self.coding_entries.append(entry)
            tree.insert(
                '',
                'end',
                iid=str(len(self.coding_rows) - 1),
                values=(
                    row['family'],
                    row['split'],
                    entry['set'],
                    row['block_id'],
                    entry['mode'],
                    len(entry['targets']),
                    f"{n} of {len(entry['targets'])}",
                ),
            )
        source = (
            'assigned blocks' if self.coding_assignment else 'blocks (no assignment yet; all eligible blocks are open)'
        )
        self.coding_status.set(f'{self.coding_coder.get()}: {len(self.coding_rows)} {source} listed.')

    def coding_select_block(self, event=None):
        if not self.coding_tree.selection():
            return

        def action():
            self.stop_audio()
            index = int(self.coding_tree.selection()[0])
            row, self.coding_entry = self.coding_rows[index], self.coding_entries[index]
            items = blocks.block_detail(row, self.stage1_settings)
            self.coding_block, self.coding_items = row, items
            wanted = set(self.coding_entry['targets'])
            for s in items:  # targets not selected for this coder are shown like context
                s['codable'] = s['target'] and s['target_number'] in wanted
            self.coding_targets = [s for s in items if s['codable']]
            self.coding_predictions = labels.predictions(row)
            if any(key[0] == row['block_id'] for key in self.coding_records()):
                self.coding_played.add(row['block_id'])
            self.coding_fill_targets()
            first = next(
                (
                    str(i)
                    for i, t in enumerate(self.coding_targets)
                    if (row['block_id'], t['target_number']) not in self.coding_records()
                ),
                '0' if self.coding_targets else None,
            )
            if first is not None:
                self.coding_target_tree.selection_set(first)
            self.coding_update_lock()

        self.guard(action)

    def coding_mode(self):
        return self.coding_entry['mode'] if self.coding_entry else labels.mode_for(self.coding_block)

    def coding_fill_targets(self):
        tree = self.coding_target_tree
        selected = tree.selection()
        tree.delete(*tree.get_children())
        records = self.coding_records()
        for i, t in enumerate(self.coding_targets):
            done = (self.coding_block['block_id'], t['target_number']) in records
            show = self.coding_mode() == 'assisted' or done
            suggestion = labels.suggestion_for(t, self.coding_predictions)
            tree.insert(
                '',
                'end',
                iid=str(i),
                values=(
                    t['target_number'],
                    f"{t['start']:.3f}",
                    f"{t['end']:.3f}",
                    f"{t['duration']:.3f}",
                    t['speaker'] if show else 'hidden',
                    suggestion['register'] if show else 'hidden',
                    'coded' if done else '',
                ),
            )
        if selected and selected[0] in tree.get_children():
            tree.selection_set(selected[0])

    def coding_update_lock(self):
        played = self.coding_block is not None and self.coding_block['block_id'] in self.coding_played
        self.coding_lock(not (played and self.coding_target_tree.selection()))
        row = self.coding_block
        if row:
            self.coding_info.set(
                f"{row['block_id']} | {row['split']} | {self.coding_entry['set']} | {self.coding_mode()} mode | "
                f"{len(self.coding_targets)} of {row['targets']} targets to code | "
                + ('form unlocked' if played else 'play the whole block to unlock the form')
            )
        self.coding_draw()

    def coding_target(self):
        selection = self.coding_target_tree.selection()
        if not self.coding_block or not selection:
            raise ValueError('Select a block and a target first.')
        return self.coding_targets[int(selection[0])]

    def coding_select_target(self, event=None):
        if not self.coding_target_tree.selection() or not self.coding_block:
            return
        t = self.coding_target()
        record = self.coding_records().get((self.coding_block['block_id'], t['target_number']))
        values = labels.blank()
        if record:
            values = {k: record[k] for k in labels.FIELDS}
        elif self.coding_mode() == 'assisted':
            suggestion = labels.suggestion_for(t, self.coding_predictions)
            values['speaker'] = t['speaker']
            if suggestion['register'] in labels.REGISTER:
                values['register'] = suggestion['register']
            if suggestion['addressee'] in labels.ADDRESSEE:
                values['addressee'] = suggestion['addressee']
        for key, var in self.coding_vars.items():
            var.set(values[key])
        for reason, var in self.coding_reasons.items():
            var.set(reason in values['boundary_reasons'])
        self.coding_timer.start()
        self.coding_update_lock()

    def coding_form(self):
        values = {key: var.get() for key, var in self.coding_vars.items()}
        values['boundary_reasons'] = [r for r in labels.BOUNDARY_REASONS if self.coding_reasons[r].get()]
        return values

    # Actions

    def coding_play_block(self):
        def action():
            self.coding_ready()
            if not self.coding_block:
                raise ValueError('Select a block first.')
            self.stage1_block = self.coding_block
            self.stage1_play(self.coding_block['start_s'], self.coding_block['end_s'])
            self.coding_played.add(self.coding_block['block_id'])
            self.coding_update_lock()

        self.guard(action)

    def coding_play_target(self, context=False):
        def action():
            t = self.coding_target()
            pad = self.stage1_settings['context_seconds'] if context else 0.0
            self.stage1_block = self.coding_block
            self.stage1_play(t['start'] - pad, t['end'] + pad)

        self.guard(action)

    def coding_mark(self, problems):
        """Turn the label of every form row with a problem red; it clears when that row changes."""
        keys = set()
        for phrase in problems:
            for key in ('speaker', 'register', 'addressee', 'confidentiality', 'notes'):
                if phrase.startswith(key):
                    keys.add(key)
            if phrase.startswith('boundary code'):
                keys.add('boundary')
            elif 'boundary reason' in phrase:
                keys.add('boundary_reasons')
        for key, label in self.coding_row_labels.items():
            label.configure(style='Invalid.TLabel' if key in keys else 'TLabel')

    def coding_clear_mark(self, key):
        label = self.coding_row_labels.get(key)
        if label is not None:
            label.configure(style='TLabel')
        if all(str(w.cget('style')) != 'Invalid.TLabel' for w in self.coding_row_labels.values()):
            self.coding_message.set('')

    def coding_submit(self):
        def action():
            self.coding_ready()
            row, t = self.coding_block, self.coding_target()
            if row['block_id'] not in self.coding_played:
                raise ValueError('Play the whole block before coding its targets.')
            problems = labels.problems(self.coding_form(), row['split'])
            if problems:
                self.coding_mark(problems)
                self.coding_message.set('Cannot submit yet. Missing or invalid: ' + ', '.join(problems) + '.')
                self.root.bell()
                return
            self.coding_message.set('')
            labels.submit(
                self.stage1_project,
                self.stage1_settings,
                self.coding_coder.get(),
                row,
                t,
                self.coding_form(),
                self.coding_mode(),
                labels.suggestion_for(t, self.coding_predictions),
                self.coding_timer.elapsed(),
            )
            records = self.coding_records()
            self.coding_fill_targets()
            index = self.coding_targets.index(t)
            following = next(
                (
                    i
                    for i in list(range(index + 1, len(self.coding_targets))) + list(range(index))
                    if (row['block_id'], self.coding_targets[i]['target_number']) not in records
                ),
                None,
            )
            if following is None:
                self.status.set(
                    f"All {len(self.coding_targets)} targets of {row['block_id']} are coded. Choose the next block."
                )
                self.coding_target_tree.selection_set(str(index))
            else:
                self.coding_target_tree.selection_set(str(following))
            self.coding_select_target()
            done = sum((row['block_id'], n) in records for n in self.coding_entry['targets'])
            self.coding_tree.set(self.coding_tree.selection()[0], 'coded', f"{done} of {len(self.coding_targets)}")

        self.guard(action)

    def coding_create_assignment(self):
        def action():
            if self.stage1_meta is None:
                raise ValueError('Open a Stage 1 project with a block index first.')
            if self.coding_assignment:
                raise ValueError(
                    'This project already has an assignment. Use assignment.py --reassign for coder changes.'
                )
            s = self.stage1_settings
            if not self.show_dialog(
                messagebox.askyesno,
                'Create assignment',
                f"Sample {s['gs_total_targets']} gold-standard targets, a pilot of about {s['pilot_targets']} and a practice set "
                f"of about {s['practice_targets']} targets with seed {s['seed']}, and assign blocks to {len(s['coders'])} coders "
                f"({s['coders_per_block']} per block)?\n\nThe assignment is made once and recorded with the settings.",
            ):
                return
            data = assignment.create(self.stage1_project)
            self.coding_assignment = data
            self.coding_refresh()
            notes = ' '.join(data['notes'])
            self.show_info(
                'Assignment created',
                f"{len(data['gs_targets'])} gold-standard targets and {len(data['units'])} blocks "
                f"assigned. Pilot families: {', '.join(data['pilot_families'])}. {notes}\n\n"
                f"{self.stage1_project / assignment.MANIFEST}",
            )

        self.guard(action)

    def coding_agreement(self):
        def action():
            if self.stage1_project is None:
                raise ValueError('Open a Stage 1 project first.')
            out, summary, metrics = agreement.report(self.stage1_project)
            self.coding_agreement_window = self.agreement_window(out, summary, metrics)

        self.guard(action)

    def agreement_window(self, out, summary, metrics):
        """The agreement report as tables: one row per dimension, then one row per coder pair."""
        window = tk.Toplevel(self.root)
        window.title('Stage 1 agreement report')
        window.geometry(f'{theme.px(1000)}x{theme.px(640)}')
        window.transient(self.root)
        window.configure(background=theme.GROUND)
        page = ttk.Frame(window, padding=theme.px(14))
        page.pack(fill='both', expand=True)
        ttk.Label(page, text='Agreement report', style='Heading.TLabel').pack(anchor='w')
        ttk.Label(
            page,
            wraplength=theme.px(960),
            text=(
                f"{summary['utterances']} utterances and {summary['votes']} votes. Gold standard: {summary['gs_included']} included, "
                f"{summary['gs_excluded_no_majority']} without a majority, {summary['held_for_review']} held for confidentiality review. "
                f"Target kappa for speaker and register: {summary['kappa_target_speaker_register']}."
            ),
        ).pack(anchor='w', pady=(2, 8))
        mode = tk.StringVar(master=window, value='all')
        modes = ttk.Frame(page)
        modes.pack(anchor='w', pady=(0, 6))
        ttk.Label(modes, text='Coding', style='Strong.TLabel').pack(side='left', padx=(0, theme.px(8)))
        theme.choice_buttons(modes, mode, [('All', 'all'), ('Blind', 'blind'), ('Assisted', 'assisted')])
        columns = ('dimension', 'items', 'all_agree', 'pairwise', 'fleiss', 'cohen', 'strength')
        dims = self._report_table(
            page,
            columns,
            (
                'Dimension',
                'Items',
                'All coders agree',
                'Pairwise agreement',
                "Fleiss' kappa",
                "Mean Cohen's kappa",
                'Strength',
            ),
            (190, 70, 130, 140, 110, 140, 150),
            6,
        )
        ttk.Label(page, text='Coder pairs', style='Strong.TLabel').pack(anchor='w', pady=(theme.px(10), 2))
        pairs = self._report_table(
            page,
            ('dimension', 'pair', 'kappa', 'strength'),
            ('Dimension', 'Coder pair', "Cohen's kappa", 'Strength'),
            (220, 200, 140, 170),
            8,
        )
        colours = {
            'Poor': '#f9bebe',
            'Slight': '#f7d9ca',
            'Fair': '#f9dca4',
            'Moderate': '#fdf0c4',
            'Substantial': '#d8efd6',
            'Almost perfect': '#caecc8',
            'Full agreement': '#caecc8',
            'Not enough data': theme.SURFACE,
        }
        for tree in (dims, pairs):
            for band, colour in colours.items():
                tree.tag_configure(band, background=colour)
        percent = lambda x: '' if x == '' else f'{100 * float(x):.0f}%'
        shown = lambda x: 'n/a' if x == '' else f'{float(x):.2f}'

        def fill(*args):
            dims.delete(*dims.get_children())
            pairs.delete(*pairs.get_children())
            for m in metrics:
                if m['mode'] != mode.get():
                    continue
                name = agreement.DIMENSION_NAMES.get(m['dimension'], m['dimension'])
                full = (
                    m['items'] and m['pairwise_agreement'] == 1
                )  # kappa is undefined when every coder chose one value
                band = agreement.kappa_band(m['fleiss_kappa'] if m['fleiss_kappa'] != '' else m['mean_cohen_kappa'])
                band = 'Full agreement' if full and band == 'Not enough data' else band
                dims.insert(
                    '',
                    'end',
                    values=(
                        name,
                        m['items'],
                        percent(m['all_agree']),
                        percent(m['pairwise_agreement']),
                        shown(m['fleiss_kappa']),
                        shown(m['mean_cohen_kappa']),
                        band,
                    ),
                    tags=(band,),
                )
                for pair, kappa in json.loads(m['cohen_kappa_by_pair']).items():
                    kappa = '' if kappa is None else kappa
                    band = agreement.kappa_band(kappa)
                    band = 'Full agreement' if full and band == 'Not enough data' else band
                    pairs.insert('', 'end', values=(name, pair.replace('-', ' and '), shown(kappa), band), tags=(band,))

        mode.trace_add('write', fill)
        fill()
        ttk.Label(
            page,
            style='Muted.TLabel',
            wraplength=theme.px(960),
            text=(
                'Strength uses the Landis and Koch (1977) bands: up to 0.20 slight, 0.40 fair, 0.60 moderate, 0.80 substantial, '
                'above 0.80 almost perfect. Kappa is undefined when every coder chose the same value; those rows read Full agreement. '
                'Kappa is reported, not used as a pass or fail rule. '
                'Every table is also saved as CSV in the report folder.'
            ),
        ).pack(anchor='w', pady=(theme.px(8), 0))
        bar = ttk.Frame(page)
        bar.pack(anchor='e', pady=(theme.px(10), 0))
        ttk.Button(bar, text='Open report folder', command=lambda: os.startfile(out)).pack(
            side='left', padx=(0, theme.px(6))
        )
        ttk.Button(bar, text='Close', style='Accent.TButton', command=window.destroy).pack(side='left')
        window.bind('<Escape>', lambda event: window.destroy())
        window.report_tables = (dims, pairs)
        window.report_mode = mode
        window.report_folder = out
        return window

    def _report_table(self, page, columns, headings, widths, height):
        frame = ttk.Frame(page)
        frame.pack(fill='both', expand=True)
        tree = ttk.Treeview(frame, columns=columns, show='headings', height=height, selectmode='browse')
        for column, heading, width in zip(columns, headings, widths):
            tree.heading(column, text=heading)
            tree.column(column, width=theme.px(width), anchor='w')
        bar = ttk.Scrollbar(frame, orient='vertical', command=tree.yview)
        tree.configure(yscrollcommand=bar.set)
        bar.pack(side='right', fill='y')
        tree.pack(side='left', fill='both', expand=True)
        return tree

    def coding_queues(self):
        def action():
            if self.stage1_project is None:
                raise ValueError('Open a Stage 1 project first.')
            review, flagged = labels.review_queue(self.stage1_project, self.stage1_settings)
            corrections = labels.correction_queue(self.stage1_project, self.stage1_settings)
            window = tk.Toplevel(self.root)
            window.title('Stage 1 review queues')
            window.geometry(f'{theme.px(900)}x{theme.px(520)}')
            for title, rows, columns in (
                (
                    f"Confidentiality review for {self.stage1_settings['supervisor']}: {len(review)} utterances, "
                    f"{len(flagged)} blocks held back",
                    review,
                    ('confidentiality', 'utterance_id', 'coder', 'notes'),
                ),
                (
                    f"Boundary corrections (B2) for {self.stage1_settings['correction_reviewer']}: {len(corrections)}",
                    corrections,
                    ('utterance_id', 'coder', 'boundary_reasons', 'start_s', 'end_s'),
                ),
            ):
                ttk.Label(window, text=title).pack(anchor='w', padx=8, pady=(8, 2))
                frame = ttk.Frame(window)
                frame.pack(fill='both', expand=True, padx=8)
                tree = ttk.Treeview(frame, columns=columns, show='headings', height=8)
                for c in columns:
                    tree.heading(c, text=c.replace('_', ' '))
                    tree.column(c, width=theme.px(180), anchor='w')
                for r in rows:
                    tree.insert(
                        '', 'end', values=tuple(', '.join(r[c]) if isinstance(r[c], list) else r[c] for c in columns)
                    )
                tree.pack(fill='both', expand=True)
            self.coding_queue_window = window

        self.guard(action)

    def coding_draw(self):
        canvas = self.coding_canvas
        canvas.delete('all')
        self.coding_view = None
        row = self.coding_block
        if not row:
            return
        a, b = row['start_s'], row['end_s']
        selection = self.coding_target_tree.selection()
        chosen = self.coding_targets[int(selection[0])] if selection else None
        try:
            lo_hi = blocks.envelope(row['wav_path'], a, b, points=max(canvas.winfo_width(), 100))
        except (OSError, ValueError):
            lo_hi = None
        self.coding_view = waveform.draw_block(
            canvas, a, b, self.coding_items, chosen, lo_hi, codable=lambda s: s.get('codable')
        )
        self.coding_view.block_id = row['block_id']
