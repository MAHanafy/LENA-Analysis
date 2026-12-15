"""Guided annotation controls and recoverable review actions."""

import tkinter as tk
from tkinter import ttk

import core
import review_tools
import theme
import ui_text
import waveform


class GuidedReviewMixin:
    def init_guided(self):
        self.loop_audio = tk.BooleanVar(value=False)
        self.playback_speed = tk.StringVar(value='1.0')
        self.draft_status = tk.StringVar(value='Forms are saved for recovery. Approval is always explicit.')
        self.review_progress = tk.StringVar(value='Prepare or load a recording to begin.')
        self.autosave_after = None
        self.undo_tokens = []
        self.wave_views = []
        self.playhead = None

    def make_guided(self):
        footer = self.guided_footer = ttk.Frame(self.guided_tab)
        footer.pack(side='bottom', fill='x', pady=(5, 0))
        container = ttk.Frame(self.guided_tab)
        container.pack(fill='both', expand=True)
        scroll = self.guided_scroll = tk.Canvas(container, highlightthickness=0, borderwidth=0)
        bar = ttk.Scrollbar(container, orient='vertical', command=scroll.yview)
        bar.pack(side='right', fill='y')
        scroll.pack(side='left', fill='both', expand=True)
        scroll.configure(yscrollcommand=bar.set)
        page = ttk.Frame(scroll)
        window = scroll.create_window((0, 0), window=page, anchor='nw')
        page.bind('<Configure>', lambda event: scroll.configure(scrollregion=scroll.bbox('all')))
        self.guided_wrapped = []

        def resize(event):
            scroll.itemconfigure(window, width=event.width)
            for label in self.guided_wrapped:
                label.configure(wraplength=max(theme.px(240), event.width - theme.px(20)))
            if hasattr(self, 'guided_recovery_label'):
                self.guided_recovery_label.configure(wraplength=max(theme.px(200), event.width - theme.px(310)))

        scroll.bind('<Configure>', resize)
        ttk.Label(page, text='Listen, label, then approve', style='Heading.TLabel').pack(anchor='w')
        ttk.Label(page, textvariable=self.review_progress).pack(anchor='w', pady=(2, 6))
        self.button_bar(
            page,
            [
                ('Load run', self.choose_run),
                ('Previous', lambda: self.guided_next(-1)),
                ('Next', self.guided_next),
                ('Review list', lambda: self.tabs.select(self.review_tab)),
                ('Open in Praat', self.praat),
                ('Finish and save Praat', self.finish_praat),
            ],
        )
        sound = ttk.Frame(page)
        sound.pack(fill='x', pady=5)
        for text, command in [
            ('Play interval', self.play_interval),
            ('Play context', self.play),
            ('Stop', self.stop_audio),
        ]:
            ttk.Button(sound, text=text, command=command).pack(side='left', padx=(0, 6))
        ttk.Label(sound, text='Speed').pack(side='left', padx=(10, 5))
        ttk.Combobox(
            sound, textvariable=self.playback_speed, values=('1.0', '0.85', '0.75'), state='readonly', width=6
        ).pack(side='left')
        ttk.Checkbutton(sound, text='Loop interval', variable=self.loop_audio).pack(side='left', padx=12)
        ttk.Checkbutton(sound, text='Play after Next', variable=self.autoplay).pack(side='left')
        self.guided_canvas = tk.Canvas(page, height='92p', background=theme.SURFACE, highlightthickness=0)
        self.guided_canvas.pack(fill='x', pady=6)
        self.guided_canvas.bind('<Configure>', self.redraw_selection)
        self.canvas.bind('<Configure>', self.redraw_selection)
        ttk.Label(page, textvariable=self.detail).pack(anchor='w')
        for variable in (self.evidence, self.transcript_preview):
            label = ttk.Label(page, textvariable=variable, wraplength=theme.px(900))
            label.pack(anchor='w', pady=3)
            self.guided_wrapped.append(label)
        for title, key in [('Speaker and listener', 'speaker'), ('Valence', 'valence'), ('Arousal', 'arousal')]:
            box = ttk.LabelFrame(page, text=title, padding=5)
            box.pack(fill='x', pady=3)
            theme.choice_buttons(box, self.vars[key], [(word, code) for code, word in ui_text.FIELDS[key].items()])
            self.invalid_targets[key].append((box, 'TLabelframe', 'Invalid.TLabelframe'))
        bounds = ttk.Frame(page)
        bounds.pack(fill='x', pady=6)
        for key, title in [('start', 'Start seconds'), ('end', 'End seconds')]:
            ttk.Label(bounds, text=title).pack(side='left', padx=(0, 5))
            ttk.Entry(bounds, textvariable=self.vars[key], width=12).pack(side='left', padx=(0, 12))
        ttk.Button(bounds, text='Apply boundaries', command=self.boundaries).pack(side='left')
        primary = ttk.Frame(footer)
        primary.pack(fill='x', pady=(2, 4))
        ttk.Label(primary, text='Reviewer ID').pack(side='left', padx=(0, 6))
        reviewer = ttk.Entry(primary, textvariable=self.vars['reviewer'], width=18)
        reviewer.pack(side='left', padx=(0, 12))
        self.invalid_targets['reviewer'].append((reviewer, 'TEntry', 'Invalid.TEntry'))
        ttk.Button(primary, text='Approve and next', style='Accent.TButton', command=self.approve_next).pack(
            side='left', padx=(0, 6)
        )
        ttk.Button(primary, text='Save labels', command=self.save_labels).pack(side='left', padx=(0, 6))
        ttk.Label(primary, textvariable=self.approval_message, style='Error.TLabel').pack(side='left', padx=8)
        recovery = ttk.Frame(footer)
        recovery.pack(fill='x', pady=(0, 4))
        for text, command in [
            ('Exclude interval', self.exclude),
            ('Undo last change', self.undo_change),
            ('Export approved', self.export),
            ('Restore saved form', self.restore_form),
            ('Reset form', self.reset_form),
        ]:
            ttk.Button(recovery, text=text, command=command).pack(side='left', padx=(0, 6))
        self.guided_recovery_label = ttk.Label(recovery, textvariable=self.draft_status, wraplength=theme.px(600))
        self.guided_recovery_label.pack(side='left', padx=12)
        help_label = ttk.Label(
            page,
            text='FAN and MAN are LENA speaker classes (female and male adult, near). Follow your study protocol for emotion labels.\nNext saves valid form changes without approval. Ctrl+Enter approves; F5 plays context; Escape stops audio.',
            wraplength=theme.px(900),
            style='Muted.TLabel',
        )
        help_label.pack(anchor='w', pady=4)
        self.guided_wrapped.append(help_label)

        def bind_scroll(widget):
            if not isinstance(widget, (ttk.Entry, ttk.Combobox)):
                widget.bind(
                    '<MouseWheel>', lambda event: scroll.yview_scroll(-int(event.delta / 120), 'units'), add='+'
                )
            for child in widget.winfo_children():
                bind_scroll(child)

        bind_scroll(page)

    def redraw_selection(self, event=None):
        if self.run and self.focused_index is not None and self.focused_index < len(self.rows):
            self.draw(self.rows[self.focused_index])

    def cancel_autosave(self):
        if self.autosave_after is not None:
            self.root.after_cancel(self.autosave_after)
            self.autosave_after = None

    def schedule_draft(self):
        self.cancel_autosave()
        if self.run and self.focused_index is not None and not self.praat_active():
            self.draft_status.set('Form changed. Saving recovery copy...')
            self.autosave_after = self.root.after(700, self.autosave_form)

    def autosave_form(self):
        self.autosave_after = None
        if not self.run or not self.dirty or self.focused_index is None or self.praat_active():
            return True
        try:
            values = {key: self.vars[key].get() for key in ('speaker', 'valence', 'arousal', 'start', 'end')}
            review_tools.save_draft(self.run, self.focused_index, values, self.vars['reviewer'].get(), self.grid_hash)
            self.draft_status.set('Recovery form saved. Labels still need explicit saving or approval.')
            return True
        except (ValueError, OSError) as error:
            self.draft_status.set('Recovery form not saved: ' + str(error))
            return False

    def draft_notice(self):
        try:
            draft = review_tools.load_draft(self.run)
            self.draft_status.set(
                'Saved form available. Choose Restore saved form to continue.'
                if draft
                else 'Forms are saved for recovery. Approval is always explicit.'
            )
        except (ValueError, OSError) as error:
            self.draft_status.set('Saved form needs attention: ' + str(error))

    def restore_form(self):
        def action():
            self.require_editable()
            draft = review_tools.load_draft(self.run)
            if not draft:
                self.draft_status.set('No recovery form is available.')
                return
            self.dirty = False
            self.vars['filter'].set('All')
            self.render()
            index = draft['index']
            if str(index) not in self.tree.get_children():
                raise ValueError('The saved form refers to an excluded interval.')
            self.tree.selection_set(str(index))
            self.select()
            self.filling = True
            for key, value in draft['values'].items():
                self.vars[key].set(str(value))
            self.vars['reviewer'].set(draft['reviewer'])
            self.filling = False
            self.dirty = True
            self.draft_status.set('Recovery form restored. Check it, then save or approve.')

        self.guard(action)

    def reset_form(self):
        def action():
            self.require_editable()
            self.cancel_autosave()
            review_tools.clear_draft(self.run)
            self.dirty = False
            self.reload_impl()
            self.draft_status.set('Form reset to the saved annotations.')

        self.guard(action)

    def record_edit(self, operation):
        self.require_editable()
        self.cancel_autosave()
        if core.digest(self.run / 'annotations.TextGrid') != self.grid_hash:
            raise ValueError('Annotations changed externally. Reload before saving.')
        if core.load_run(self.run)[2] != self.reviews:
            raise ValueError('Approvals changed externally. Reload before saving.')
        token = review_tools.checkpoint(self.run)
        try:
            result = operation()
        finally:
            token = review_tools.seal_checkpoint(self.run, token)
            if token['changed']:
                self.undo_tokens.append(token)
                self.undo_tokens = self.undo_tokens[-20:]
        review_tools.clear_draft(self.run)
        self.dirty = False
        self.draft_status.set('Saved. Undo is available for this session.')
        return result

    def undo_change(self):
        def action():
            self.require_editable()
            self.cancel_autosave()
            if self.dirty:
                review_tools.clear_draft(self.run)
                self.dirty = False
                self.reload_impl()
                self.draft_status.set('Unsaved form reset. Saved annotations were retained.')
                return
            if not self.undo_tokens:
                raise ValueError('There is no saved change to undo in this session.')
            review_tools.undo(self.run, self.undo_tokens[-1], self.grid_hash)
            self.undo_tokens.pop()
            review_tools.clear_draft(self.run)
            self.reload_impl()
            self.draft_status.set('The previous annotations and approvals were restored.')

        self.guard(action)

    def guided_next(self, direction=1):
        def action():
            if self.dirty:
                self.save_labels_impl()
            self.next_candidate(direction)

        self.guard(action)

    def stop_audio(self):
        import winsound

        winsound.PlaySound(None, 0)
        if self.playhead is not None:
            self.playhead.stop()

    def start_playhead(self, views, t0, t1, speed=1.0, loop=False):
        if self.playhead is None:
            self.playhead = waveform.Playhead(self.root)
        self.playhead.start(views, t0, t1, speed, loop)

    def play_range(self, start, end, context=0.0, loop=False):
        import winsound

        self.require_run()
        self.stop_audio()
        path = review_tools.make_playback(self.run, start, end, speed=float(self.playback_speed.get()), context=context)
        flags = winsound.SND_FILENAME | winsound.SND_ASYNC
        if loop:
            flags |= winsound.SND_LOOP
        winsound.PlaySound(str(path), flags)
        self.start_playhead(
            self.wave_views,
            max(0.0, start - context),
            min(self.meta['duration'], end + context),
            float(self.playback_speed.get()),
            loop,
        )

    def play_interval(self):
        def action():
            row = self.rows[self.selected_index()]
            self.play_range(row['start'], row['end'], loop=self.loop_audio.get())

        self.guard(action)
