"""Waveform drawing with a seconds axis, target and context labels, and a playhead."""

import math
import time
import tkinter as tk
from tkinter import font as tkfont

WAVE = '#245d78'
TARGET = '#c9dff0'
TARGET_EDGE = '#1f5f8b'
CONTEXT = '#eef1f4'
OTHER = '#9aa5ae'
TEXT = '#44515c'
PLAYHEAD = '#c0392b'


def nice_step(span, max_ticks):
    """A 1, 2 or 5 times power-of-ten step giving at most max_ticks ticks over span seconds."""
    if span <= 0 or max_ticks < 1:
        return 1.0
    raw = span / max_ticks
    power = 10 ** math.floor(math.log10(raw))
    for factor in (1, 2, 5, 10):
        if factor * power >= raw:
            return factor * power
    return 10 * power


def ticks(a, b, max_ticks):
    """Tick times from a to b (inclusive where they fall on a step)."""
    step = nice_step(b - a, max_ticks)
    first = math.ceil(a / step - 1e-9) * step
    count = int(math.floor((b - first) / step + 1e-9)) + 1
    return [round(first + i * step, 10) for i in range(max(count, 0))]


def label(t, step):
    decimals = 0 if step >= 1 else min(3, -math.floor(math.log10(step)))
    return f'{t:.{decimals}f} s'


class View:
    """Maps times in [a, b] to x pixels across a canvas width."""

    def __init__(self, canvas, a, b):
        self.canvas, self.a, self.b = canvas, a, b
        self.w = max(canvas.winfo_width(), 100)
        self.h = max(canvas.winfo_height(), 80)
        try:  # room for one line of labels above the wave and the seconds axis under it
            line = tkfont.nametofont('AnvSmall', root=canvas).metrics('linespace')
        except tk.TclError:
            line = 14
        self.top = line + 4
        self.wave_h = self.h - line - 6

    def x(self, t):
        return self.w * (t - self.a) / max(self.b - self.a, 1e-9)


def draw_axis(view):
    c = view.canvas
    y = view.wave_h
    c.create_line(0, y, view.w, y, fill=OTHER)
    max_ticks = max(2, int(view.w // 90))
    step = nice_step(view.b - view.a, max_ticks)
    for t in ticks(view.a, view.b, max_ticks):
        x = view.x(t)
        c.create_line(x, y, x, y + 4, fill=OTHER)
        anchor = 'nw' if x < 20 else 'ne' if x > view.w - 20 else 'n'
        c.create_text(x, y + 4, text=label(t, step), anchor=anchor, fill=TEXT, font='AnvSmall')


def draw_envelope(view, lo, hi):
    """lo and hi are per-column minima and maxima in -1..1."""
    c, mid, amp = view.canvas, (view.top + view.wave_h) / 2, (view.wave_h - view.top) * 0.45
    n = len(lo)
    for k in range(n):
        x = k * view.w / max(n, 1)
        c.create_line(x, mid - float(hi[k]) * amp, x, mid - float(lo[k]) * amp, fill=WAVE)


def envelope(samples, columns):
    step = max(1, len(samples) // max(columns, 1))
    lo, hi = [], []
    for start in range(0, len(samples), step):
        if len(lo) >= columns:
            break
        chunk = samples[start : start + step]
        lo.append(float(chunk.min()))
        hi.append(float(chunk.max()))
    return lo, hi


def draw_interval(canvas, samples, rate, a, b, start, end):
    """Guided and review waveform: target band between start and end, context on either side."""
    canvas.delete('all')
    view = View(canvas, a, b)
    x0, x1 = view.x(start), view.x(end)
    canvas.create_rectangle(0, 0, x0, view.wave_h, fill=CONTEXT, outline='')
    canvas.create_rectangle(x1, 0, view.w, view.wave_h, fill=CONTEXT, outline='')
    canvas.create_rectangle(x0, 0, x1, view.wave_h, fill=TARGET, outline='')
    lo, hi = envelope(samples[round(a * rate) : round(b * rate)], int(view.w))
    draw_envelope(view, lo, hi)
    for x in (x0, x1):
        canvas.create_line(x, 0, x, view.wave_h, fill=TARGET_EDGE, width=2)
    canvas.create_text(x0 + 4, 3, text='target', anchor='nw', fill=TARGET_EDGE, font='AnvBold')
    if x0 > 60:
        canvas.create_text(4, 3, text='context', anchor='nw', fill=TEXT, font='AnvSmall')
    if view.w - x1 > 60:
        canvas.create_text(view.w - 4, 3, text='context', anchor='ne', fill=TEXT, font='AnvSmall')
    draw_axis(view)
    return view


def draw_block(canvas, a, b, items, chosen, lo_hi, codable=lambda s: s['target']):
    """Stage 1 block strip: numbered target bands, context as a grey bar, the chosen target outlined."""
    canvas.delete('all')
    view = View(canvas, a, b)
    for s in items:
        if codable(s):
            on = s is chosen
            canvas.create_rectangle(
                view.x(s['start']),
                0,
                view.x(s['end']),
                view.wave_h,
                outline=TARGET_EDGE if on else '',
                width=2,
                fill='#a9cbe6' if on else TARGET,
            )
            canvas.create_text(
                view.x(s['start']) + 3,
                2,
                anchor='nw',
                text=str(s['target_number']),
                fill=TARGET_EDGE,
                font='AnvBold' if on else 'AnvSmall',
            )
        else:
            canvas.create_rectangle(
                view.x(s['start']), view.wave_h - 5, view.x(s['end']), view.wave_h, fill=OTHER, outline=''
            )
    if lo_hi is not None:
        draw_envelope(view, *lo_hi)
    draw_axis(view)
    return view


class Playhead:
    """A moving red line on the canvases that show the audio being played."""

    def __init__(self, root):
        self.root, self.job, self.views = root, None, []

    def start(self, views, t0, t1, speed=1.0, loop=False):
        self.stop()
        self.views = [v for v in views if v is not None]
        if not self.views or t1 <= t0:
            return
        self.t0, self.t1, self.speed, self.loop = t0, t1, speed, loop
        self.began = time.monotonic()
        self.tick()

    def tick(self):
        elapsed = (time.monotonic() - self.began) * self.speed
        span = self.t1 - self.t0
        if elapsed > span and not self.loop:
            self.job = None
            self.clear()
            return
        t = self.t0 + (elapsed % span if self.loop else elapsed)
        for view in self.views:
            c = view.canvas
            try:
                c.delete('playhead')
                if view.a <= t <= view.b:
                    x = view.x(t)
                    c.create_line(x, 0, x, view.wave_h, fill=PLAYHEAD, width=2, tags='playhead')
            except tk.TclError:  # the canvas was destroyed; the next tick tries again
                pass
        if self.job is not None:  # never run two timers
            self.root.after_cancel(self.job)
        self.job = self.root.after(40, self.tick)

    def clear(self):
        for view in self.views:
            try:
                view.canvas.delete('playhead')
            except tk.TclError:
                pass

    def stop(self):
        if self.job is not None:
            try:
                self.root.after_cancel(self.job)
            except tk.TclError:
                pass
            self.job = None
        self.clear()
