"""Start page, role-based tabs, and the menu bar with help."""

import sys
import tkinter as tk
from pathlib import Path
from tkinter import font as tkfont
from tkinter import ttk

import automation
import theme

ROLES = {
    'all': 'All tools',
    'pilot': 'Pilot review',
    'coder': 'Stage 1 coder',
    'supervisor': 'Supervisor',
}
ROLE_TABS = {
    'pilot': ('prepare_tab', 'guided_tab', 'review_tab', 'transcript_tab'),
    'coder': ('coding_tab',),
    'supervisor': (
        'prepare_tab',
        'batch_tab',
        'guided_tab',
        'review_tab',
        'transcript_tab',
        'compare_tab',
        'stage1_tab',
        'coding_tab',
    ),
}
TAB_ORDER = (
    'prepare_tab',
    'batch_tab',
    'guided_tab',
    'review_tab',
    'transcript_tab',
    'compare_tab',
    'stage1_tab',
    'coding_tab',
)
SHORTCUTS = (
    ('Ctrl+Enter', 'Approve and go to the next candidate'),
    ('Ctrl+S', 'Save labels without approval'),
    ('Ctrl+Right / Ctrl+Left', 'Next or previous candidate'),
    ('F5', 'Play with one second of context'),
    ('Escape', 'Stop audio'),
    ('F6', 'Open the selection in Praat'),
    ('Ctrl+plus / Ctrl+minus / Ctrl+0', 'Larger, smaller or default text'),
    ('F1', 'Quick start'),
    ('Tab / Shift+Tab', 'Next or previous control'),
    ('Ctrl+Tab / Ctrl+Shift+Tab', 'Next or previous tab'),
    ('Arrow keys', 'Move between the choices of one label'),
    ('Space or Enter', 'Press the button or choice that has the focus'),
    ('Alt+F, Alt+V, Alt+H', 'Open the File, View or Help menu'),
)


def visible_tabs(role):
    """Tab attribute names shown for a role, in notebook order."""
    wanted = ROLE_TABS.get(role, TAB_ORDER)
    return [name for name in TAB_ORDER if name in wanted]


def quick_start_path():
    """The quick start file beside the installed program, or in the source tree."""
    here = Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parent
    for path in (here / 'QUICK_START.txt', here / 'installer' / 'QUICK_START.txt'):
        if path.is_file():
            return path
    return None


class HomeUIMixin:
    def init_home(self, role):
        self.role = tk.StringVar(master=self.root, value=role if role in ROLES else 'all')

    def make_home(self):
        page = self.home_tab
        ttk.Label(page, text='What are you working on?', style='Heading.TLabel').pack(anchor='w')
        ttk.Label(
            page,
            text='Choose a path. Every step stays on this computer, and nothing is approved until you approve it.',
            style='Muted.TLabel',
        ).pack(anchor='w', pady=(theme.px(2), theme.px(12)))
        cards = ttk.Frame(page)
        cards.pack(fill='x')
        paths = (
            (
                'Pilot review',
                'Prepare a LENA recording, then listen to and label each adult segment.',
                (
                    'Prepare a recording or a folder',
                    'Listen, label and approve in Guided review',
                    'Export the approved clips',
                ),
                [
                    ('Prepare a recording', lambda: self.open_tab(self.prepare_tab), 'accent'),
                    ('Open a prepared run', self.choose_run),
                ],
            ),
            (
                'Stage 1 coding',
                'Code your assigned blocks. The form opens once you have heard the whole block.',
                (
                    'Open the Stage 1 project',
                    'Play the block, then label each numbered target',
                    'Submit and go to the next target',
                ),
                [('Start coding', lambda: self.open_tab(self.coding_tab), 'accent')],
            ),
            (
                'Supervisor tools',
                'Build Stage 1 projects, prepare folders in batch, and compare two reviewers.',
                ('Scan blocks and assign coders', 'Prepare whole folders in batch', 'Compare reviews and agreement'),
                [
                    ('Stage 1 blocks', lambda: self.open_tab(self.stage1_tab), 'accent'),
                    ('Batch', lambda: self.open_tab(self.batch_tab)),
                    ('Compare', lambda: self.open_tab(self.compare_tab)),
                ],
            ),
        )
        self.home_buttons = {}
        for column, (title, text, steps, buttons) in enumerate(paths):
            card = ttk.Frame(cards, style='Card.TFrame', padding=theme.px(16))
            card.grid(row=0, column=column, sticky='nsew', padx=(0 if column == 0 else theme.px(12), 0))
            cards.columnconfigure(column, weight=1, uniform='card')
            ttk.Label(card, text=title, style='CardTitle.TLabel').pack(anchor='w')
            ttk.Label(card, text=text, style='Card.TLabel', wraplength=theme.px(330)).pack(
                anchor='w', pady=(theme.px(4), theme.px(10))
            )
            for number, step in enumerate(steps, 1):
                ttk.Label(card, text=f'{number}.  {step}', style='CardMuted.TLabel', wraplength=theme.px(330)).pack(
                    anchor='w', pady=1
                )
            row = ttk.Frame(card, style='CardBody.TFrame')
            row.pack(anchor='w', pady=(theme.px(14), 0))
            for item in buttons:
                label, command = item[0], item[1]
                style = 'Accent.TButton' if len(item) > 2 else 'TButton'
                button = ttk.Button(row, text=label, command=command, style=style)
                button.pack(side='left', padx=(0, theme.px(6)))
                self.home_buttons[label] = button
        roles = ttk.Frame(page)
        roles.pack(anchor='w', pady=(theme.px(20), 0))
        ttk.Label(roles, text='Show tabs for', style='Strong.TLabel').pack(side='left', padx=(0, theme.px(8)))
        self.role_buttons = theme.choice_buttons(roles, self.role, [(name, key) for key, name in ROLES.items()])
        self.role.trace_add('write', lambda *args: self.apply_role())
        ttk.Label(
            page, text='Hidden tabs keep their work. Choose All tools to see every tab again.', style='Muted.TLabel'
        ).pack(anchor='w', pady=(theme.px(6), 0))
        ttk.Label(
            page,
            text=f'ADELA {automation.VERSION}  •  F1 opens the quick start  •  Help menu: shortcuts and About',
            style='Muted.TLabel',
        ).pack(anchor='w', side='bottom')

    def open_tab(self, page):
        if str(page) not in self.tabs.tabs() or self.tabs.tab(page, 'state') == 'hidden':
            self.role.set('all')
        self.tabs.select(page)
        self.root.after_idle(lambda: theme.focus_first(page))

    def apply_role(self):
        shown = set(visible_tabs(self.role.get()))
        current = self.tabs.select()
        for name in TAB_ORDER:
            page = getattr(self, name)
            if name in shown:
                self.tabs.add(page)
            else:
                self.tabs.hide(page)
        if current and self.tabs.tab(current, 'state') == 'hidden':
            self.tabs.select(self.home_tab)
        if hasattr(self, 'save_settings'):
            self.save_settings()

    def make_menu(self):
        menu = tk.Menu(self.root, tearoff=False)
        file = tk.Menu(menu, tearoff=False)
        file.add_command(label='Start page', command=lambda: self.tabs.select(self.home_tab))
        file.add_command(label='Open prepared run…', command=self.choose_run)
        file.add_separator()
        file.add_command(label='Exit', command=self.close)
        menu.add_cascade(label='File', menu=file, underline=0)
        view = tk.Menu(menu, tearoff=False)
        view.add_command(label='Larger text', accelerator='Ctrl+plus', command=lambda: self.change_text_size(1))
        view.add_command(label='Smaller text', accelerator='Ctrl+minus', command=lambda: self.change_text_size(-1))
        view.add_command(label='Default text size', accelerator='Ctrl+0', command=lambda: self.change_text_size(0))
        view.add_separator()
        for key, name in ROLES.items():
            view.add_radiobutton(label='Tabs: ' + name, variable=self.role, value=key)
        menu.add_cascade(label='View', menu=view, underline=0)
        helpmenu = tk.Menu(menu, tearoff=False)
        helpmenu.add_command(label='Quick start', accelerator='F1', command=self.show_quick_start)
        helpmenu.add_command(label='Keyboard shortcuts', command=self.show_shortcuts)
        helpmenu.add_separator()
        helpmenu.add_command(label='About ADELA', command=self.show_about)
        menu.add_cascade(label='Help', menu=helpmenu, underline=0)
        self.root.configure(menu=menu)
        self.menu = menu
        self.root.bind('<F1>', lambda event: self.show_quick_start())

    def text_window(self, title, text, width=78, height=28, tabs=None):
        window = tk.Toplevel(self.root)
        window.title(title)
        window.transient(self.root)
        window.configure(background=theme.GROUND)
        body = ttk.Frame(window, padding=theme.px(14))
        body.pack(fill='both', expand=True)
        box = tk.Text(
            body,
            wrap='word',
            width=width,
            height=height,
            relief='flat',
            padx=theme.px(10),
            pady=theme.px(8),
            font='TkTextFont',
            tabs=tabs or '',
            background=theme.SURFACE,
            foreground=theme.INK,
        )
        bar = ttk.Scrollbar(body, orient='vertical', command=box.yview)
        box.configure(yscrollcommand=bar.set)
        bar.pack(side='right', fill='y')
        box.pack(side='left', fill='both', expand=True)
        box.insert('1.0', text)
        box.configure(state='disabled')
        ttk.Button(window, text='Close', command=window.destroy, style='Accent.TButton').pack(
            anchor='e', padx=theme.px(14), pady=(0, theme.px(14))
        )
        window.bind('<Escape>', lambda event: window.destroy())
        return window

    def show_quick_start(self):
        path = quick_start_path()
        try:
            text = path.read_text(encoding='utf-8') if path else ''
        except OSError:
            text = ''
        if not text:
            text = 'The quick start file was not found. The README in the docs folder describes every screen.'
        return self.text_window('ADELA quick start', text)

    def show_shortcuts(self):
        text = '\n'.join(f'{key}\t{action}' for key, action in SHORTCUTS)
        column = max(tkfont.nametofont('TkTextFont').measure(key) for key, _ in SHORTCUTS) + theme.px(24)
        window = self.text_window('Keyboard shortcuts', text, width=70, height=len(SHORTCUTS) + 1, tabs=(column,))
        return window

    def show_about(self):
        text = (
            f'ADELA {automation.VERSION}\n'
            'Adult-Directed and child-directed Emotion Labeling Assistant (formerly ADELA)\n\n'
            'Annotation of adult speech in LENA recordings, with Praat review and Stage 1 coding.\n\n'
            'Recordings, labels and transcripts are processed on this computer and are not sent anywhere. '
            'The optional speech model is downloaded only after you allow it.\n\n'
            f'Python {sys.version.split()[0]}, Tk {self.root.tk.call("info", "patchlevel")}'
        )
        return self.text_window('About ADELA', text, width=64, height=10)
