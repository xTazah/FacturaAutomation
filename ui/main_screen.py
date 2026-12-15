import tkinter as tk
from queue import Empty

from PIL import Image, ImageTk

from ui import theme
from ui.camera_screen import CameraScreen
from ui.gallery_screen import GalleryScreen
from ui.settings_screen import SettingsScreen
from ui.utils.toast import Toast


class MainScreen:
    def __init__(self, root: tk.Tk, settings_manager, camera, gallery):
        self.root = root
        self.settings_manager = settings_manager
        self.camera = camera
        self.gallery = gallery
        self.root.configure(bg=theme.BG)

        self.screens = {}
        self.nav_items = {}
        self.current = None

        self._create_top_bar()

        self.container = tk.Frame(root, bg=theme.BG)
        self.container.pack(fill=tk.BOTH, expand=True)
        self.container.grid_rowconfigure(0, weight=1)
        self.container.grid_columnconfigure(0, weight=1)

        self.show_screen("camera")
        self._poll_gallery_events()

    # ------------------------------------------------------------- top bar
    def _create_top_bar(self):
        bar = tk.Frame(self.root, bg=theme.SURFACE, height=56)
        bar.pack(side=tk.TOP, fill=tk.X)
        bar.pack_propagate(False)
        tk.Frame(self.root, bg=theme.BORDER, height=1).pack(side=tk.TOP, fill=tk.X)

        brand = tk.Frame(bar, bg=theme.SURFACE)
        brand.pack(side=tk.LEFT, padx=20)
        logo = tk.Canvas(brand, width=26, height=26, bg=theme.SURFACE, highlightthickness=0)
        theme.round_rect(logo, 1, 1, 25, 25, r=7, fill=theme.ACCENT, outline="")
        logo.create_text(13, 13, text="F", fill="white", font=(theme.FONT, 12, "bold"))
        logo.pack(side=tk.LEFT)
        tk.Label(brand, text="Factura Automation", bg=theme.SURFACE, fg=theme.TEXT,
                 font=theme.FONT_TITLE).pack(side=tk.LEFT, padx=(10, 0))

        nav = tk.Frame(bar, bg=theme.SURFACE_2, padx=4, pady=4)
        nav.place(relx=0.5, rely=0.5, anchor="center")
        self.icons = {}
        for key, label in (("camera", "Camera"), ("gallery", "Gallery"), ("settings", "Settings")):
            icon = Image.open(f"ui/icons/{key}.png").convert("RGBA").resize((16, 16), Image.LANCZOS)
            # icons are black, make them light for the dark theme
            r, g, b, a = icon.split()
            icon = Image.merge("RGBA", (r.point(lambda _: 230), g.point(lambda _: 234), b.point(lambda _: 240), a))
            self.icons[key] = ImageTk.PhotoImage(icon)
            item = tk.Label(nav, text=f"  {label}", image=self.icons[key], compound="left",
                            bg=theme.SURFACE_2, fg=theme.MUTED, font=theme.FONT_BODY_BOLD,
                            padx=14, pady=6, cursor="hand2")
            item.pack(side=tk.LEFT, padx=2)
            item.bind("<Button-1>", lambda _e, k=key: self.show_screen(k))
            self.nav_items[key] = item

        self.queue_label = tk.Label(bar, bg=theme.SURFACE, fg=theme.MUTED, font=theme.FONT_BODY)
        self.queue_label.pack(side=tk.RIGHT, padx=20)
        self._update_queue_label()

    def _update_queue_label(self):
        pending = self.gallery.queue_size()
        if pending:
            self.queue_label.configure(text=f"●  Processing {pending}", fg=theme.STATUS_COLORS["Processing"][1])
        else:
            self.queue_label.configure(text="●  Idle", fg=theme.MUTED)

    # ------------------------------------------------------------- screens
    def show_screen(self, key):
        if key not in self.screens:
            if key == "camera":
                self.screens[key] = CameraScreen(self.container, self.camera, self.gallery,
                                                 on_open_gallery=lambda: self.show_screen("gallery"))
            elif key == "gallery":
                self.screens[key] = GalleryScreen(self.container, self.gallery)
            elif key == "settings":
                self.screens[key] = SettingsScreen(self.container, self.settings_manager, self.create_toast)
            else:
                raise ValueError(f"Unknown screen type: {key}")

        screen = self.screens[key]
        if self.current is not screen:
            if self.current is not None:
                self.current.grid_forget()
            screen.grid(row=0, column=0, sticky="nsew")
            self.current = screen

        for k, item in self.nav_items.items():
            active = k == key
            item.configure(bg=theme.ACCENT if active else theme.SURFACE_2,
                           fg="white" if active else theme.MUTED)

    # -------------------------------------------------------------- events
    def _poll_gallery_events(self):
        changed = False
        try:
            while True:
                event, path = self.gallery.ui_events.get_nowait()
                changed = True
                for screen in self.screens.values():
                    handler = getattr(screen, "on_gallery_event", None)
                    if handler:
                        handler(event, path)
        except Empty:
            pass
        if changed:
            self._update_queue_label()
        self.root.after(100, self._poll_gallery_events)

    def create_toast(self, text, auto_close_time=None):
        Toast(self.root, text=text, auto_close_time=auto_close_time)
