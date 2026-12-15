import tkinter as tk

from ui import theme


class Toast(tk.Toplevel):
    """Small notification in the bottom-right corner of the main window."""

    def __init__(self, master, text="Toast Message", auto_close_time=None):
        super().__init__(master)
        self.overrideredirect(True)
        self.configure(bg=theme.BORDER)

        inner = tk.Frame(self, bg=theme.SURFACE_2)
        inner.pack(padx=1, pady=1)
        tk.Label(inner, text="✓", bg=theme.SURFACE_2, fg="#4ade80", font=theme.FONT_BODY_BOLD).pack(side="left", padx=(14, 6), pady=10)
        tk.Label(inner, text=text, bg=theme.SURFACE_2, fg=theme.TEXT, font=theme.FONT_BODY).pack(side="left", pady=10)
        close = tk.Label(inner, text="✕", bg=theme.SURFACE_2, fg=theme.MUTED, font=theme.FONT_SMALL, cursor="hand2")
        close.pack(side="left", padx=(14, 12))
        close.bind("<Button-1>", lambda _e: self.destroy())

        self.update_idletasks()
        x = master.winfo_rootx() + master.winfo_width() - self.winfo_width() - 24
        y = master.winfo_rooty() + master.winfo_height() - self.winfo_height() - 24
        self.geometry(f"+{x}+{y}")

        if auto_close_time is not None:
            self.after(auto_close_time, self.destroy)
