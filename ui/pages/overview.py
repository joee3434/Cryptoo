"""Overview dashboard: KPIs, activity, health and recent operations (real data only)."""
import customtkinter as ctk

from ui import services, theme as th
from ui.charts import BarChart, HBarList, RidgePlot, RingGauge, SparkBars
from ui.icons import Icon
from ui.pages.base import Page
from ui.widgets import Button, Card, Chip, Dot, eyebrow

T = th.T


class OverviewPage(Page):
    key = "overview"
    title = "Overview"
    subtitle = "Live cryptographic activity, module health and recent operations"

    def __init__(self, app, parent):
        super().__init__(app, parent)
        self._gen = 0
        self._compact = False
        self._cmp_job = None
        self.grid_columnconfigure(0, weight=3, uniform="col")
        self.grid_columnconfigure(1, weight=6, uniform="col")
        self.grid_columnconfigure(2, weight=3, uniform="col")
        self.grid_rowconfigure(1, weight=1)
        self._build_kpis()
        self._build_left()
        self._build_center()
        self._build_right()
        self.bind("<Configure>", self._on_resize)

    def _on_resize(self, _e=None):
        compact = (self.winfo_height() / T.scale) < 700
        if compact != self._compact:
            self._compact = compact
            if compact:
                self.quick.grid_remove()
            else:
                self.quick.grid()
            self._render_modules()

    # ── layout ───────────────────────────────────────────────────────────────
    def _kpi(self, parent, col, icon, caption, tint, color):
        card = Card(parent, pad=14)
        card.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 6, 6 if col < 3 else 0))
        b = card.body
        b.grid_columnconfigure(1, weight=1)
        chip = ctk.CTkFrame(b, width=T.px(46), height=T.px(46), corner_radius=11, fg_color=tint)
        chip.grid(row=0, column=0, rowspan=2, padx=(0, 14))
        chip.grid_propagate(False)
        Icon(chip, icon, 22, color, bg=tint).place(relx=.5, rely=.5, anchor="center")
        value = ctk.CTkLabel(b, text="—", font=T.font(28, True), text_color=th.TEXT, anchor="w")
        value.grid(row=0, column=1, sticky="w")
        cap = ctk.CTkLabel(b, text=caption, font=T.font(11, True), text_color=th.MUTED, anchor="w")
        cap.grid(row=1, column=1, sticky="w")
        return value, cap

    def _build_kpis(self):
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 12))
        for i in range(4):
            row.grid_columnconfigure(i, weight=1, uniform="kpi")
        self.k_total, self.k_total_c = self._kpi(row, 0, "database", "TOTAL OPERATIONS", th.EMERALD_TINT, th.EMERALD)
        self.k_week, self.k_week_c = self._kpi(row, 1, "pulse", "LAST 7 DAYS", th.TEAL_TINT, th.TEAL)
        self.k_avg, self.k_avg_c = self._kpi(row, 2, "bolt", "AVG EXECUTION TIME", th.AMBER_TINT, th.AMBER)
        self.k_top, self.k_top_c = self._kpi(row, 3, "shield", "MOST USED ALGORITHM", th.EMERALD_TINT, th.EMERALD)

    def _build_left(self):
        col = ctk.CTkFrame(self, fg_color="transparent")
        col.grid(row=1, column=0, sticky="nsew", padx=(0, 6))
        col.grid_columnconfigure(0, weight=1)
        col.grid_rowconfigure(1, weight=1)

        health = Card(col, "System Health", "pulse")
        health.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        health.body.grid_columnconfigure((0, 1), weight=1, uniform="ring")
        self.ring_mod = RingGauge(health.body, 100)
        self.ring_mod.grid(row=0, column=0)
        self.ring_alg = RingGauge(health.body, 100)
        self.ring_alg.grid(row=0, column=1)
        eyebrow(health.body, "Modules online").grid(row=1, column=0, pady=(8, 0))
        eyebrow(health.body, "Algorithms used").grid(row=1, column=1, pady=(8, 0))

        algos = Card(col, "Operations by Algorithm", "lock")
        algos.grid(row=1, column=0, sticky="nsew", pady=(0, 12))
        self.bars = HBarList(algos.body, 200)
        self.bars.pack(fill="both", expand=True)

        quick = Card(col, "Quick Actions", "bolt")
        quick.grid(row=2, column=0, sticky="ew")
        self.quick = quick
        for text, icon, target, kind in (("Open Encryption Studio", "lock", "studio", "primary"),
                                         ("Hash a text", "hash", "hashing", "secondary"),
                                         ("Analyze a password", "cpu", "analyzer", "secondary")):
            Button(quick.body, text, lambda t=target: self.app.show(t), kind=kind, icon=icon,
                   parent_bg=th.SURFACE).pack(fill="x", pady=3)

    def _build_center(self):
        col = ctk.CTkFrame(self, fg_color="transparent")
        col.grid(row=1, column=1, sticky="nsew", padx=6)
        col.grid_columnconfigure((0, 1), weight=1, uniform="mini")
        col.grid_rowconfigure(0, weight=3)
        col.grid_rowconfigure(1, weight=2)

        ridge = Card(col, "Cryptographic Activity", "pulse", subtitle="operations per day · last 30 days")
        ridge.grid(row=0, column=0, columnspan=2, sticky="nsew", pady=(0, 12))
        self.ridge = RidgePlot(ridge.body, 240)
        self.ridge.EMPTY = "No activity yet — run an operation in the Encryption Studio"
        self.ridge.pack(fill="both", expand=True)

        daily = Card(col, "Daily Operations", "clock", subtitle="last 14 days")
        daily.grid(row=1, column=0, sticky="nsew", padx=(0, 6))
        self.daily = BarChart(daily.body, 130)
        self.daily.EMPTY = "No operations in the last 14 days"
        self.daily.pack(fill="both", expand=True)

        spark = Card(col, "Execution Time", "bolt", subtitle="last 40 operations")
        spark.grid(row=1, column=1, sticky="nsew", padx=(6, 0))
        self.spark_card = spark
        self.spark = SparkBars(spark.body, 130)
        self.spark.EMPTY = "No timings recorded yet"
        self.spark.pack(fill="both", expand=True)

    def _build_right(self):
        col = ctk.CTkFrame(self, fg_color="transparent")
        col.grid(row=1, column=2, sticky="nsew", padx=(6, 0))
        col.grid_columnconfigure(0, weight=1)
        col.grid_rowconfigure(1, weight=1)

        mods = Card(col, "Module Status", "shield")
        mods.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        self.mod_body = mods.body
        self.mod_body.grid_columnconfigure(0, weight=1)

        act = Card(col, "Recent Activity", "clock")
        act.grid(row=1, column=0, sticky="nsew")
        self.feed = ctk.CTkFrame(act.body, fg_color="transparent")
        self.feed.pack(fill="both", expand=True)
        self.feed.pack_propagate(False)
        self._feed_rows = []
        self._feed_job = None
        self.feed.bind("<Configure>", self._on_feed_resize)

    # ── data ─────────────────────────────────────────────────────────────────
    def on_show(self):
        self._gen += 1
        gen = self._gen
        self.app.runner.run(services.overview_stats, lambda s: self._apply(gen, s),
                            lambda e: self.app.notify(f"Could not read history: {e}", "crit"))
        self._render_modules()

    def _render_modules(self):
        for w in self.mod_body.winfo_children():
            w.destroy()
        mods = services.module_status()
        online = sum(1 for m in mods if m["kind"] == "ok")
        self.ring_mod.set_data({"value": online, "max": len(mods), "text": f"{online}/{len(mods)}",
                                "color": th.EMERALD if online == len(mods) else th.AMBER})
        for i, m in enumerate(mods):
            fg, bg = th.KIND_COLORS[m["kind"]]
            row = ctk.CTkFrame(self.mod_body, fg_color=th.SURFACE_2, corner_radius=10)
            row.grid(row=i, column=0, sticky="ew", pady=3)
            row.grid_columnconfigure(1, weight=1)
            chip = ctk.CTkFrame(row, width=T.px(34), height=T.px(34), corner_radius=9, fg_color=bg)
            chip.grid(row=0, column=0, rowspan=2, padx=10, pady=8)
            chip.grid_propagate(False)
            Icon(chip, m["icon"], 17, fg, bg=bg).place(relx=.5, rely=.5, anchor="center")
            ctk.CTkLabel(row, text=m["name"], font=T.font(13, True), text_color=th.TEXT, anchor="w").grid(
                row=0, column=1, sticky="w", pady=(8, 0 if not self._compact else 8))
            Dot(row, fg, bg=th.SURFACE_2).grid(row=0, column=2, padx=(4, 12), pady=(8, 0 if not self._compact else 8))
            if not self._compact:
                ctk.CTkLabel(row, text=f"{m['state']} · {m['detail']}", font=T.font(11), text_color=th.MUTED,
                             anchor="w", justify="left", wraplength=190).grid(
                    row=1, column=1, columnspan=2, sticky="w", pady=(0, 8), padx=(0, 10))

    def _apply(self, gen, s):
        if gen != self._gen:
            return
        total = s["total"]
        self.k_total.configure(text=f"{total:,}")
        self.k_total_c.configure(text="TOTAL OPERATIONS")
        self.k_week.configure(text=f"{s['last7']:,}")
        avg = s["avg_ms"]
        self.k_avg.configure(text="—" if avg is None else f"{avg:.2f} ms")
        if s["by_algorithm"]:
            name, n = s["by_algorithm"][0]
            self.k_top.configure(text=name, font=T.font(20, True))
            self.k_top_c.configure(text=f"MOST USED  ·  {n} OPS")
        else:
            self.k_top.configure(text="—", font=T.font(28, True))
            self.k_top_c.configure(text="MOST USED ALGORITHM")

        total_algos = len(services.ALL_ALGORITHMS)
        used = s["algorithms_used"]
        self.ring_alg.set_data({"value": used, "max": total_algos, "text": f"{used}/{total_algos}", "color": th.TEAL})
        self.bars.set_data([(a, n, th.algo_color(a)) for a, n in s["by_algorithm"]] or None)
        self.ridge.set_data({"days": [d[5:] for d in s["days"]], "series": s["series"],
                             "colors": {a: th.algo_color(a) for a in s["series"]}})
        self.daily.set_data({"labels": [d[5:] for d in s["days"][-14:]], "values": s["daily"][-14:]})
        ms = s["recent_ms"]
        self.spark.set_data(ms or None)
        self.spark_card.subtitle_label.configure(
            text=f"peak {max(ms):.1f} ms" if ms else "last 40 operations")
        self._render_feed(s["recent"])

    def _on_feed_resize(self, _e=None):
        if self._feed_job:
            try:
                self.after_cancel(self._feed_job)
            except Exception:
                pass
        self._feed_job = self.after(60, self._layout_feed)

    def _render_feed(self, rows):
        self._feed_rows = rows
        self._layout_feed()

    def _layout_feed(self):
        self._feed_job = None
        for w in self.feed.winfo_children():
            w.destroy()
        rows = self._feed_rows
        if not rows:
            ctk.CTkLabel(self.feed, text="No operations recorded yet.\nRun one in the Encryption Studio.",
                         font=T.font(12), text_color=th.FAINT, justify="center").pack(expand=True)
            return
        fit = max(1, self.feed.winfo_height() // T.px(52))
        for rid, algo, op, inp, out, stamp, ms in rows[:fit]:
            row = ctk.CTkFrame(self.feed, fg_color="transparent")
            row.pack(fill="x", pady=5)
            Dot(row, th.algo_color(algo), bg=th.SURFACE).pack(side="left", padx=(2, 10), anchor="n", pady=5)
            tb = ctk.CTkFrame(row, fg_color="transparent")
            tb.pack(side="left", fill="x", expand=True)
            top = ctk.CTkFrame(tb, fg_color="transparent")
            top.pack(fill="x")
            ctk.CTkLabel(top, text=f"{algo} · {op}", font=T.font(12, True), text_color=th.TEXT, anchor="w").pack(side="left")
            ctk.CTkLabel(top, text=services.time_ago(stamp), font=T.font(11), text_color=th.FAINT).pack(side="right")
            prev = " ".join(str(out).split())
            prev = prev if len(prev) <= 34 else prev[:33] + "…"
            ctk.CTkLabel(tb, text=f"{ms:.2f} ms  ·  {prev}", font=T.font(11), text_color=th.MUTED, anchor="w").pack(fill="x")
