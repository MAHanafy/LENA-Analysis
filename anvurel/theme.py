"""One visual theme for ADELA: colours, scalable fonts, primary buttons and clear choice states."""

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

ACCENT = '#1f5f8b'
ACCENT_ACTIVE = '#174a6d'
INK = '#1d2730'
MUTED = '#4f5d6a'
GROUND = '#f4f6f8'
SURFACE = '#ffffff'
LINE = '#b8c2cc'  # decorative lines only
FIELD_LINE = '#76838f'  # edges of controls: at least 3:1 against the background (WCAG 1.4.11)
ERROR = '#b42318'
ERROR_FIELD = '#fdecea'
SELECTED = '#d4e6f5'

DEFAULT_SIZE = 10
SIZES = range(8, 17)

# Named fonts: name -> (size offset from the base size, weight)
FONTS = {
    'AnvTitle': (8, 'bold'),
    'AnvHeading': (6, 'bold'),
    'AnvChoice': (1, 'normal'),
    'AnvChoiceOn': (1, 'bold'),
    'AnvSmall': (-1, 'normal'),
    'AnvBold': (0, 'bold'),
    'AnvCardTitle': (3, 'bold'),
    'AnvLink': (0, 'normal'),
}
KEEP = {}
SCALE = 1.0  # display pixels per 1/96 inch, set by apply()
SYSTEM_FONTS = ('TkDefaultFont', 'TkTextFont', 'TkMenuFont', 'TkHeadingFont', 'TkCaptionFont', 'TkTooltipFont')


def dpi_aware():
    """Ask Windows for sharp text on scaled displays. Call before the first Tk window."""
    try:
        import ctypes

        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            ctypes.windll.user32.SetProcessDPIAware()
    except (ImportError, AttributeError, OSError):
        pass


def px(value):
    """A size designed at 96 dpi, in this display's pixels."""
    return int(round(value * SCALE))


def clamp_size(value):
    try:
        value = int(value)
    except (TypeError, ValueError):
        return DEFAULT_SIZE
    return min(max(value, SIZES[0]), SIZES[-1])


def apply(root, size=DEFAULT_SIZE):
    """Set the theme and fonts on a Tk root. Safe to call again to change the text size."""
    global SCALE
    size = clamp_size(size)
    try:
        SCALE = max(1.0, root.winfo_fpixels('1i') / 96)
    except tk.TclError:
        SCALE = 1.0
    for name in SYSTEM_FONTS:
        try:
            tkfont.nametofont(name, root=root).configure(family='Segoe UI', size=size)
        except tk.TclError:
            pass
    for name, (offset, weight) in FONTS.items():
        try:
            tkfont.nametofont(name, root=root).configure(family='Segoe UI', size=size + offset, weight=weight)
        except tk.TclError:  # keep a reference: Tk deletes a named font when its Font object is collected
            KEEP[name] = tkfont.Font(root=root, name=name, family='Segoe UI', size=size + offset, weight=weight)
    tkfont.nametofont('AnvLink', root=root).configure(underline=True)
    style = ttk.Style(root)
    if style.theme_use() != 'clam':
        style.theme_use('clam')
    line = tkfont.nametofont('TkDefaultFont', root=root).metrics('linespace')
    style.configure(
        '.',
        background=GROUND,
        foreground=INK,
        bordercolor=LINE,
        focuscolor=ACCENT,
        troughcolor='#e3e8ed',
        selectbackground=ACCENT,
        selectforeground=SURFACE,
    )
    focus = dict(focuscolor=ACCENT, focusthickness=max(2, px(2)))
    style.configure('TFrame', background=GROUND)
    style.configure('TLabel', background=GROUND, foreground=INK)
    style.configure('TLabelframe', background=GROUND, bordercolor=LINE)
    style.configure('TLabelframe.Label', background=GROUND, foreground=MUTED, font='AnvBold')
    style.configure(
        'TCheckbutton',
        background=GROUND,
        indicatorsize=int(line * 0.7),
        indicatormargin=(0, 0, px(6), 0),
        upperbordercolor=FIELD_LINE,
        lowerbordercolor=FIELD_LINE,
        **focus,
    )
    style.map(
        'TCheckbutton',
        background=[('active', GROUND)],
        upperbordercolor=[('focus', ACCENT)],
        lowerbordercolor=[('focus', ACCENT)],
    )
    style.configure('TButton', background='#e8ecf0', bordercolor=FIELD_LINE, padding=(px(10), px(4)), **focus)
    style.map(
        'TButton',
        background=[('disabled', '#eef1f4'), ('pressed', '#d5dce3'), ('active', '#dde3e9')],
        bordercolor=[('focus', ACCENT)],
        lightcolor=[('focus', ACCENT)],
        darkcolor=[('focus', ACCENT)],
    )
    style.configure(
        'Accent.TButton',
        background=ACCENT,
        foreground=SURFACE,
        bordercolor=ACCENT_ACTIVE,
        font='AnvBold',
        padding=(px(14), px(5)),
        focuscolor=SURFACE,
        focusthickness=max(2, px(2)),
    )
    style.map(
        'Accent.TButton',
        background=[('disabled', '#9fb6c8'), ('pressed', ACCENT_ACTIVE), ('active', ACCENT_ACTIVE)],
        foreground=[('disabled', '#eef1f4')],
        bordercolor=[('focus', INK)],
        lightcolor=[('focus', SURFACE)],
        darkcolor=[('focus', SURFACE)],
    )
    # A text link that acts as a button, such as Help for this screen. The focus draws its border.
    style.configure(
        'Link.TButton',
        background=GROUND,
        foreground=ACCENT,
        bordercolor=GROUND,
        lightcolor=GROUND,
        darkcolor=GROUND,
        font='AnvLink',
        padding=(px(6), px(3)),
    )
    style.map(
        'Link.TButton',
        background=[('pressed', '#d5dce3'), ('active', '#e6edf3')],
        foreground=[('active', ACCENT_ACTIVE)],
        bordercolor=[('focus', ACCENT)],
        lightcolor=[('focus', ACCENT)],
        darkcolor=[('focus', ACCENT)],
    )
    style.configure(
        'CardLink.TButton',
        background=SURFACE,
        foreground=ACCENT,
        bordercolor=SURFACE,
        lightcolor=SURFACE,
        darkcolor=SURFACE,
        font='AnvLink',
        padding=(px(6), px(3)),
    )
    style.map(
        'CardLink.TButton',
        background=[('pressed', '#d5dce3'), ('active', '#e6edf3')],
        foreground=[('active', ACCENT_ACTIVE)],
        bordercolor=[('focus', ACCENT)],
        lightcolor=[('focus', ACCENT)],
        darkcolor=[('focus', ACCENT)],
    )
    # A focused field gets a 2-pixel accent edge: the outer border plus the inner light line.
    field_focus = dict(bordercolor=[('focus', ACCENT)], lightcolor=[('focus', ACCENT)])
    style.configure('TEntry', fieldbackground=SURFACE, padding=px(3), bordercolor=FIELD_LINE)
    style.map('TEntry', **field_focus)
    style.configure('Invalid.TEntry', fieldbackground=ERROR_FIELD, bordercolor=ERROR, lightcolor=ERROR, darkcolor=ERROR)
    style.configure('TCombobox', fieldbackground=SURFACE, padding=px(3), bordercolor=FIELD_LINE, arrowcolor=INK)
    style.map(
        'TCombobox',
        fieldbackground=[('readonly', SURFACE)],
        selectbackground=[('readonly', 'focus', SELECTED), ('readonly', SURFACE)],
        selectforeground=[('readonly', INK)],
        foreground=[('disabled', MUTED), ('readonly', 'focus', INK)],  # clam turns it white, which hid the value
        **field_focus,
    )
    style.configure(
        'Invalid.TCombobox', fieldbackground=ERROR_FIELD, bordercolor=ERROR, lightcolor=ERROR, darkcolor=ERROR
    )
    style.map('Invalid.TCombobox', fieldbackground=[('readonly', ERROR_FIELD)])
    style.configure('Invalid.TLabelframe', bordercolor=ERROR)
    style.configure('Invalid.TLabelframe.Label', background=GROUND, foreground=ERROR, font='AnvBold')
    style.configure('Invalid.TLabel', foreground=ERROR, font='AnvBold')
    style.configure('Error.TLabel', foreground=ERROR, font='AnvBold')
    style.configure('Title.TLabel', font='AnvTitle')
    style.configure('Heading.TLabel', font='AnvHeading')
    style.configure('Muted.TLabel', foreground=MUTED)
    style.configure('Strong.TLabel', font='AnvBold')
    style.configure('Card.TFrame', background=SURFACE, bordercolor=LINE, relief='solid', borderwidth=1)
    style.configure('CardBody.TFrame', background=SURFACE, borderwidth=0)
    style.configure('Card.TLabel', background=SURFACE, foreground=INK)
    style.configure('CardTitle.TLabel', background=SURFACE, foreground=ACCENT, font='AnvCardTitle')
    style.configure('CardMuted.TLabel', background=SURFACE, foreground=MUTED)
    style.configure('TNotebook', background=GROUND, bordercolor=LINE)
    style.configure('TNotebook.Tab', padding=(px(12), px(5)), background='#e3e8ed', **focus)
    style.map('TNotebook.Tab', background=[('selected', SURFACE)], foreground=[('selected', ACCENT)])
    # The pages inside Prepare, Review and Supervisor: a lighter second row of tabs.
    style.configure('Sub.TNotebook', background=GROUND, bordercolor=LINE, tabmargins=(0, 0, 0, 0))
    style.configure(
        'Sub.TNotebook.Tab', padding=(px(10), px(3)), background=GROUND, foreground=MUTED, bordercolor=LINE, **focus
    )
    style.map(
        'Sub.TNotebook.Tab',
        background=[('selected', SURFACE), ('active', '#e8eef4')],
        foreground=[('selected', ACCENT), ('active', INK)],
    )
    style.configure(
        'Treeview', rowheight=int(line * 1.5), fieldbackground=SURFACE, background=SURFACE, bordercolor=FIELD_LINE
    )
    style.configure('Treeview.Heading', font='AnvBold', background='#e8ecf0')
    style.map('Treeview', background=[('selected', ACCENT)], foreground=[('selected', SURFACE)], **field_focus)
    root.configure(background=GROUND)
    keyboard(root)
    return size


class _Key:
    """A plain key event, for moving within a group from code."""

    def __init__(self, widget, state=0):
        self.widget, self.state = widget, state


def _press(event):
    """Enter activates the focused button, as on other Windows dialogs. Ctrl+Enter stays a window shortcut."""
    if not event.state & 0x4 and not event.widget.instate(['disabled']):
        event.widget.invoke()
        return 'break'
    return None


def _tree_focus(event):
    """Give a list a current row when it gets the keyboard focus, so the arrow keys work at once."""
    tree = event.widget
    try:
        if not tree.focus() and tree.get_children():
            tree.focus(tree.selection()[0] if tree.selection() else tree.get_children()[0])
    except tk.TclError:
        pass


def keyboard(root):
    """Keyboard behaviour shared by every window."""
    root.bind_class('TButton', '<Return>', _press)
    root.bind_class('TButton', '<KP_Enter>', _press)
    root.bind_class('Treeview', '<FocusIn>', _tree_focus, add='+')


def focus_first(container, tries=20):
    """Put the keyboard focus on the first control inside a page, once the page is on screen."""
    try:
        widget = container.tk_focusNext() if container.winfo_viewable() else None
        if widget is not None and str(widget).startswith(str(container) + '.'):
            widget.focus_set()
        elif tries:
            # Not on screen yet, or its controls are not mapped yet (a page inside a tab maps a moment later).
            # Scheduled on the window, which cancels its pending callbacks when it closes.
            container.winfo_toplevel().after(100, lambda: focus_first(container, tries - 1))
    except (tk.TclError, KeyError):
        pass


def choice_buttons(parent, variable, options, widgets=None, **pack):
    """Large toggle buttons for one label. The chosen one is tinted, bold and ticked, so the state never rests on colour alone.

    options is a sequence of (caption, value). Returns the buttons.
    """
    buttons = []

    def step(event, offset):
        """Arrow keys move the focus within the group; Space or Enter chooses. Ctrl+arrows stay with the window."""
        if event.state & 0x4:
            return None
        usable = [b for b in buttons if str(b.cget('state')) != 'disabled']
        if event.widget in usable:
            usable[(usable.index(event.widget) + offset) % len(usable)].focus_set()
        return 'break'

    for caption, value in options:
        button = tk.Radiobutton(
            parent,
            text=caption,
            variable=variable,
            value=value,
            indicatoron=False,
            font='AnvChoice',
            padx=px(10),
            pady=px(5),
            relief='raised',
            borderwidth=1,
            overrelief='raised',
            background=SURFACE,
            activebackground='#e8f0f7',
            selectcolor=SELECTED,
            foreground=INK,
            disabledforeground='#9aa5ae',
            highlightthickness=max(2, px(2)),
            highlightcolor=ACCENT,
            highlightbackground=GROUND,
            cursor='hand2',
        )
        button.caption, button.value = caption, value
        button.move = lambda offset, b=button: step(_Key(b), offset)
        button.bind('<Left>', lambda e: step(e, -1))
        button.bind('<Up>', lambda e: step(e, -1))
        button.bind('<Right>', lambda e: step(e, 1))
        button.bind('<Down>', lambda e: step(e, 1))
        button.bind('<Return>', lambda e: None if e.state & 0x4 else e.widget.invoke())
        button.pack(side='left', padx=px(3), **pack)
        buttons.append(button)
        if widgets is not None:
            widgets.append(button)

    def refresh(*args):
        try:
            current = variable.get()
        except tk.TclError:
            return
        for b in buttons:
            on = b.value == current
            try:
                b.configure(
                    text=('✓ ' if on else '') + b.caption,
                    font='AnvChoiceOn' if on else 'AnvChoice',
                    relief='sunken' if on else 'raised',
                )
            except tk.TclError:
                pass

    variable.trace_add('write', refresh)
    refresh()
    return buttons
