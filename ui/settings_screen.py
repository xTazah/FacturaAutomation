import tkinter as tk

from ui import theme


class SettingsScreen(tk.Frame):
    def __init__(self, master, settings_manager, create_toast):
        super().__init__(master, bg=theme.BG)
        self.settings_manager = settings_manager
        self.create_toast = create_toast

        body = tk.Frame(self, bg=theme.BG)
        body.pack(fill=tk.BOTH, expand=True, padx=24, pady=20)
        tk.Label(body, text="Settings", bg=theme.BG, fg=theme.TEXT, font=theme.FONT_HEADING,
                 anchor="w").pack(fill=tk.X, pady=(0, 14))

        card = tk.Frame(body, bg=theme.SURFACE, highlightthickness=1, highlightbackground=theme.BORDER)
        card.pack(anchor="w", fill=tk.X)
        inner = tk.Frame(card, bg=theme.SURFACE)
        inner.pack(fill=tk.X, padx=20, pady=16)
        inner.grid_columnconfigure(1, weight=1)

        self.camera_var = tk.StringVar(value=str(settings_manager.get("camera_source", "0")))
        self.model_var = tk.StringVar(value=settings_manager.get("openai_model", "gpt-4.1-mini"))
        self.sheets_var = tk.BooleanVar(value=settings_manager.get("google_sheets_enabled", False))

        self._entry_row(inner, 0, "Camera source", self.camera_var,
                        "Webcam index (0, 1, …) or a folder/file with photos. Applies after restart.")
        self._entry_row(inner, 1, "OpenAI model", self.model_var, "Vision model used to read the factura.")

        tk.Label(inner, text="Google Sheets", bg=theme.SURFACE, fg=theme.TEXT, font=theme.FONT_BODY_BOLD,
                 anchor="w").grid(row=2, column=0, sticky="nw", pady=10, padx=(0, 24))
        check = tk.Checkbutton(inner, text="Write extracted facturas to the sheet", variable=self.sheets_var,
                               bg=theme.SURFACE, fg=theme.TEXT, selectcolor=theme.SURFACE_2,
                               activebackground=theme.SURFACE, activeforeground=theme.TEXT,
                               font=theme.FONT_BODY, anchor="w")
        check.grid(row=2, column=1, sticky="w", pady=10)

        save = tk.Label(body, text="Save settings", bg=theme.ACCENT, fg="white", font=theme.FONT_BODY_BOLD,
                        padx=18, pady=8, cursor="hand2")
        save.pack(anchor="w", pady=16)
        save.bind("<Button-1>", lambda _e: self.save_settings())

    def _entry_row(self, parent, row, label, variable, hint):
        tk.Label(parent, text=label, bg=theme.SURFACE, fg=theme.TEXT, font=theme.FONT_BODY_BOLD,
                 anchor="w").grid(row=row, column=0, sticky="nw", pady=10, padx=(0, 24))
        cell = tk.Frame(parent, bg=theme.SURFACE)
        cell.grid(row=row, column=1, sticky="ew", pady=10)
        entry = tk.Entry(cell, textvariable=variable, bg=theme.SURFACE_2, fg=theme.TEXT,
                         insertbackground=theme.TEXT, relief="flat", font=theme.FONT_BODY,
                         highlightthickness=1, highlightbackground=theme.BORDER, highlightcolor=theme.ACCENT)
        entry.pack(fill=tk.X, ipady=5)
        tk.Label(cell, text=hint, bg=theme.SURFACE, fg=theme.MUTED, font=theme.FONT_SMALL,
                 anchor="w").pack(fill=tk.X, pady=(4, 0))

    def save_settings(self):
        self.settings_manager.set("camera_source", self.camera_var.get().strip())
        self.settings_manager.set("openai_model", self.model_var.get().strip() or "gpt-4.1-mini")
        self.settings_manager.set("google_sheets_enabled", bool(self.sheets_var.get()))
        self.create_toast("Settings saved", 2500)

    def on_gallery_event(self, event, path):
        pass
