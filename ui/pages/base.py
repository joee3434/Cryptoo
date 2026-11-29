import customtkinter as ctk

from ui import theme as th


class Page(ctk.CTkFrame):
    """Base class for a dashboard section."""
    key = ""
    title = ""
    subtitle = ""

    def __init__(self, app, parent):
        super().__init__(parent, fg_color=th.BG, corner_radius=0)
        self.app = app

    def on_show(self):
        """Called every time the section becomes visible."""
