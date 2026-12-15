import math
import time
import tkinter as tk

from PIL import Image, ImageTk

from ui import theme

BAR_HEIGHT = 112


class CameraScreen(tk.Frame):
    """Camera-app style viewfinder with a shutter button and the latest capture as a thumbnail."""

    def __init__(self, master, camera, gallery, on_open_gallery):
        super().__init__(master, bg=theme.BG)
        self.camera = camera
        self.gallery = gallery
        self.on_open_gallery = on_open_gallery

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.view = tk.Canvas(self, bg=theme.BG, highlightthickness=0)
        self.view.grid(row=0, column=0, sticky="nsew")

        self.bar = tk.Canvas(self, bg=theme.BG, height=BAR_HEIGHT, highlightthickness=0)
        self.bar.grid(row=1, column=0, sticky="ew")
        self.bar.bind("<Configure>", lambda _e: self._draw_bar())
        self.bar.bind("<Button-1>", self._on_bar_click)

        self._static_cache = None  # (key, PhotoImage) for photo sources
        self._last_thumbnail = None
        self._flash_until = 0
        self._pressed_until = 0
        self.capture_count = 0

        records = gallery.all_records()
        if records:
            self._set_thumbnail(records[-1].thumbnail)

        self.bind_all("<space>", lambda _e: self.take_photo() if self.winfo_ismapped() else None)
        if camera.is_static:
            self.bind_all("<Right>", lambda _e: self._next_sample(1))
            self.bind_all("<Left>", lambda _e: self._next_sample(-1))

        self._update_view()

    # -------------------------------------------------------------- viewfinder
    def _update_view(self):
        if self.winfo_ismapped():
            self._draw_view()
        self.after(33, self._update_view)

    def _draw_view(self):
        w, h = self.view.winfo_width(), self.view.winfo_height()
        if w < 10 or h < 10:
            return
        frame = self.camera.get_frame()
        self.view.delete("all")
        top, pad = 60, 16
        box = (w - 2 * pad, h - top - pad)

        if frame is not None:
            if self.camera.is_static:
                key = (self.camera.index, box)
                if self._static_cache is None or self._static_cache[0] != key:
                    img = Image.fromarray(frame)
                    img = img.resize(theme.fit(img.size, box), Image.LANCZOS)
                    self._static_cache = (key, ImageTk.PhotoImage(img), img.size)
                _, self.tk_image, size = self._static_cache
                # gentle hand-held sway so the photo feels like a live feed
                t = time.time()
                dx, dy = 3 * math.sin(t * 1.3), 2 * math.sin(t * 1.7 + 1)
            else:
                img = Image.fromarray(frame)
                img = img.resize(theme.fit(img.size, box), Image.BILINEAR)
                self.tk_image = ImageTk.PhotoImage(img)
                size, dx, dy = img.size, 0, 0

            cx, cy = w / 2 + dx, top + box[1] / 2 + dy
            self.view.create_image(cx, cy, image=self.tk_image)
            self._draw_guides(cx, cy, *size)
        else:
            self.view.create_text(w / 2, h / 2, text="No camera signal", fill=theme.MUTED, font=theme.FONT_TITLE)

        hint = "Align the factura inside the frame"
        if self.camera.is_static and len(self.camera.paths) > 1:
            hint = f"{self.camera.label}   ·   ← → switch photo   ·   Space to capture"
        theme.round_rect(self.view, w / 2 - 230, 16, w / 2 + 230, 48, r=16, fill=theme.SURFACE, outline=theme.BORDER)
        self.view.create_text(w / 2, 32, text=hint, fill=theme.TEXT, font=theme.FONT_BODY)

        if time.time() < self._flash_until:
            self.view.create_rectangle(0, 0, w, h, fill="white", outline="")

    def _draw_guides(self, cx, cy, iw, ih):
        """Corner brackets around the image, like a document scanner."""
        x1, y1, x2, y2 = cx - iw / 2 + 18, cy - ih / 2 + 18, cx + iw / 2 - 18, cy + ih / 2 - 18
        length, color = 34, theme.ACCENT
        for x, y, sx, sy in ((x1, y1, 1, 1), (x2, y1, -1, 1), (x1, y2, 1, -1), (x2, y2, -1, -1)):
            self.view.create_line(x, y, x + sx * length, y, fill=color, width=4, capstyle="round")
            self.view.create_line(x, y, x, y + sy * length, fill=color, width=4, capstyle="round")

    # ---------------------------------------------------------------- bottom bar
    def _draw_bar(self):
        c = self.bar
        c.delete("all")
        w = c.winfo_width()
        cy = BAR_HEIGHT / 2

        # shutter
        pressed = time.time() < self._pressed_until
        c.create_oval(w / 2 - 34, cy - 34, w / 2 + 34, cy + 34, outline="white", width=4)
        inner = 22 if pressed else 27
        c.create_oval(w / 2 - inner, cy - inner, w / 2 + inner, cy + inner,
                      fill="#d9d9d9" if pressed else "white", outline="")

        # last capture
        x0 = 40
        theme.round_rect(c, x0, cy - 32, x0 + 64, cy + 32, r=12, fill=theme.SURFACE_2, outline=theme.BORDER)
        if self._last_thumbnail is not None:
            c.create_image(x0 + 32, cy, image=self._last_thumbnail)
        else:
            c.create_text(x0 + 32, cy, text="—", fill=theme.MUTED, font=theme.FONT_BODY)
        c.create_text(x0 + 80, cy - 9, text="Last capture", anchor="w", fill=theme.TEXT, font=theme.FONT_BODY_BOLD)
        c.create_text(x0 + 80, cy + 11, text="Open gallery →", anchor="w", fill=theme.MUTED, font=theme.FONT_SMALL)

        # right side
        c.create_text(w - 40, cy - 9, text="Auto-processing", anchor="e", fill=theme.TEXT, font=theme.FONT_BODY_BOLD)
        c.create_text(w - 40, cy + 11, text="SIFT alignment  →  GPT vision  →  Sheets",
                      anchor="e", fill=theme.MUTED, font=theme.FONT_SMALL)

    def _on_bar_click(self, event):
        w = self.bar.winfo_width()
        if math.hypot(event.x - w / 2, event.y - BAR_HEIGHT / 2) <= 36:
            self.take_photo()
        elif event.x < 260:
            self.on_open_gallery()

    def _set_thumbnail(self, image):
        thumb = image.copy()
        thumb.thumbnail((60, 60))
        self._last_thumbnail = ImageTk.PhotoImage(thumb)
        self._draw_bar()

    # ---------------------------------------------------------------- actions
    def take_photo(self):
        frame = self.camera.take_photo()
        path = self.gallery.save_image(frame)
        self.capture_count += 1
        self._flash_until = time.time() + 0.12
        self._pressed_until = time.time() + 0.15
        self._draw_bar()
        self.after(160, self._draw_bar)
        record = self.gallery.get(path)
        if record is not None:
            self._set_thumbnail(record.thumbnail)
        return path

    def _next_sample(self, step):
        if self.winfo_ismapped():
            self.camera.next(step)

    def on_gallery_event(self, event, path):
        pass
