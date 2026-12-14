"""Stage 1 coding tab: roster coder ID, block-first listening, blind or assisted form, review queues."""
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
        self.coding_status = tk.StringVar(value='Open a Stage 1 project on the Stage 1 blocks tab, then choose your coder ID.')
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
        page = self.coding_tab
        top = ttk.Frame(page); top.pack(fill='x')
        ttk.Label(top, text='Coder ID').pack(side='left', padx=(0, 4))
        self.coding_coder_box = ttk.Combobox(top, textvariable=self.coding_coder, values=(), state='readonly', width=8)
        self.coding_coder_box.pack(side='left', padx=(0, 12))
        self.coding_coder_box.bind('<<ComboboxSelected>>', lambda e: self.coding_refresh())
        ttk.Label(top, text='Show').pack(side='left', padx=(0, 4))
        show = ttk.Combobox(top, textvariable=self.coding_show, values=SHOW, state='readonly', width=9)
        show.pack(side='left', padx=(0, 12)); show.bind('<<ComboboxSelected>>', lambda e: self.coding_refresh())
        ttk.Label(top, text='Family').pack(side='left', padx=(0, 4))
        self.coding_family_box = ttk.Combobox(top, textvariable=self.coding_family, values=('All',), state='readonly', width=9)
        self.coding_family_box.pack(side='left', padx=(0, 12))
        self.coding_family_box.bind('<<ComboboxSelected>>', lambda e: self.coding_refresh())
        for text, command in (('Review queues', self.coding_queues), ('Create assignment', self.coding_create_assignment),
                              ('Agreement report', self.coding_agreement)):
            ttk.Button(top, text=text, command=command).pack(side='left', padx=(0, 6))
        ttk.Label(top, textvariable=self.coding_status, wraplength=700).pack(side='left')
        lists = ttk.Frame(page); lists.pack(fill='both', expand=True, pady=4)
        self.coding_tree = self._stage1_table(lists, ('family', 'split', 'set', 'block', 'mode', 'targets', 'coded'),
            ('Family', 'Split', 'Set', 'Block', 'Mode', 'Targets', 'Coded'), (55, 60, 60, 190, 65, 50, 60), side='left')
        self.coding_tree.bind('<<TreeviewSelect>>', self.coding_select_block)
        self.coding_target_tree = self._stage1_table(lists, ('target', 'start', 'end', 'length', 'lena', 'suggestion', 'status'),
            ('Target', 'Start s', 'End s', 'Length s', 'LENA', 'Suggested', 'Status'), (50, 80, 80, 60, 50, 80, 70), side='right')
        self.coding_target_tree.bind('<<TreeviewSelect>>', self.coding_select_target)
        self.coding_canvas = tk.Canvas(page, height='80p', background=theme.SURFACE, highlightthickness=0)
        self.coding_canvas.pack(fill='x', pady=3)
        self.coding_canvas.bind('<Configure>', lambda e: self.coding_draw())
        ttk.Label(page, textvariable=self.coding_info, wraplength=1150).pack(anchor='w')
        sound = ttk.Frame(page); sound.pack(fill='x', pady=3)
        for text, command in (('Play whole block', self.coding_play_block), ('Play target', self.coding_play_target),
                              ('Play target with context', lambda: self.coding_play_target(context=True)), ('Stop', self.stop_audio)):
            ttk.Button(sound, text=text, command=command).pack(side='left', padx=(0, 6))
        form = ttk.Frame(page); form.pack(fill='x')
        def row_label(row, title, key):
            label = ttk.Label(form, text=title)
            label.grid(row=row, column=0, sticky='w', padx=(0, 6), pady=2)
            self.coding_row_labels[key] = label
        def radios(row, title, key, values, reason_key=None, captions=None):
            row_label(row, title, key)
            box = ttk.Frame(form); box.grid(row=row, column=1, sticky='w')
            theme.choice_buttons(box, self.coding_vars[key], [((captions or {}).get(v, v), v) for v in values],
                                 widgets=self.coding_widgets)
            if reason_key:
                ttk.Label(box, text='Junk reason').pack(side='left', padx=(12, 4))
                c = ttk.Combobox(box, textvariable=self.coding_vars[reason_key], values=('',) + labels.JUNK_REASONS,
                                 state='readonly', width=18)
                c.pack(side='left'); self.coding_widgets.append(c)
        radios(0, 'Speaker', 'speaker', labels.SPEAKER, 'speaker_junk_reason')
        radios(1, 'Register', 'register', labels.REGISTER, 'register_junk_reason')
        radios(2, 'Addressee', 'addressee', labels.ADDRESSEE)
        radios(3, 'Boundary', 'boundary', labels.BOUNDARY, captions=ui_text.BOUNDARY)
        row_label(4, 'Boundary reasons', 'boundary_reasons')
        box = ttk.Frame(form); box.grid(row=4, column=1, sticky='w')
        for reason in labels.BOUNDARY_REASONS:
            c = ttk.Checkbutton(box, text=reason.replace('_', ' '), variable=self.coding_reasons[reason])
            c.pack(side='left', padx=2); self.coding_widgets.append(c)
        radios(5, 'Confidentiality', 'confidentiality', labels.CONFIDENTIALITY, captions=ui_text.CONFIDENTIALITY)
        row_label(6, 'Notes', 'notes')
        notes = ttk.Entry(form, textvariable=self.coding_vars['notes'], width=90)
        notes.grid(row=6, column=1, sticky='w'); self.coding_widgets.append(notes)
        actions = ttk.Frame(page); actions.pack(fill='x', pady=4)
        submit = ttk.Button(actions, text='Submit and next target', style='Accent.TButton', command=self.coding_submit)
        submit.pack(side='left'); self.coding_widgets.append(submit)
        ttk.Label(actions, textvariable=self.coding_message, style='Error.TLabel').pack(side='left', padx=10)
        for key, var in self.coding_vars.items():
            var.trace_add('write', lambda *a, key=key: self.coding_clear_mark(key))
        for var in self.coding_reasons.values():
            var.trace_add('write', lambda *a: self.coding_clear_mark('boundary_reasons'))
        ttk.Label(page, text='Play the whole block first; the form unlocks after that. Addressee is required for gold-standard blocks. '
                  'Do not write sensitive details in notes. Blind blocks show no LENA label or suggestion until you submit.',
                  wraplength=1150).pack(anchor='w')
        self.coding_lock(True)

    # State

    def coding_ready(self):
        if self.stage1_project is None or self.stage1_meta is None:
            raise ValueError('Open a Stage 1 project with a block index on the Stage 1 blocks tab first.')
        if not self.coding_coder.get():
            raise ValueError('Choose your coder ID first.')

    def coding_lock(self, locked):
        for widget in self.coding_widgets:
            try:
                widget.configure(state='disabled' if locked else ('readonly' if isinstance(widget, ttk.Combobox) else 'normal'))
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
        self.coding_lock(True); self.coding_draw()
        if self.stage1_meta is None or not self.coding_coder.get():
            return
        records = self.coding_records()
        by_id = {r['block_id']: r for r in self.stage1_rows}
        if self.coding_assignment:
            entries = [dict(e) for e in self.coding_assignment['assignments'].get(self.coding_coder.get(), [])]
        else:
            entries = [dict(block_id=r['block_id'], set='open', mode=labels.mode_for(r),
                            targets=list(range(1, r['targets'] + 1))) for r in self.stage1_rows]
        show, family = self.coding_show.get(), self.coding_family.get()
        self.coding_entries = []
        for entry in entries:
            row = by_id.get(entry['block_id'])
            if row is None:
                continue
            n = sum((entry['block_id'], t) in records for t in entry['targets'])
            state = 'Done' if n >= len(entry['targets']) else 'Started' if n else 'To code'
            if (show != 'All' and state != show and not (show == 'To code' and state == 'Started')) or \
                    (family != 'All' and row['family'] != family):
                continue
            self.coding_rows.append(row); self.coding_entries.append(entry)
            tree.insert('', 'end', iid=str(len(self.coding_rows) - 1), values=(row['family'], row['split'], entry['set'],
                        row['block_id'], entry['mode'], len(entry['targets']), f"{n} of {len(entry['targets'])}"))
        source = 'assigned blocks' if self.coding_assignment else 'blocks (no assignment yet; all eligible blocks are open)'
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
            first = next((str(i) for i, t in enumerate(self.coding_targets)
                          if (row['block_id'], t['target_number']) not in self.coding_records()), '0' if self.coding_targets else None)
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
            tree.insert('', 'end', iid=str(i), values=(t['target_number'], f"{t['start']:.3f}", f"{t['end']:.3f}",
                        f"{t['duration']:.3f}", t['speaker'] if show else 'hidden',
                        suggestion['register'] if show else 'hidden', 'coded' if done else ''))
        if selected and selected[0] in tree.get_children():
            tree.selection_set(selected[0])

    def coding_update_lock(self):
        played = self.coding_block is not None and self.coding_block['block_id'] in self.coding_played
        self.coding_lock(not (played and self.coding_target_tree.selection()))
        row = self.coding_block
        if row:
            self.coding_info.set(f"{row['block_id']} | {row['split']} | {self.coding_entry['set']} | {self.coding_mode()} mode | "
                                 f"{len(self.coding_targets)} of {row['targets']} targets to code | "
                                 + ('form unlocked' if played else 'play the whole block to unlock the form'))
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
            pad = self.stage1_settings['context_seconds'] if context else 0.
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
        if all(str(l.cget('style')) != 'Invalid.TLabel' for l in self.coding_row_labels.values()):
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
            labels.submit(self.stage1_project, self.stage1_settings, self.coding_coder.get(), row, t, self.coding_form(),
                          self.coding_mode(), labels.suggestion_for(t, self.coding_predictions), self.coding_timer.elapsed())
            records = self.coding_records()
            self.coding_fill_targets()
            index = self.coding_targets.index(t)
            following = next((i for i in list(range(index + 1, len(self.coding_targets))) + list(range(index))
                              if (row['block_id'], self.coding_targets[i]['target_number']) not in records), None)
            if following is None:
                self.status.set(f"All {len(self.coding_targets)} targets of {row['block_id']} are coded. Choose the next block.")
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
                raise ValueError('This project already has an assignment. Use assignment.py --reassign for coder changes.')
            s = self.stage1_settings
            if not self.show_dialog(messagebox.askyesno, 'Create assignment',
                    f"Sample {s['gs_total_targets']} gold-standard targets, a pilot of about {s['pilot_targets']} and a practice set "
                    f"of about {s['practice_targets']} targets with seed {s['seed']}, and assign blocks to {len(s['coders'])} coders "
                    f"({s['coders_per_block']} per block)?\n\nThe assignment is made once and recorded with the settings."):
                return
            data = assignment.create(self.stage1_project)
            self.coding_assignment = data
            self.coding_refresh()
            notes = ' '.join(data['notes'])
            self.show_info('Assignment created', f"{len(data['gs_targets'])} gold-standard targets and {len(data['units'])} blocks "
                           f"assigned. Pilot families: {', '.join(data['pilot_families'])}. {notes}\n\n"
                           f"{self.stage1_project / assignment.MANIFEST}")
        self.guard(action)

    def coding_agreement(self):
        def action():
            if self.stage1_project is None:
                raise ValueError('Open a Stage 1 project first.')
            out, summary, metrics = agreement.report(self.stage1_project)
            lines = [f"{m['dimension']}: Fleiss kappa {m['fleiss_kappa'] if m['fleiss_kappa'] != '' else 'n/a'} "
                     f"({m['fleiss_items']} items), pairwise agreement {m['pairwise_agreement']}"
                     for m in metrics if m['mode'] == 'all']
            self.show_info('Agreement report', f"{summary['utterances']} utterances, {summary['votes']} votes. "
                           f"Gold standard: {summary['gs_included']} included, {summary['gs_excluded_no_majority']} without a majority, "
                           f"{summary['held_for_review']} held for confidentiality review.\n\n" + '\n'.join(lines) + f'\n\n{out}')
        self.guard(action)

    def coding_queues(self):
        def action():
            if self.stage1_project is None:
                raise ValueError('Open a Stage 1 project first.')
            review, flagged = labels.review_queue(self.stage1_project, self.stage1_settings)
            corrections = labels.correction_queue(self.stage1_project, self.stage1_settings)
            window = tk.Toplevel(self.root); window.title('Stage 1 review queues')
            window.geometry('900x520')
            for title, rows, columns in (
                    (f"Confidentiality review for {self.stage1_settings['supervisor']}: {len(review)} utterances, "
                     f"{len(flagged)} blocks held back", review, ('confidentiality', 'utterance_id', 'coder', 'notes')),
                    (f"Boundary corrections (B2) for {self.stage1_settings['correction_reviewer']}: {len(corrections)}",
                     corrections, ('utterance_id', 'coder', 'boundary_reasons', 'start_s', 'end_s'))):
                ttk.Label(window, text=title).pack(anchor='w', padx=8, pady=(8, 2))
                frame = ttk.Frame(window); frame.pack(fill='both', expand=True, padx=8)
                tree = ttk.Treeview(frame, columns=columns, show='headings', height=8)
                for c in columns:
                    tree.heading(c, text=c.replace('_', ' ')); tree.column(c, width=180, anchor='w')
                for r in rows:
                    tree.insert('', 'end', values=tuple(', '.join(r[c]) if isinstance(r[c], list) else r[c] for c in columns))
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
        self.coding_view = waveform.draw_block(canvas, a, b, self.coding_items, chosen, lo_hi,
                                               codable=lambda s: s.get('codable'))
        self.coding_view.block_id = row['block_id']
