"""Main window: sidebar navigation, header, status bar and page switching."""
import os
import tkinter as tk

import customtkinter as ctk

import database as db
from ui import theme as th
from ui.icons import Icon
from ui.services import AsyncRunner, RsaKeys
from ui.widgets import Chip, Dot

T = th.T

NAV = [  # key, label, icon
    ("overview", "Overview", "dashboard"),
    ("studio", "Encryption Studio", "lock"),
    ("hashing", "Hashing Lab", "hash"),
    ("analyzer", "AI Password Analyzer", "cpu"),
    ("history", "Operation History", "clock"),
]


class NavItem(ctk.CTkFrame):
    def __init__(self, parent, label, icon, command):
        super().__init__(parent, fg_color="transparent", corner_radius=10, height=T.px(42))
        self.pack_propagate(False)
        self.command, self.active = command, False
        self.icon = Icon(self, icon, 18, th.MUTED, bg=th.SIDEBAR)
        self.icon.pack(side="left", padx=(14, 11))
        self.text = ctk.CTkLabel(self, text=label, font=T.font(14), text_color=th.TEXT_SOFT, anchor="w")
        self.text.pack(side="left", fill="x", expand=True)
        for w in (self, self.icon, self.text):
            w.bind("<Button-1>", lambda e: self.command())
            w.bind("<Enter>", lambda e: self._hover(True))
            w.bind("<Leave>", lambda e: self._hover(False))

    def _paint(self, bg):
        self.configure(fg_color=bg)
        self.icon.set_bg(bg if bg != "transparent" else th.SIDEBAR)

    def _hover(self, on):
        if not self.active:
            self._paint(th.SURFACE_2 if on else "transparent")

    def set_active(self, active):
        self.active = active
        self._paint(th.EMERALD_TINT if active else "transparent")
        self.icon.set_color(th.EMERALD if active else th.MUTED)
        self.text.configure(text_color=th.EMERALD if active else th.TEXT_SOFT, font=T.font(14, active))


class CryptooApp(ctk.CTk):
    def __init__(self):
        T.scale = T.detect_scale()
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("green")
        ctk.set_widget_scaling(T.scale)
        ctk.set_window_scaling(T.scale)
        super().__init__()
        T.init(self)
        self.title("CRYPTOO // Security Operations")
        self.configure(fg_color=th.BG)
        self._set_geometry()
        self.minsize(1100, 700)

        db.init_db()
        self.runner = AsyncRunner(self)
        self.rsa_keys = RsaKeys()
        self._closing = False
        self.status_var = tk.StringVar(value="Ready · local database connected")
        self.pages = {}
        self.nav_items = {}
        self.current = None

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._build_sidebar()
        self._build_main()
        self.protocol("WM_DELETE_WINDOW", self.close)
        for i, (key, _l, _i) in enumerate(NAV, start=1):
            self.bind(f"<Control-Key-{i}>", lambda e, k=key: self.show(k))
        self.show("overview")

    # ── window ───────────────────────────────────────────────────────────────
    def _set_geometry(self):
        s = T.scale
        w = min(1760, int(self.winfo_screenwidth() / s) - 40)
        h = min(1000, int(self.winfo_screenheight() / s) - 90)
        self.geometry(f"{max(w, 1100)}x{max(h, 700)}")

    def close(self):
        if self._closing:
            return
        self._closing = True
        self.status_var.set("Finishing active work before exit…")
        self.runner.shutdown(self._finish_close)
        try:
            self.withdraw()
        except tk.TclError:
            self._finish_close()

    def _finish_close(self):
        if not self._closing:
            return
        self.rsa_keys.clear()
        self.destroy()

    # ── sidebar ──────────────────────────────────────────────────────────────
    def _build_sidebar(self):
        side = ctk.CTkFrame(self, width=T.px(250), corner_radius=0, fg_color=th.SIDEBAR)
        side.grid(row=0, column=0, sticky="nsew")
        side.pack_propagate(False)
        side.grid_propagate(False)
        ctk.CTkFrame(side, width=1, corner_radius=0, fg_color=th.BORDER).pack(side="right", fill="y")

        brand = ctk.CTkFrame(side, fg_color="transparent")
        brand.pack(fill="x", padx=20, pady=(24, 26))
        badge = ctk.CTkFrame(brand, width=44, height=44, corner_radius=12, fg_color=th.EMERALD_TINT,
                             border_width=1, border_color=th.EMERALD_DARK)
        badge.pack(side="left", padx=(0, 12))
        badge.pack_propagate(False)
        Icon(badge, "logo", 24, th.EMERALD, bg=th.EMERALD_TINT, width=1.7).place(relx=.5, rely=.5, anchor="center")
        tb = ctk.CTkFrame(brand, fg_color="transparent")
        tb.pack(side="left")
        ctk.CTkLabel(tb, text="CRYPTOO", font=T.font(19, True), text_color=th.TEXT).pack(anchor="w")
        ctk.CTkLabel(tb, text="Security Operations", font=T.font(12), text_color=th.EMERALD).pack(anchor="w")

        ctk.CTkLabel(side, text="NAVIGATION", font=T.font(11, True), text_color=th.FAINT).pack(anchor="w", padx=24, pady=(0, 8))
        for key, label, icon in NAV:
            item = NavItem(side, label, icon, lambda k=key: self.show(k))
            item.pack(fill="x", padx=14, pady=2)
            self.nav_items[key] = item

        foot = ctk.CTkFrame(side, fg_color=th.SURFACE, corner_radius=12, border_width=1, border_color=th.BORDER)
        foot.pack(side="bottom", fill="x", padx=14, pady=16)
        row = ctk.CTkFrame(foot, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=(12, 2))
        Dot(row, th.EMERALD, bg=th.SURFACE).pack(side="left", padx=(0, 8))
        ctk.CTkLabel(row, text="Local · Offline", font=T.font(13, True), text_color=th.TEXT).pack(side="left")
        ctk.CTkLabel(foot, text="All processing stays on this machine.\nNo network access is used.",
                     font=T.font(11), text_color=th.MUTED, justify="left", anchor="w").pack(fill="x", padx=14, pady=(0, 12))
        ctk.CTkLabel(side, text="Ctrl+1…5 switch sections", font=T.font(11), text_color=th.FAINT).pack(side="bottom", pady=(0, 2))

    # ── main area ────────────────────────────────────────────────────────────
    def _build_main(self):
        main = ctk.CTkFrame(self, fg_color=th.BG, corner_radius=0)
        main.grid(row=0, column=1, sticky="nsew")
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(1, weight=1)

        head = ctk.CTkFrame(main, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=28, pady=(22, 14))
        left = ctk.CTkFrame(head, fg_color="transparent")
        left.pack(side="left")
        self.title_label = ctk.CTkLabel(left, text="", font=T.font(26, True), text_color=th.TEXT)
        self.title_label.pack(anchor="w")
        self.subtitle_label = ctk.CTkLabel(left, text="", font=T.font(13), text_color=th.MUTED)
        self.subtitle_label.pack(anchor="w", pady=(2, 0))
        self.count_chip = Chip(head, "0 operations logged", "neutral")
        self.count_chip.pack(side="right", pady=(8, 0))

        self.container = ctk.CTkFrame(main, fg_color=th.BG, corner_radius=0)
        self.container.grid(row=1, column=0, sticky="nsew", padx=28, pady=(0, 6))
        self.container.grid_columnconfigure(0, weight=1)
        self.container.grid_rowconfigure(0, weight=1)

        from ui.pages.overview import OverviewPage
        from ui.pages.studio import StudioPage
        from ui.pages.hashing import HashingPage
        from ui.pages.analyzer import AnalyzerPage
        from ui.pages.history import HistoryPage
        for cls in (OverviewPage, StudioPage, HashingPage, AnalyzerPage, HistoryPage):
            page = cls(self, self.container)
            page.grid(row=0, column=0, sticky="nsew")
            self.pages[cls.key] = page

        bar = ctk.CTkFrame(main, fg_color=th.SIDEBAR, corner_radius=0, height=T.px(30))
        bar.grid(row=2, column=0, sticky="ew")
        bar.pack_propagate(False)
        self.status_dot = Dot(bar, th.EMERALD, bg=th.SIDEBAR, size=8)
        self.status_dot.pack(side="left", padx=(28, 8))
        ctk.CTkLabel(bar, textvariable=self.status_var, font=T.font(12), text_color=th.MUTED).pack(side="left")

    # ── navigation / state ───────────────────────────────────────────────────
    def show(self, key):
        if self._closing:
            return
        page = self.pages[key]
        page.tkraise()
        self.current = key
        for k, item in self.nav_items.items():
            item.set_active(k == key)
        self.title_label.configure(text=page.title)
        self.subtitle_label.configure(text=page.subtitle)
        self.refresh_count()
        page.on_show()

    def notify(self, message, kind="ok"):
        self.status_var.set(message)
        self.status_dot.set({"ok": th.EMERALD, "warn": th.AMBER, "crit": th.RED, "info": th.TEAL}.get(kind, th.EMERALD))

    def refresh_count(self):
        try:
            n = db.count_operations()
            self.count_chip.set(f"{n} operation{'s' if n != 1 else ''} logged", "neutral")
        except Exception:
            self.count_chip.set("history unavailable", "warn")
