"""Canvas-drawn data visualisations (no matplotlib dependency).

Every chart takes real data through set_data() and shows an explicit empty
state when there is nothing to plot.
"""
import tkinter as tk

from ui import theme as th

T = th.T


def blend(c1, c2, t):
    """Linear blend of two #rrggbb colours (t=0 -> c1, t=1 -> c2)."""
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class _Chart(tk.Canvas):
    EMPTY = "No data yet"

    def __init__(self, parent, height=140, bg=th.SURFACE):
        super().__init__(parent, bg=bg, highlightthickness=0, bd=0, height=T.px(height))
        self.bg = bg
        self._data = None
        self._job = None
        self.bind("<Configure>", self._on_configure)

    def _on_configure(self, _e):
        if self._job:
            try:
                self.after_cancel(self._job)
            except Exception:
                pass
        self._job = self.after(30, self.redraw)

    def set_data(self, data):
        self._data = data
        self.redraw()

    def redraw(self):
        self._job = None
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 24 or h < 24:
            return
        if not self._has_data():
            self._empty(w, h)
            return
        self._draw(w, h)

    def _has_data(self):
        return bool(self._data)

    def _empty(self, w, h, msg=None):
        self.create_text(w / 2, h / 2, text=msg or self.EMPTY, fill=th.FAINT, font=T.tkfont(12))

    def _draw(self, w, h):  # pragma: no cover - implemented by subclasses
        raise NotImplementedError


class RingGauge(_Chart):
    """Circular gauge. set_data({'value', 'max', 'color', 'text', 'sub'})."""

    def __init__(self, parent, size=130, bg=th.SURFACE):
        super().__init__(parent, height=size, bg=bg)
        self.configure(width=T.px(size))

    def _has_data(self):
        return self._data is not None

    def _draw(self, w, h):
        d = self._data
        t = T.px(11)
        pad = t // 2 + 3
        box = (pad, pad, w - pad, h - pad)
        self.create_oval(*box, outline=blend(th.SURFACE, th.BORDER_STRONG, 0.8), width=t)
        mx = max(d.get("max") or 0, 1)
        frac = max(0.0, min(1.0, d["value"] / mx))
        color = d.get("color", th.EMERALD)
        if frac > 0:
            ext = -359.9 if frac >= 1 else -360 * frac
            self.create_arc(*box, start=90, extent=ext, style="arc", outline=blend(color, th.SURFACE, 0.55),
                            width=t + T.px(5))
            self.create_arc(*box, start=90, extent=ext, style="arc", outline=color, width=t)
        self.create_text(w / 2, h / 2 - T.px(4), text=d.get("text", str(d["value"])), fill=th.TEXT,
                         font=T.tkfont(26, True))
        if d.get("sub"):
            self.create_text(w / 2, h / 2 + T.px(18), text=d["sub"], fill=th.MUTED, font=T.tkfont(11))


class HBarList(_Chart):
    """Horizontal labelled bars. data: [(label, value, color), ...]"""
    ROW = 34

    def _draw(self, w, h):
        rows = self._data
        total = sum(r[1] for r in rows) or 1
        top = max(r[1] for r in rows) or 1
        rh = max(T.px(22), min(T.px(self.ROW), h / len(rows)))
        label_w = T.px(118)
        value_w = T.px(70)
        bar_h = T.px(8)
        for i, (label, value, color) in enumerate(rows):
            cy = i * rh + rh / 2
            self.create_text(0, cy, text=label, anchor="w", fill=th.TEXT_SOFT, font=T.tkfont(12))
            x0, x1 = label_w, w - value_w
            self.create_rectangle(x0, cy - bar_h / 2, x1, cy + bar_h / 2, fill=th.SURFACE_2, outline="")
            fx = x0 + (x1 - x0) * (value / top)
            if value > 0:
                self.create_rectangle(x0, cy - bar_h / 2, max(fx, x0 + 3), cy + bar_h / 2,
                                      fill=color, outline="")
            self.create_text(w, cy, text=f"{value}  ·  {value * 100 // total}%", anchor="e",
                             fill=th.MUTED, font=T.tkfont(11))


class BarChart(_Chart):
    """Vertical bars. data: {'labels': [...], 'values': [...], 'color': hex, 'unit': str}"""

    def _has_data(self):
        return bool(self._data) and any(self._data["values"])

    def _draw(self, w, h):
        d = self._data
        vals, labels = d["values"], d["labels"]
        color = d.get("color", th.EMERALD)
        left, bottom, top = T.px(30), T.px(20), T.px(8)
        ph = h - bottom - top
        vmax = max(vals) or 1
        step = max(1, vmax // 3) if vmax >= 3 else 1
        for g in range(0, vmax + 1, step):
            y = top + ph - ph * g / vmax
            self.create_line(left, y, w, y, fill=th.BORDER)
            self.create_text(left - 6, y, text=str(g), anchor="e", fill=th.FAINT, font=T.tkfont(10))
        n = len(vals)
        slot = (w - left) / n
        bw = max(2, slot * 0.62)
        for i, v in enumerate(vals):
            x = left + slot * i + (slot - bw) / 2
            bh = ph * v / vmax
            c = color if i == n - 1 else blend(color, th.SURFACE, 0.5)
            if v:
                self.create_rectangle(x, top + ph - bh, x + bw, top + ph, fill=c, outline="")
            else:
                self.create_rectangle(x, top + ph - 2, x + bw, top + ph, fill=th.BORDER_STRONG, outline="")
        for i in sorted({0, n // 2, n - 1}):
            self.create_text(left + slot * i + slot / 2, h - bottom / 2 + 2, text=labels[i],
                             fill=th.FAINT, font=T.tkfont(10),
                             anchor="w" if i == 0 else ("e" if i == n - 1 else "center"))


class SparkBars(_Chart):
    """Dense small bars (e.g. execution time per operation). data: list[float]"""

    def _draw(self, w, h):
        vals = self._data
        vmax = max(vals) or 1.0
        n = len(vals)
        slot = w / n
        bw = max(1.5, slot * 0.7)
        base = h - T.px(4)
        for i, v in enumerate(vals):
            bh = max(2, (base - T.px(6)) * v / vmax)
            x = i * slot + (slot - bw) / 2
            hot = v == vmax
            c = th.AMBER if hot else (th.EMERALD if i == n - 1 else "#33443D")
            self.create_rectangle(x, base - bh, x + bw, base, fill=c, outline="")


class RidgePlot(_Chart):
    """Stacked ridge-line plot of daily operation counts per algorithm.

    data: {'days': [labels], 'series': {algorithm: [counts per day]}, 'colors': {algorithm: hex}}
    """

    def _has_data(self):
        d = self._data
        return bool(d) and any(sum(v) for v in d["series"].values())

    def _draw(self, w, h):
        d = self._data
        series = [(k, v) for k, v in d["series"].items() if sum(v)]
        series.sort(key=lambda kv: -sum(kv[1]))
        days = d["days"]
        n = len(days)
        left, right, top, bottom = T.px(150), T.px(14), T.px(14), T.px(24)
        pw, ph = w - left - right, h - top - bottom
        rows = len(series)
        gap = ph / rows
        gmax = max(max(v) for _, v in series) or 1
        amp = min(gap * 1.5, gap * 0.95 + T.px(14))
        xs = [left + pw * i / max(1, n - 1) for i in range(n)]
        # light vertical grid every ~7 days
        for i in range(0, n, 7):
            self.create_line(xs[i], top, xs[i], h - bottom, fill=th.BORDER)
        for r, (name, vals) in enumerate(series):
            base = top + gap * (r + 1) - T.px(2)
            col = d["colors"].get(name, th.EMERALD)
            pts = []
            for x, v in zip(xs, vals):
                pts += [x, base - amp * (v / gmax)]
            poly = [xs[0], base] + pts + [xs[-1], base]
            self.create_polygon(*poly, fill=blend(col, th.SURFACE, 0.82), outline="")
            self.create_line(left, base, w - right, base, fill=th.BORDER_STRONG)
            if n > 1:
                self.create_line(*pts, fill=blend(col, th.SURFACE, 0.6), width=T.px(4), smooth=True,
                                 capstyle="round", joinstyle="round")
                self.create_line(*pts, fill=col, width=max(1.5, T.px(2)), smooth=True,
                                 capstyle="round", joinstyle="round")
            dot = T.px(5)
            tight = gap < T.px(44)
            ly = base - T.px(10) if tight else base - T.px(18)
            self.create_oval(T.px(2), ly - dot, T.px(2) + 2 * dot, ly + dot, fill=col, outline="")
            label = f"{name}  ·  {sum(vals)}" if tight else name
            self.create_text(T.px(2) + 2 * dot + T.px(8), ly, text=label, anchor="w",
                             fill=th.TEXT_SOFT, font=T.tkfont(11 if tight else 12, True))
            if not tight:
                self.create_text(T.px(2) + 2 * dot + T.px(8), base - T.px(4), text=f"{sum(vals)} ops", anchor="w",
                                 fill=th.MUTED, font=T.tkfont(10))
        for i in sorted({0, n // 2, n - 1}):
            self.create_text(xs[i], h - bottom / 2 + 2, text=days[i], fill=th.FAINT, font=T.tkfont(10),
                             anchor="w" if i == 0 else ("e" if i == n - 1 else "center"))
