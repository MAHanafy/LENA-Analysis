"""Start page, role-based tabs, and the menu bar with help."""

import sys
import tkinter as tk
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
# The five tabs, in order. A tab with pages shows them as a second row of tabs.
SECTIONS = (
    ('home_tab', 'Start', ()),
    ('prepare_section', 'Prepare', (('prepare_tab', 'One recording'), ('batch_tab', 'Whole folder'))),
    (
        'review_section',
        'Review',
        (('guided_tab', 'Guided review'), ('review_tab', 'Table and Praat'), ('transcript_tab', 'Transcript')),
    ),
    ('coding_tab', 'Stage 1 coding', ()),
    ('supervisor_section', 'Supervisor', (('stage1_tab', 'Stage 1 project'), ('compare_tab', 'Compare reviewers'))),
)
# Every screen, in order: a tab without pages, or a page of a tab.
PAGES = tuple(page for name, _, pages in SECTIONS for page in ([p for p, _ in pages] or [name]))
ROLE_TABS = {
    'pilot': ('prepare_section', 'review_section'),
    'coder': ('coding_tab',),
    'supervisor': ('prepare_section', 'review_section', 'coding_tab', 'supervisor_section'),
}
TAB_ORDER = tuple(name for name, _, _ in SECTIONS if name != 'home_tab')
SHORTCUTS = (
    ('Ctrl+Enter', 'Approve and go to the next candidate'),
    ('Ctrl+S', 'Save labels without approval'),
    ('Ctrl+Right / Ctrl+Left', 'Next or previous candidate'),
    ('F5', 'Play with one second of context'),
    ('Escape', 'Stop audio'),
    ('F6', 'Open the selection in Praat'),
    ('Ctrl+plus / Ctrl+minus / Ctrl+0', 'Larger, smaller or default text'),
    ('F1', 'Help for the screen you are on'),
    ('Tab / Shift+Tab', 'Next or previous control'),
    ('Ctrl+Tab / Ctrl+Shift+Tab', 'Next or previous tab'),
    ('Tab to the second row, then arrows', 'Choose a page within Prepare, Review or Supervisor'),
    ('Arrow keys', 'Move between the choices of one label'),
    ('Space or Enter', 'Press the button or choice that has the focus'),
    ('Alt+F, Alt+V, Alt+H', 'Open the File, View or Help menu'),
)


def visible_tabs(role):
    """Tab attribute names shown for a role, in notebook order."""
    wanted = ROLE_TABS.get(role, TAB_ORDER)
    return [name for name in TAB_ORDER if name in wanted]


class HomeUIMixin:
    def init_home(self, role):
        self.role = tk.StringVar(master=self.root, value=role if role in ROLES else 'all')

    def make_sections(self):
        """Add the five tabs to the notebook; Prepare, Review and Supervisor hold their pages in a second row."""
        self.section_of, self.subtabs, self.screen_titles = {}, {}, {}
        for name, title, pages in SECTIONS:
            if not pages:
                frame = ttk.Frame(self.tabs, padding=theme.px(10))
                setattr(self, name, frame)
                self.tabs.add(frame, text=title)
                self.screen_titles[name] = title
                continue
            frame = ttk.Frame(self.tabs, padding=(theme.px(6), theme.px(8), theme.px(6), theme.px(6)))
            setattr(self, name, frame)
            self.tabs.add(frame, text=title)
            inner = self.subtabs[name] = ttk.Notebook(frame, style='Sub.TNotebook')
            inner.pack(fill='both', expand=True)
            for page_name, page_title in pages:
                page = ttk.Frame(inner, padding=theme.px(10))
                setattr(self, page_name, page)
                inner.add(page, text=page_title)
                self.section_of[page_name] = name
                self.screen_titles[page_name] = f'{title} > {page_title}'

    def page_name(self, page):
        return next(name for name in PAGES if str(getattr(self, name)) == str(page))

    def show_page(self, page):
        """Bring a screen to the front: its tab, and its page within that tab."""
        section = self.section_of.get(self.page_name(page))
        if section:
            self.subtabs[section].select(page)
            self.tabs.select(getattr(self, section))
        else:
            self.tabs.select(page)

    def current_page(self):
        """The path of the screen in front, for a tab with pages the page shown in it."""
        top = self.tabs.select()
        for section, inner in self.subtabs.items():
            if str(getattr(self, section)) == top:
                return inner.select()
        return top

    def screen_title(self):
        try:
            return self.screen_titles[self.page_name(self.current_page())]
        except StopIteration:
            return ''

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
        # Each path: title, description, steps, its main button, and links to the other ways in.
        paths = (
            (
                'Pilot review',
                'Prepare a LENA recording, then listen to and label each adult segment.',
                (
                    'Prepare a recording or a folder',
                    'Listen, label and approve on the Review tab',
                    'Export the approved clips',
                ),
                ('Prepare a recording', lambda: self.open_tab(self.prepare_tab)),
                (('Open a prepared run', self.choose_run), ('Try a practice recording', self.practice_recording)),
            ),
            (
                'Stage 1 coding',
                'Code your assigned blocks. The form opens once you have heard the whole block.',
                (
                    'Open the Stage 1 project',
                    'Play the block, then label each numbered target',
                    'Submit and go to the next target',
                ),
                ('Start coding', lambda: self.open_tab(self.coding_tab)),
                (('Practice coding with sample blocks', self.practice_stage1),),
            ),
            (
                'Supervisor tools',
                'Set up Stage 1 projects, prepare whole folders, and check agreement between coders and reviewers.',
                ('Set up a project and assign coders', 'Prepare whole folders', 'Check agreement and compare reviews'),
                ('Stage 1 project', lambda: self.open_tab(self.stage1_tab)),
                (
                    ('Prepare a whole folder', lambda: self.open_tab(self.batch_tab)),
                    ('Compare reviewers', lambda: self.open_tab(self.compare_tab)),
                ),
            ),
        )
        self.home_buttons = {}
        for column, (title, text, steps, primary, links) in enumerate(paths):
            card = ttk.Frame(cards, style='Card.TFrame', padding=theme.px(16))
            card.grid(row=0, column=column, sticky='nsew', padx=(0 if column == 0 else theme.px(12), 0))
            cards.columnconfigure(column, weight=1, uniform='card')
            ttk.Label(card, text=title, style='CardTitle.TLabel').pack(anchor='w')
            wrapped = [ttk.Label(card, text=text, style='Card.TLabel', wraplength=theme.px(330))]
            wrapped[0].pack(anchor='w', pady=(theme.px(4), theme.px(10)))
            for number, step in enumerate(steps, 1):
                label = ttk.Label(card, text=f'{number}.  {step}', style='CardMuted.TLabel', wraplength=theme.px(330))
                label.pack(anchor='w', pady=1)
                wrapped.append(label)
            # Text wraps to the card, so nothing is cut off in a narrow window.
            card.bind(
                '<Configure>',
                lambda event, labels=wrapped: [
                    label.configure(wraplength=max(theme.px(120), event.width - theme.px(36))) for label in labels
                ],
            )
            button = ttk.Button(card, text=primary[0], command=primary[1], style='Accent.TButton')
            button.pack(anchor='w', pady=(theme.px(14), theme.px(4)))
            self.home_buttons[primary[0]] = button
            for label, command in links:
                button = ttk.Button(card, text=label, command=command, style='CardLink.TButton')
                button.pack(anchor='w', pady=(theme.px(2), 0))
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
            text=f'ADELA {automation.VERSION}  •  F1 opens help for the screen you are on  •  '
            'Help menu: user guide, practice and shortcuts',
            style='Muted.TLabel',
        ).pack(anchor='w', side='bottom')

    def open_tab(self, page):
        """Show a screen and put the focus on its first control, showing every tab if the role hides it."""
        name = self.page_name(page)
        frame = getattr(self, self.section_of.get(name, name))
        if str(frame) not in self.tabs.tabs() or self.tabs.tab(frame, 'state') == 'hidden':
            self.role.set('all')
        self.show_page(page)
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
        file.add_command(label='Start page', command=lambda: self.show_page(self.home_tab))
        file.add_command(label='Open prepared run…', command=self.choose_run)
        file.add_command(label='Open Stage 1 project…', command=self.stage1_open)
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
        helpmenu.add_command(label='Help for this screen', accelerator='F1', command=self.show_screen_help)
        helpmenu.add_command(label='User guide', command=self.open_guide)
        helpmenu.add_command(label='Getting started', command=lambda: self.open_guide('getting-started.md'))
        helpmenu.add_command(label='Keyboard shortcuts', command=self.show_shortcuts)
        helpmenu.add_command(label='Glossary', command=lambda: self.open_guide('glossary.md'))
        helpmenu.add_command(label='Troubleshooting', command=lambda: self.open_guide('troubleshooting.md'))
        helpmenu.add_separator()
        helpmenu.add_command(label='Practice with a sample recording', command=self.practice_recording)
        helpmenu.add_command(label='Practice Stage 1 coding', command=self.practice_stage1)
        helpmenu.add_separator()
        helpmenu.add_command(label="What's new", command=lambda: self.open_guide('CHANGELOG.md'))
        helpmenu.add_command(label='Report a problem…', command=self.report_problem)
        helpmenu.add_command(label='About ADELA', command=self.show_about)
        menu.add_cascade(label='Help', menu=helpmenu, underline=0)
        self.root.configure(menu=menu)
        self.menu = menu
        self.root.bind('<F1>', lambda event: self.show_screen_help())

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

    def show_shortcuts(self):
        text = '\n'.join(f'{key}\t{action}' for key, action in SHORTCUTS)
        column = max(tkfont.nametofont('TkTextFont').measure(key) for key, _ in SHORTCUTS) + theme.px(24)
        window = self.text_window('Keyboard shortcuts', text, width=70, height=len(SHORTCUTS) + 1, tabs=(column,))
        return window

    def show_about(self):
        text = (
            f'ADELA {automation.VERSION}\n'
            'Adult-Directed and child-directed Emotion Labeling Assistant (formerly ANVUREL)\n\n'
            'Annotation of adult speech in LENA recordings, with Praat review and Stage 1 coding.\n\n'
            'Recordings, labels and transcripts are processed on this computer and are not sent anywhere. '
            'The optional speech model is downloaded only after you allow it.\n\n'
            f'Python {sys.version.split()[0]}, Tk {self.root.tk.call("info", "patchlevel")}'
        )
        return self.text_window('About ADELA', text, width=64, height=10)
