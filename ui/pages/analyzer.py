"""AI Password Analyzer: runs the existing ML model locally; nothing is stored."""
import tkinter as tk

import customtkinter as ctk

from ui import services, theme as th
from ui.icons import Icon
from ui.pages.base import Page
from ui.widgets import Banner, Button, Card, Chip, SecretEntry, eyebrow

T = th.T

LEVEL_COLORS = {"Very Weak": th.RED, "Weak": "#F2774B", "Average": th.AMBER,
                "Strong": "#7DE36B", "Very Strong": th.EMERALD}

GUIDANCE = [
    "Prefer long passphrases (4+ random words) over short complex strings.",
    "Use a different password for every account; a password manager makes this practical.",
    "Turn on two-factor authentication wherever it is offered.",
    "Never reuse a password that has appeared in a breach, however strong it looks.",
]


class AnalyzerPage(Page):
    key = "analyzer"
    title = "AI Password Analyzer"
    subtitle = "Machine-learning strength estimate — runs locally, nothing is stored"

    def __init__(self, app, parent):
        super().__init__(app, parent)
        self._busy = False
        self._display_epoch = 0
        self.grid_columnconfigure(0, weight=3, uniform="a")
        self.grid_columnconfigure(1, weight=2, uniform="a")
        self.grid_rowconfigure(0, weight=1)
        self._build_left()
        self._build_right()

    def _build_left(self):
        card = Card(self, "Analyze a password", "cpu", th.EMERALD)
        card.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        b = card.body
        b.grid_columnconfigure(0, weight=1)
        eyebrow(b, "Password").grid(row=0, column=0, sticky="w", pady=(0, 5))
        self.entry = SecretEntry(b, "Type or paste a password to analyze", height=46)
        self.entry.grid(row=1, column=0, sticky="ew")
        self.entry.bind_return(self._analyze)
        self.entry.entry.bind("<KeyRelease>", lambda e: self._update_checks())
        act = ctk.CTkFrame(b, fg_color="transparent")
        act.grid(row=2, column=0, sticky="ew", pady=(12, 0))
        self.run_btn = Button(act, "Analyze password", self._analyze, kind="primary", icon="cpu", height=42, parent_bg=th.SURFACE)
        self.run_btn.pack(side="left", padx=(0, 8))
        Button(act, "Clear", self._clear, kind="danger", icon="x", height=42, parent_bg=th.SURFACE).pack(side="left", padx=(0, 12))
        Chip(act, "Analyzed locally · never saved", "ok").pack(side="left")
        self.banner = Banner(b)
        self.banner.grid(row=3, column=0, sticky="ew", pady=(12, 0))
        self.banner.hide()

        res = ctk.CTkFrame(b, fg_color=th.SURFACE_2, corner_radius=12)
        res.grid(row=4, column=0, sticky="ew", pady=(16, 0))
        res.grid_columnconfigure(0, weight=1)
        eyebrow(res, "Model estimate").grid(row=0, column=0, sticky="w", padx=18, pady=(16, 0))
        self.level = ctk.CTkLabel(res, text="No analysis yet", font=T.font(30, True), text_color=th.FAINT, anchor="w")
        self.level.grid(row=1, column=0, sticky="w", padx=18, pady=(2, 10))
        meter = ctk.CTkFrame(res, fg_color="transparent")
        meter.grid(row=2, column=0, sticky="ew", padx=18)
        meter.grid_columnconfigure(tuple(range(5)), weight=1, uniform="seg")
        self.segments = []
        for i, name in enumerate(services.LEVELS):
            seg = ctk.CTkFrame(meter, height=T.px(10), corner_radius=5, fg_color=th.BORDER_STRONG)
            seg.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 3, 0 if i == 4 else 3))
            ctk.CTkLabel(meter, text=name, font=T.font(10), text_color=th.FAINT).grid(row=1, column=i, pady=(4, 0))
            self.segments.append(seg)
        eyebrow(res, "Model confidence").grid(row=3, column=0, sticky="w", padx=18, pady=(18, 4))
        conf = ctk.CTkFrame(res, fg_color="transparent")
        conf.grid(row=4, column=0, sticky="ew", padx=18)
        conf.grid_columnconfigure(0, weight=1)
        self.conf_bar = ctk.CTkProgressBar(conf, height=T.px(8), corner_radius=4, fg_color=th.BORDER_STRONG,
                                           progress_color=th.TEAL)
        self.conf_bar.set(0)
        self.conf_bar.grid(row=0, column=0, sticky="ew")
        self.conf_text = ctk.CTkLabel(conf, text="—", font=T.font(14, True), text_color=th.TEXT, width=T.px(70), anchor="e")
        self.conf_text.grid(row=0, column=1, padx=(10, 0))
        ctk.CTkLabel(res, text="Confidence is how sure the classifier is about its label. It is not a guarantee "
                               "that the password is safe, and a 100% reading does not mean unbreakable.",
                     font=T.font(12), text_color=th.MUTED, anchor="w", justify="left", wraplength=560).grid(
            row=5, column=0, sticky="w", padx=18, pady=(10, 16))
        res.bind("<Configure>", lambda e: self._wrap_note(res, e.width))

    def _wrap_note(self, res, width):
        for w in res.winfo_children():
            if isinstance(w, ctk.CTkLabel) and "Confidence is how sure" in str(w.cget("text")):
                w.configure(wraplength=max(200, int(width / T.scale) - 40))

    def _build_right(self):
        col = ctk.CTkFrame(self, fg_color="transparent")
        col.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        col.grid_columnconfigure(0, weight=1)

        chk = Card(col, "Local checks", "check", th.TEAL, subtitle="live · computed in this window")
        chk.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        self.check_rows = []
        for i in range(5):
            row = ctk.CTkFrame(chk.body, fg_color="transparent")
            row.pack(fill="x", pady=4)
            icon = Icon(row, "x", 16, th.FAINT, bg=th.SURFACE)
            icon.pack(side="left", padx=(0, 10))
            lab = ctk.CTkLabel(row, text="", font=T.font(13), text_color=th.MUTED, anchor="w")
            lab.pack(side="left")
            self.check_rows.append((icon, lab))
        self._update_checks()

        tips = Card(col, "Password guidance", "shield", th.EMERALD)
        tips.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        for t in GUIDANCE:
            ctk.CTkLabel(tips.body, text="•  " + t, font=T.font(12), text_color=th.TEXT_SOFT, anchor="w",
                         justify="left", wraplength=400).pack(fill="x", pady=3)

        about = Card(col, "About the model", "info", th.AMBER)
        about.grid(row=2, column=0, sticky="ew")
        ctk.CTkLabel(about.body, text="A random-forest classifier trained on password datasets. It only sees "
                                      "character statistics — length, upper/lower case, digits, symbols, distinct "
                                      "characters — so it cannot recognise common words, patterns or leaked passwords.",
                     font=T.font(12), text_color=th.MUTED, anchor="w", justify="left", wraplength=400).pack(fill="x")

    # ── behaviour ────────────────────────────────────────────────────────────
    def _update_checks(self):
        pw = self.entry.get()
        checks = services.password_checks(pw) if pw else [(label, None) for label, _ in services.password_checks("")]
        for (icon, lab), (label, ok) in zip(self.check_rows, checks):
            lab.configure(text=label, text_color=th.TEXT if ok else th.MUTED)
            if ok is None:
                icon.set_name("x"); icon.set_color(th.FAINT)
            elif ok:
                icon.set_name("check"); icon.set_color(th.EMERALD)
            else:
                icon.set_name("x"); icon.set_color(th.RED)

    def _set_busy(self, busy):
        self._busy = busy
        self.run_btn.set_text("Analyzing…" if busy else "Analyze password")
        self.run_btn.set_disabled(busy)
        self.entry.entry.configure(state="disabled" if busy else "normal")

    def _analyze(self):
        if self._busy or self.app._closing:
            return
        self.banner.hide()
        pw = self.entry.get()
        if not pw:
            self.banner.show("warn", "Enter a password first.")
            return
        self._set_busy(True)
        epoch = self._display_epoch
        accepted = self.app.runner.run(
            lambda: services.analyze_password(pw),
            lambda result: self._done(epoch, result),
            lambda exc: self._fail(epoch, exc),
        )
        if accepted is None:
            self._set_busy(False)

    def _done(self, epoch, result):
        self._set_busy(False)
        if epoch != self._display_epoch or self.app._closing:
            return
        level, conf = result["level"], float(result["confidence"])
        color = LEVEL_COLORS.get(level, th.TEXT)
        self.level.configure(text=level, text_color=color)
        idx = services.LEVELS.index(level) if level in services.LEVELS else -1
        for i, seg in enumerate(self.segments):
            seg.configure(fg_color=color if i <= idx else th.BORDER_STRONG)
        self.conf_bar.set(max(0.0, min(1.0, conf / 100.0)))
        self.conf_text.configure(text=f"{conf:.1f}%")
        self.app.notify("AI password analysis completed")

    def _fail(self, epoch, exc):
        self._set_busy(False)
        if epoch != self._display_epoch or self.app._closing:
            return
        msg = str(exc) if isinstance(exc, ValueError) else f"Analysis failed: {exc}"
        self.banner.show("crit", msg)
        self.app.notify("Password analysis failed", "crit")

    def _clear(self):
        self._display_epoch += 1
        was_busy = self._busy
        if was_busy:
            self.entry.entry.configure(state="normal")
        self.entry.clear()
        if was_busy:
            self.entry.entry.configure(state="disabled")
        self.banner.hide()
        self.level.configure(text="No analysis yet", text_color=th.FAINT)
        for seg in self.segments:
            seg.configure(fg_color=th.BORDER_STRONG)
        self.conf_bar.set(0)
        self.conf_text.configure(text="—")
        self._update_checks()
        self.app.notify("Analyzer cleared")

    def on_show(self):
        self.entry.entry.focus_set()
