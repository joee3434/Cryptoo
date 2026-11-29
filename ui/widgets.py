"""Reusable UI components: cards, chips, buttons, inputs, banners."""
import tkinter as tk

import customtkinter as ctk

from ui import theme as th
from ui.icons import Icon

T = th.T

BUTTON_STYLES = {
    # kind: (fill, hover, text colour, border colour or None)
    "primary": (th.EMERALD, "#2BF0B5", "#03130E", None),
    "secondary": (th.SURFACE_2, th.SURFACE_HOVER, th.TEXT, th.BORDER_STRONG),
    "danger": (th.RED_TINT, "#3C1722", th.RED, "#5A2230"),
    "ghost": ("transparent", th.SURFACE_HOVER, th.TEXT_SOFT, None),
}


def eyebrow(parent, text, color=None, **kw):
    """Small uppercase section caption."""
    return ctk.CTkLabel(parent, text=text.upper(), font=T.font(11, True),
                        text_color=color or th.MUTED, **kw)


def hline(parent, pady=0, padx=0):
    return ctk.CTkFrame(parent, height=1, fg_color=th.BORDER, corner_radius=0)


class Card(ctk.CTkFrame):
    """Surface panel with optional icon + title header. Put content in `.body`."""

    def __init__(self, parent, title=None, icon=None, accent=None, subtitle=None, pad=16, **kw):
        super().__init__(parent, fg_color=th.SURFACE, corner_radius=12,
                         border_width=1, border_color=th.BORDER, **kw)
        self.grid_columnconfigure(0, weight=1)
        self.pad = pad
        self.header = None
        self.header_right = None
        self.subtitle_label = None
        self.title_label = None
        top = 0
        if title:
            self.header = ctk.CTkFrame(self, fg_color="transparent")
            self.header.grid(row=0, column=0, sticky="ew", padx=pad, pady=(pad - 2, 4))
            if icon:
                Icon(self.header, icon, 16, accent or th.EMERALD, bg=th.SURFACE).pack(side="left", padx=(0, 8))
            self.title_label = ctk.CTkLabel(self.header, text=title, font=T.font(13, True), text_color=th.TEXT)
            self.title_label.pack(side="left")
            if subtitle:
                self.subtitle_label = ctk.CTkLabel(self.header, text=subtitle, font=T.font(11), text_color=th.FAINT)
                self.subtitle_label.pack(side="left", padx=(10, 0))
            self.header_right = ctk.CTkFrame(self.header, fg_color="transparent", width=1, height=1)
            self.header_right.pack(side="right")
            top = 1
        self.body = ctk.CTkFrame(self, fg_color="transparent")
        self.body.grid(row=top, column=0, sticky="nsew", padx=pad, pady=(4 if title else pad, pad))
        self.grid_rowconfigure(top, weight=1)


class Chip(ctk.CTkLabel):
    """Rounded status pill: kinds ok / info / warn / crit / neutral."""

    def __init__(self, parent, text="", kind="neutral", dot=True, **kw):
        fg, bg = th.KIND_COLORS[kind]
        self._dot = dot
        super().__init__(parent, text=("●  " if dot else "") + text, text_color=fg, fg_color=bg,
                         corner_radius=8, font=T.font(11, True), padx=10, pady=3, **kw)

    def set(self, text, kind="neutral"):
        fg, bg = th.KIND_COLORS[kind]
        self.configure(text=("●  " if self._dot else "") + text, text_color=fg, fg_color=bg)


class Button(ctk.CTkFrame):
    """Flat button with optional vector icon. kinds: primary/secondary/danger/ghost."""

    def __init__(self, parent, text, command=None, kind="secondary", icon=None,
                 height=38, size=13, parent_bg=th.BG, **kw):
        fill, hover, tc, border = BUTTON_STYLES[kind]
        super().__init__(parent, fg_color=fill, corner_radius=9,
                         border_width=1 if border else 0, border_color=border or th.SURFACE_2, **kw)
        self._fill, self._hover, self._tc = fill, hover, tc
        self._command, self._disabled = command, False
        pad_y = max(2, (height - 20) // 2)
        self._inner = ctk.CTkFrame(self, fg_color="transparent")
        self._inner.pack(padx=14, pady=pad_y)
        self._icon = None
        if icon:
            self._icon = Icon(self._inner, icon, 15, tc, bg=fill if fill != "transparent" else parent_bg)
            self._icon.pack(side="left", padx=(0, 7))
        self._label = ctk.CTkLabel(self._inner, text=text, text_color=tc, font=T.font(size, True))
        self._label.pack(side="left")
        for w in (self, self._inner, self._label) + ((self._icon,) if self._icon else ()):
            w.bind("<Button-1>", self._on_click)
            w.bind("<Enter>", self._on_enter)
            w.bind("<Leave>", self._on_leave)
        self._parent_bg = parent_bg

    def _paint(self, color):
        self.configure(fg_color=color)
        if self._icon is not None:
            self._icon.set_bg(color if color != "transparent" else self._parent_bg)

    def _on_enter(self, _e=None):
        if not self._disabled:
            self._paint(self._hover)

    def _on_leave(self, _e=None):
        self._paint(self._fill)

    def _on_click(self, _e=None):
        if not self._disabled and self._command:
            self._command()

    def set_text(self, text):
        self._label.configure(text=text)

    def set_disabled(self, disabled):
        self._disabled = disabled
        color = th.FAINT if disabled else self._tc
        self._label.configure(text_color=color)
        if self._icon is not None:
            self._icon.set_color(color)

    def invoke(self):
        self._on_click()


class IconButton(ctk.CTkFrame):
    """Square icon-only button (e.g. show/hide password)."""

    def __init__(self, parent, icon, command=None, size=40, parent_bg=th.BG, color=th.MUTED, **kw):
        super().__init__(parent, fg_color=th.SURFACE_2, corner_radius=9, border_width=1,
                         border_color=th.BORDER_STRONG, width=size, height=size, **kw)
        self.pack_propagate(False)
        self._command = command
        self._icon = Icon(self, icon, 17, color, bg=th.SURFACE_2)
        self._icon.place(relx=0.5, rely=0.5, anchor="center")
        for w in (self, self._icon):
            w.bind("<Button-1>", lambda e: self._command and self._command())
            w.bind("<Enter>", lambda e: self._paint(th.SURFACE_HOVER))
            w.bind("<Leave>", lambda e: self._paint(th.SURFACE_2))

    def _paint(self, c):
        self.configure(fg_color=c)
        self._icon.set_bg(c)

    def set_icon(self, name):
        self._icon.set_name(name)

    def invoke(self):
        if self._command:
            self._command()


def make_entry(parent, textvariable=None, placeholder="", show=None, mono=False, height=40):
    return ctk.CTkEntry(parent, textvariable=textvariable, placeholder_text=placeholder, show=show,
                        fg_color=th.INPUT_BG, border_color=th.BORDER_STRONG, border_width=1,
                        text_color=th.TEXT, placeholder_text_color=th.FAINT, height=height,
                        corner_radius=9, font=T.font(14, mono=mono))


class SecretEntry(ctk.CTkFrame):
    """Masked entry with a show/hide eye button."""

    def __init__(self, parent, placeholder="", textvariable=None, parent_bg=th.SURFACE, height=40):
        super().__init__(parent, fg_color="transparent")
        self.grid_columnconfigure(0, weight=1)
        self.entry = make_entry(self, textvariable=textvariable, placeholder=placeholder, show="•", height=height)
        self.entry.grid(row=0, column=0, sticky="ew")
        self._shown = False
        self.toggle = IconButton(self, "eye", self._toggle, size=height, parent_bg=parent_bg)
        self.toggle.grid(row=0, column=1, padx=(8, 0))

    def _toggle(self):
        self._shown = not self._shown
        self.entry.configure(show="" if self._shown else "•")
        self.toggle.set_icon("eye_off" if self._shown else "eye")

    def get(self):
        return self.entry.get()

    def clear(self):
        self.entry.delete(0, "end")

    def bind_return(self, fn):
        self.entry.bind("<Return>", lambda e: fn())


def make_option(parent, values, variable, command=None, width=None):
    kw = {"width": width} if width else {}
    return ctk.CTkOptionMenu(parent, values=values, variable=variable, command=command,
                             fg_color=th.SURFACE_2, button_color=th.EMERALD_DARK,
                             button_hover_color=th.EMERALD_DIM, dropdown_fg_color=th.SURFACE_2,
                             dropdown_hover_color=th.SURFACE_HOVER, dropdown_text_color=th.TEXT,
                             text_color=th.TEXT, font=T.font(14, True), dropdown_font=T.font(13),
                             height=40, corner_radius=9, anchor="w", **kw)


def make_segmented(parent, values, variable=None, command=None, height=40):
    return ctk.CTkSegmentedButton(parent, values=values, variable=variable, command=command,
                                  fg_color=th.SURFACE_2, selected_color=th.EMERALD_DARK,
                                  selected_hover_color=th.EMERALD_DIM, unselected_color=th.SURFACE_2,
                                  unselected_hover_color=th.SURFACE_HOVER, text_color=th.TEXT,
                                  font=T.font(13, True), height=height, corner_radius=9,
                                  border_width=2)


class TextPanel(Card):
    """Card containing a monospace text area with a live character counter."""

    def __init__(self, parent, title, accent=th.EMERALD, icon=None, readonly=False, height=150):
        super().__init__(parent, title, icon, accent)
        self.readonly = readonly
        self.counter = ctk.CTkLabel(self.header_right, text="0 chars", font=T.font(11), text_color=th.FAINT)
        self.counter.pack(side="right")
        self.box = ctk.CTkTextbox(self.body, fg_color=th.INPUT_BG, border_width=1,
                                  border_color=th.BORDER_STRONG, corner_radius=9, wrap="word",
                                  font=T.font(14, mono=True), text_color=th.TEXT, height=height,
                                  scrollbar_button_color=th.BORDER_STRONG,
                                  scrollbar_button_hover_color=th.FAINT)
        self.box.pack(fill="both", expand=True)
        try:
            self.box._textbox.configure(padx=12, pady=10, insertbackground=th.EMERALD,
                                        selectbackground=th.EMERALD_DARK)
        except Exception:
            pass
        if readonly:
            self.box.configure(state="disabled")
        self.box.bind("<KeyRelease>", lambda e: self._count())

    def _count(self):
        self.counter.configure(text=f"{len(self.get())} chars")

    def get(self):
        return self.box.get("1.0", "end-1c")

    def set(self, text):
        if self.readonly:
            self.box.configure(state="normal")
        self.box.delete("1.0", "end")
        self.box.insert("1.0", text)
        if self.readonly:
            self.box.configure(state="disabled")
        self._count()

    def clear(self):
        self.set("")

    def focus(self):
        self.box.focus_set()


class Banner(ctk.CTkFrame):
    """Inline message bar (error / warn / ok / info). Hidden until `show()`.

    The banner must be placed with grid(); it hides itself with grid_remove().
    """
    ICONS = {"crit": "alert", "warn": "alert", "ok": "check", "info": "info"}

    def __init__(self, parent):
        super().__init__(parent, corner_radius=9, border_width=1)
        self._icon = Icon(self, "alert", 16, th.RED, bg=th.RED_TINT)
        self._icon.pack(side="left", padx=(12, 8), pady=10)
        self._label = ctk.CTkLabel(self, text="", font=T.font(13), anchor="w", justify="left")
        self._label.pack(side="left", fill="x", expand=True, padx=(0, 12), pady=8)
        self.bind("<Configure>", lambda e: self._label.configure(wraplength=max(120, int(e.width / T.scale) - 60)))

    def show(self, kind, message):
        fg, bg = th.KIND_COLORS[kind]
        self.configure(fg_color=bg, border_color=fg)
        self._icon.set_bg(bg)
        self._icon.set_name(self.ICONS.get(kind, "info"))
        self._icon.set_color(fg)
        self._label.configure(text=message, text_color=fg)
        self.grid()

    def hide(self):
        self.grid_remove()


class Dot(tk.Canvas):
    """Small status dot."""

    def __init__(self, parent, color=th.EMERALD, bg=th.SURFACE, size=9):
        px = T.px(size)
        super().__init__(parent, width=px, height=px, bg=bg, highlightthickness=0, bd=0)
        self._id = self.create_oval(1, 1, px - 1, px - 1, fill=color, outline=color)

    def set(self, color):
        self.itemconfigure(self._id, fill=color, outline=color)
