"""Design tokens, scaling and font handling for the Cryptoo dashboard."""
import os
import tkinter as tk
from tkinter import font as tkfont

import customtkinter as ctk

# ── Palette: charcoal surfaces, emerald / teal accents ───────────────────────
BG = "#07090A"
SIDEBAR = "#090C0B"
SURFACE = "#0E1311"
SURFACE_2 = "#131A17"
SURFACE_HOVER = "#1A2420"
INPUT_BG = "#0A0F0D"
BORDER = "#1B2521"
BORDER_STRONG = "#2A3832"

EMERALD = "#19E3A5"
EMERALD_DIM = "#0F9D75"
EMERALD_DARK = "#0B6B52"
TEAL = "#2DD4D4"
AMBER = "#F5A524"
RED = "#F0506E"

TEXT = "#E8F2EC"
TEXT_SOFT = "#B7C8BF"
MUTED = "#7E9188"
FAINT = "#566761"

EMERALD_TINT = "#0A2A21"
TEAL_TINT = "#0A2A2B"
AMBER_TINT = "#2B2108"
RED_TINT = "#2C1219"
NEUTRAL_TINT = "#18201D"

KIND_COLORS = {          # kind -> (foreground, tinted background)
    "ok": (EMERALD, EMERALD_TINT),
    "info": (TEAL, TEAL_TINT),
    "warn": (AMBER, AMBER_TINT),
    "crit": (RED, RED_TINT),
    "neutral": (MUTED, NEUTRAL_TINT),
}

# One colour per supported algorithm (charts, history, activity feed).
ALGO_COLORS = {
    "Caesar Cipher": "#19E3A5",
    "Vigenère Cipher": "#2DD4D4",
    "Playfair Cipher": "#7DE36B",
    "Hill Cipher": "#F5A524",
    "AES-GCM": "#5AA9FF",
    "RSA": "#B58CFF",
    "SHA-256": "#F0506E",
}

UI_FONTS = ["Inter", "Segoe UI Variable Text", "Segoe UI", "SF Pro Text",
            "Helvetica Neue", "Ubuntu", "Cantarell", "DejaVu Sans"]
MONO_FONTS = ["JetBrains Mono", "Cascadia Code", "Consolas", "SF Mono",
              "Menlo", "Ubuntu Mono", "DejaVu Sans Mono", "Liberation Mono", "Courier New"]


def algo_color(name):
    return ALGO_COLORS.get(name, MUTED)


class _Theme:
    """Holds the UI scale factor and cached fonts."""

    def __init__(self):
        self.scale = 1.0
        self.ui_family = "Helvetica"
        self.mono_family = "Courier"
        self._fonts = {}

    # -- scaling ------------------------------------------------------------
    @staticmethod
    def detect_scale():
        """Scale from screen resolution (design target is 1920x1080).

        Override with the CRYPTOO_SCALE environment variable, e.g. 1.25.
        """
        env = os.environ.get("CRYPTOO_SCALE")
        if env:
            try:
                return max(0.75, min(float(env), 2.5))
            except ValueError:
                pass
        probe = tk.Tk()
        probe.withdraw()
        w, h = probe.winfo_screenwidth(), probe.winfo_screenheight()
        probe.destroy()
        s = min(w / 1920.0, h / 1080.0)
        return max(1.0, min(round(s * 8) / 8, 2.0))

    def init(self, root):
        families = {f.lower() for f in tkfont.families(root)}

        def pick(cands, fallback):
            for c in cands:
                if c.lower() in families:
                    return c
            return fallback

        self.ui_family = pick(UI_FONTS, "Helvetica")
        self.mono_family = pick(MONO_FONTS, "Courier")
        self._fonts.clear()

    def px(self, value):
        """Scale a logical pixel value (for raw-tk / canvas drawing only)."""
        return max(1, int(round(value * self.scale)))

    # -- fonts --------------------------------------------------------------
    def font(self, size, bold=False, mono=False):
        """CTkFont (auto-scaled by customtkinter)."""
        key = (size, bold, mono)
        if key not in self._fonts:
            self._fonts[key] = ctk.CTkFont(
                family=self.mono_family if mono else self.ui_family,
                size=size, weight="bold" if bold else "normal")
        return self._fonts[key]

    def tkfont(self, size, bold=False, mono=False):
        """Plain tk font tuple scaled manually (canvas text, ttk)."""
        fam = self.mono_family if mono else self.ui_family
        return (fam, -self.px(size), "bold") if bold else (fam, -self.px(size))


T = _Theme()
