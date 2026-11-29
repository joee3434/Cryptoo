"""Small vector icon set drawn on tk.Canvas (no image assets, no dependencies).

Every icon is designed on a 24x24 grid and scaled to the requested size.
"""
import tkinter as tk

from ui import theme


def _draw(c, name, cx, cy, size, color, w):
    u = size / 24.0

    def P(x, y):
        return (cx + (x - 12) * u, cy + (y - 12) * u)

    def line(*pts, **kw):
        flat = [v for p in pts for v in P(*p)]
        c.create_line(*flat, fill=color, width=w, capstyle="round", joinstyle="round", tags="icon", **kw)

    def rect(x1, y1, x2, y2, fill=""):
        a, b = P(x1, y1), P(x2, y2)
        c.create_rectangle(*a, *b, outline=color, width=w, fill=fill, tags="icon")

    def oval(x1, y1, x2, y2, fill=""):
        a, b = P(x1, y1), P(x2, y2)
        c.create_oval(*a, *b, outline=color, width=w, fill=fill, tags="icon")

    def poly(*pts, fill=""):
        flat = [v for p in pts for v in P(*p)]
        c.create_polygon(*flat, outline=color, width=w, fill=fill, joinstyle="round", tags="icon")

    def arc(x1, y1, x2, y2, start, extent):
        a, b = P(x1, y1), P(x2, y2)
        c.create_arc(*a, *b, start=start, extent=extent, style="arc", outline=color, width=w, tags="icon")

    if name == "dashboard":
        rect(3, 3, 10.5, 12); rect(13.5, 3, 21, 8); rect(13.5, 11, 21, 21); rect(3, 15, 10.5, 21)
    elif name == "lock":
        rect(5, 11, 19, 21); arc(8, 3, 16, 15, 0, 180); line((8, 9), (8, 11)); line((16, 9), (16, 11))
        line((12, 15), (12, 17.5))
    elif name == "hash":
        line((9, 4), (7, 20)); line((17, 4), (15, 20)); line((4, 9), (20, 9)); line((3.5, 15), (19.5, 15))
    elif name == "cpu":
        rect(6, 6, 18, 18); rect(9.5, 9.5, 14.5, 14.5)
        for t in (9, 12, 15):
            line((t, 2.5), (t, 6)); line((t, 18), (t, 21.5)); line((2.5, t), (6, t)); line((18, t), (21.5, t))
    elif name == "clock":
        oval(3, 3, 21, 21); line((12, 7), (12, 12), (16, 14))
    elif name == "copy":
        rect(8, 8, 20, 20); line((16, 8), (16, 4), (4, 4), (4, 16), (8, 16))
    elif name == "download":
        line((12, 4), (12, 15)); line((7, 11), (12, 16), (17, 11)); line((4, 20), (20, 20))
    elif name == "trash":
        line((4, 7), (20, 7)); line((9, 7), (9, 4), (15, 4), (15, 7)); rect(6, 7, 18, 21)
        line((10, 11), (10, 17)); line((14, 11), (14, 17))
    elif name == "eye":
        poly((2, 12), (7, 6.5), (12, 5), (17, 6.5), (22, 12), (17, 17.5), (12, 19), (7, 17.5))
        oval(9, 9, 15, 15)
    elif name == "eye_off":
        poly((2, 12), (7, 6.5), (12, 5), (17, 6.5), (22, 12), (17, 17.5), (12, 19), (7, 17.5))
        oval(9, 9, 15, 15); line((4, 20), (20, 4))
    elif name == "check":
        line((4, 12.5), (9.5, 18), (20, 6))
    elif name == "alert":
        poly((12, 3), (22, 20), (2, 20)); line((12, 9), (12, 14)); line((12, 16.8), (12, 17.2))
    elif name == "x":
        line((5, 5), (19, 19)); line((19, 5), (5, 19))
    elif name == "key":
        oval(3, 8, 12, 17); line((12, 12.5), (21, 12.5)); line((18, 12.5), (18, 16)); line((21, 12.5), (21, 15))
    elif name == "shield":
        poly((12, 3), (20, 6), (20, 12), (12, 21), (4, 12), (4, 6)); line((8.5, 12), (11, 14.5), (15.5, 9.5))
    elif name == "bolt":
        poly((13, 2), (5, 14), (11, 14), (10, 22), (19, 9.5), (13, 9.5), fill=color)
    elif name == "refresh":
        arc(4, 4, 20, 20, 40, 270); line((17, 3), (17.5, 7.5), (13, 8))
    elif name == "search":
        oval(4, 4, 16, 16); line((14, 14), (20.5, 20.5))
    elif name == "info":
        oval(3, 3, 21, 21); line((12, 11), (12, 17)); line((12, 7.3), (12, 7.7))
    elif name == "file":
        poly((6, 3), (14, 3), (19, 8), (19, 21), (6, 21)); line((14, 3), (14, 8), (19, 8))
    elif name == "chevron":
        line((9, 6), (15, 12), (9, 18))
    elif name == "logo":
        poly((12, 2.5), (20.5, 7.2), (20.5, 16.8), (12, 21.5), (3.5, 16.8), (3.5, 7.2))
        line((12, 7), (12, 17)); line((8, 9.5), (16, 14.5)); line((16, 9.5), (8, 14.5))
    elif name == "pulse":
        line((2, 12), (7, 12), (10, 5), (14, 19), (17, 12), (22, 12))
    elif name == "database":
        arc(5, 3, 19, 8.5, 0, 360); line((5, 5.7), (5, 18.3)); line((19, 5.7), (19, 18.3))
        arc(5, 15.5, 19, 21, 180, 180); arc(5, 9.5, 19, 15, 180, 180)
    else:  # unknown icon: simple dot
        oval(10, 10, 14, 14, fill=color)


class Icon(tk.Canvas):
    """A small canvas showing one icon. `bg` must be the parent's colour."""

    def __init__(self, parent, name, size=18, color=None, bg=None, width=1.8):
        px = theme.T.px(size)
        super().__init__(parent, width=px, height=px, bg=bg or theme.SURFACE,
                         highlightthickness=0, bd=0)
        self.name, self.size_px, self.color, self.line_w = name, px, color or theme.MUTED, width
        self._render()

    def _render(self):
        self.delete("icon")
        _draw(self, self.name, self.size_px / 2, self.size_px / 2, self.size_px * 0.86,
              self.color, max(1.2, self.line_w * theme.T.scale * 0.9))

    def set_color(self, color):
        if color != self.color:
            self.color = color
            self._render()

    def set_name(self, name):
        if name != self.name:
            self.name = name
            self._render()

    def set_bg(self, bg):
        self.configure(bg=bg)
