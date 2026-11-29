"""Operation History: search, filter and inspect every recorded operation."""
import tkinter as tk
from tkinter import ttk

import customtkinter as ctk

import database as db
from ui import dialogs, services, theme as th
from ui.pages.base import Page
from ui.widgets import Button, Card, Chip, TextPanel, make_entry, make_option

T = th.T
ALL_ALGO = "All algorithms"
ALL_OP = "All operations"
OPS = [ALL_OP, "Encrypt", "Decrypt", "Hash", "Verify"]
OP_COLORS = {"Encrypt": th.EMERALD, "Decrypt": th.TEAL, "Hash": th.AMBER, "Verify": "#B58CFF"}
LIMIT = 300


class HistoryPage(Page):
    key = "history"
    title = "Operation History"
    subtitle = "Search, filter and review every recorded operation"

    def __init__(self, app, parent):
        super().__init__(app, parent)
        self.algo_var = tk.StringVar(value=ALL_ALGO)
        self.op_var = tk.StringVar(value=ALL_OP)
        self.rows = {}
        self._job = None
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self._build_toolbar()
        self._build_table()
        self._build_detail()

    def _build_toolbar(self):
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        bar.grid_columnconfigure(0, weight=1)
        self.search = make_entry(bar, placeholder="Search algorithm, input or output…")
        self.search.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.search.bind("<KeyRelease>", lambda e: self._debounce())
        self.algo_menu = make_option(bar, [ALL_ALGO], self.algo_var, lambda _v: self.refresh(), width=T.px(190))
        self.algo_menu.grid(row=0, column=1, padx=(0, 8))
        make_option(bar, OPS, self.op_var, lambda _v: self.refresh(), width=T.px(170)).grid(row=0, column=2, padx=(0, 8))
        Button(bar, "Refresh", self.refresh, icon="refresh", height=40).grid(row=0, column=3, padx=(0, 8))
        Button(bar, "Clear history", self._clear_history, kind="danger", icon="trash", height=40).grid(row=0, column=4)

    def _build_table(self):
        card = Card(self, "Recorded operations", "clock", pad=14)
        card.grid(row=1, column=0, sticky="nsew", pady=(0, 12))
        self.count_label = ctk.CTkLabel(card.header_right, text="", font=T.font(12), text_color=th.MUTED)
        self.count_label.pack(side="right")
        body = card.body
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(0, weight=1)

        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Cryptoo.Treeview", background=th.SURFACE, fieldbackground=th.SURFACE,
                        foreground=th.TEXT_SOFT, bordercolor=th.SURFACE, lightcolor=th.SURFACE,
                        darkcolor=th.SURFACE, borderwidth=0, rowheight=T.px(32), font=T.tkfont(13))
        style.configure("Cryptoo.Treeview.Heading", background=th.SURFACE_2, foreground=th.MUTED, relief="flat",
                        borderwidth=0, font=T.tkfont(12, True), padding=(8, 7))
        style.map("Cryptoo.Treeview", background=[("selected", th.EMERALD_DARK)], foreground=[("selected", th.TEXT)])
        style.map("Cryptoo.Treeview.Heading", background=[("active", th.SURFACE_HOVER)])
        style.layout("Cryptoo.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])

        cols = ("time", "algorithm", "operation", "ms", "input", "output")
        self.tree = ttk.Treeview(body, columns=cols, show="headings", style="Cryptoo.Treeview", selectmode="browse")
        heads = {"time": ("Time", 150, False), "algorithm": ("Algorithm", 150, False),
                 "operation": ("Operation", 90, False), "ms": ("Exec (ms)", 90, False),
                 "input": ("Input preview", 280, True), "output": ("Output preview", 280, True)}
        for c in cols:
            label, width, stretch = heads[c]
            self.tree.heading(c, text=label, anchor="w")
            self.tree.column(c, width=T.px(width), minwidth=T.px(60), stretch=stretch, anchor="w")
        for op, color in OP_COLORS.items():
            self.tree.tag_configure(op, foreground=color)
        self.tree.tag_configure("odd", background=th.SURFACE_2)
        self.tree.grid(row=0, column=0, sticky="nsew")
        sb = ctk.CTkScrollbar(body, command=self.tree.yview, button_color=th.BORDER_STRONG,
                              button_hover_color=th.FAINT, fg_color=th.SURFACE)
        sb.grid(row=0, column=1, sticky="ns", padx=(6, 0))
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.empty = ctk.CTkLabel(body, text="", font=T.font(13), text_color=th.FAINT, fg_color=th.SURFACE)

    def _build_detail(self):
        card = Card(self, "Selected operation", "file", pad=14)
        card.grid(row=2, column=0, sticky="ew")
        self.meta = ctk.CTkLabel(card.header_right, text="Select a row to see the full input and output",
                                 font=T.font(12), text_color=th.MUTED)
        self.meta.pack(side="right")
        card.body.grid_columnconfigure((0, 1), weight=1, uniform="d")
        self.d_in = TextPanel(card.body, "Input", th.EMERALD, readonly=True, height=70)
        self.d_in.grid(row=0, column=0, sticky="ew", padx=(0, 5))
        self.d_out = TextPanel(card.body, "Output", th.TEAL, readonly=True, height=70)
        self.d_out.grid(row=0, column=1, sticky="ew", padx=(5, 0))

    # ── data ─────────────────────────────────────────────────────────────────
    def _debounce(self):
        if self._job:
            try:
                self.after_cancel(self._job)
            except Exception:
                pass
        self._job = self.after(250, self.refresh)

    @staticmethod
    def _preview(text, n=90):
        s = " ".join(str(text).split())
        return s if len(s) <= n else s[:n - 1] + "…"

    def refresh(self):
        self._job = None
        try:
            names = [ALL_ALGO] + db.distinct_algorithms()
            self.algo_menu.configure(values=names)
            if self.algo_var.get() not in names:
                self.algo_var.set(ALL_ALGO)
            algo = None if self.algo_var.get() == ALL_ALGO else self.algo_var.get()
            op = None if self.op_var.get() == ALL_OP else self.op_var.get()
            rows = db.search_history(self.search.get().strip(), algo, op, LIMIT)
            total = db.count_operations()
        except Exception as exc:
            self.app.notify(f"Could not read history: {exc}", "crit")
            return
        self.tree.delete(*self.tree.get_children())
        self.rows = {}
        for i, (rid, a, o, inp, out, stamp, ms) in enumerate(rows):
            iid = str(rid)
            self.rows[iid] = (a, o, inp, out, stamp, ms)
            tags = (o,) + (("odd",) if i % 2 else ())
            self.tree.insert("", "end", iid=iid, tags=tags,
                             values=(stamp, a, o, f"{ms:.3f}", self._preview(inp), self._preview(out)))
        shown = len(rows)
        self.count_label.configure(text=f"Showing {shown} of {total}" + (f"  (latest {LIMIT})" if shown == LIMIT else ""))
        if shown == 0:
            self.empty.configure(text="No operations recorded yet.\nRun one in the Encryption Studio or Hashing Lab."
                                 if total == 0 else "No operations match your search or filters.")
            self.empty.place(relx=0.5, rely=0.5, anchor="center")
        else:
            self.empty.place_forget()
        self._show_detail(None)

    def _on_select(self, _e=None):
        sel = self.tree.selection()
        self._show_detail(sel[0] if sel else None)

    def _show_detail(self, iid):
        if iid is None or iid not in self.rows:
            self.d_in.clear()
            self.d_out.clear()
            self.meta.configure(text="Select a row to see the full input and output")
            return
        a, o, inp, out, stamp, ms = self.rows[iid]
        self.d_in.set(inp)
        self.d_out.set(out)
        self.meta.configure(text=f"{a} · {o} · {stamp} · {ms:.3f} ms")

    def _clear_history(self):
        total = db.count_operations()
        if total == 0:
            self.app.notify("History is already empty", "info")
            return
        if dialogs.confirm(self.app, "Clear history",
                           f"Permanently delete all {total} recorded operations? This cannot be undone.",
                           "Delete all"):
            db.clear_history()
            self.app.notify("History cleared", "warn")
            self.app.refresh_count()
            self.refresh()

    def on_show(self):
        self.refresh()
