"""Modal dialogs in the dashboard style."""
import customtkinter as ctk

from ui import theme as th
from ui.icons import Icon
from ui.widgets import Button

T = th.T


def confirm(parent, title, message, confirm_text="Confirm", danger=True):
    """Modal yes/no dialog. Returns True when the user confirms."""
    result = {"ok": False}
    win = ctk.CTkToplevel(parent)
    win.title(title)
    win.configure(fg_color=th.SURFACE)
    win.resizable(False, False)
    win.transient(parent)

    body = ctk.CTkFrame(win, fg_color="transparent")
    body.pack(padx=28, pady=(24, 8))
    kind = "crit" if danger else "info"
    fg, bg = th.KIND_COLORS[kind]
    badge = ctk.CTkFrame(body, width=44, height=44, corner_radius=12, fg_color=bg)
    badge.grid(row=0, column=0, rowspan=2, padx=(0, 16), sticky="n")
    badge.grid_propagate(False)
    Icon(badge, "alert" if danger else "info", 20, fg, bg=bg).place(relx=.5, rely=.5, anchor="center")
    ctk.CTkLabel(body, text=title, font=T.font(16, True), text_color=th.TEXT, anchor="w").grid(row=0, column=1, sticky="w")
    ctk.CTkLabel(body, text=message, font=T.font(13), text_color=th.MUTED, anchor="w", justify="left",
                 wraplength=380).grid(row=1, column=1, sticky="w", pady=(4, 0))

    row = ctk.CTkFrame(win, fg_color="transparent")
    row.pack(fill="x", padx=28, pady=(14, 22))

    def close(value):
        result["ok"] = value
        try:
            win.grab_release()
        except Exception:
            pass
        win.destroy()

    Button(row, confirm_text, lambda: close(True), kind="danger" if danger else "primary",
           parent_bg=th.SURFACE).pack(side="right")
    Button(row, "Cancel", lambda: close(False), kind="secondary", parent_bg=th.SURFACE).pack(side="right", padx=(0, 10))
    win.protocol("WM_DELETE_WINDOW", lambda: close(False))
    win.bind("<Escape>", lambda e: close(False))

    win.update_idletasks()
    try:
        x = parent.winfo_rootx() + (parent.winfo_width() - win.winfo_reqwidth()) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - win.winfo_reqheight()) // 3
        win.geometry(f"+{max(0, x)}+{max(0, y)}")
        win.wait_visibility()
        win.grab_set()
    except Exception:
        pass
    win.focus_force()
    parent.wait_window(win)
    return result["ok"]
