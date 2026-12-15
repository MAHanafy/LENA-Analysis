"""One visual theme for ANVUREL: colours, scalable fonts, primary buttons and clear choice states."""

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

ACCENT = '#1f5f8b'
ACCENT_ACTIVE = '#174a6d'
INK = '#1d2730'
MUTED = '#4f5d6a'
GROUND = '#f4f6f8'
SURFACE = '#ffffff'
LINE = '#b8c2cc'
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
    style.configure('TFrame', background=GROUND)
    style.configure('TLabel', background=GROUND, foreground=INK)
    style.configure('TLabelframe', background=GROUND, bordercolor=LINE)
    style.configure('TLabelframe.Label', background=GROUND, foreground=MUTED, font='AnvBold')
    style.configure('TCheckbutton', background=GROUND, indicatorsize=int(line * 0.7), indicatormargin=(0, 0, px(6), 0))
    style.map('TCheckbutton', background=[('active', GROUND)])
    style.configure('TButton', background='#e8ecf0', bordercolor=LINE, padding=(px(10), px(4)))
    style.map('TButton', background=[('disabled', '#eef1f4'), ('pressed', '#d5dce3'), ('active', '#dde3e9')])
    style.configure(
        'Accent.TButton',
        background=ACCENT,
        foreground=SURFACE,
        bordercolor=ACCENT_ACTIVE,
        font='AnvBold',
        padding=(px(14), px(5)),
    )
    style.map(
        'Accent.TButton',
        background=[('disabled', '#9fb6c8'), ('pressed', ACCENT_ACTIVE), ('active', ACCENT_ACTIVE)],
        foreground=[('disabled', '#eef1f4')],
    )
    style.configure('TEntry', fieldbackground=SURFACE, padding=px(3))
    style.configure('Invalid.TEntry', fieldbackground=ERROR_FIELD, bordercolor=ERROR, lightcolor=ERROR, darkcolor=ERROR)
    style.configure('TCombobox', fieldbackground=SURFACE, padding=px(3))
    style.map('TCombobox', fieldbackground=[('readonly', SURFACE)])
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
    style.configure('TNotebook.Tab', padding=(px(12), px(5)), background='#e3e8ed')
    style.map('TNotebook.Tab', background=[('selected', SURFACE)], foreground=[('selected', ACCENT)])
    style.configure('Treeview', rowheight=int(line * 1.5), fieldbackground=SURFACE, background=SURFACE)
    style.configure('Treeview.Heading', font='AnvBold', background='#e8ecf0')
    style.map('Treeview', background=[('selected', ACCENT)], foreground=[('selected', SURFACE)])
    root.configure(background=GROUND)
    return size


def choice_buttons(parent, variable, options, widgets=None, **pack):
    """Large toggle buttons for one label. The chosen one is tinted, bold and ticked, so the state never rests on colour alone.

    options is a sequence of (caption, value). Returns the buttons.
    """
    buttons = []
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
            highlightthickness=1,
            highlightcolor=ACCENT,
            cursor='hand2',
        )
        button.caption, button.value = caption, value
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
