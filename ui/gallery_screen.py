import os
import tkinter as tk

from PIL import Image, ImageTk

from ui import theme

CARD_W, CARD_H = 172, 268
THUMB_BOX = (152, 172)


class GalleryScreen(tk.Frame):
    """Grid of captured images with live status, plus a detail panel with the extracted factura."""

    def __init__(self, master, gallery):
        super().__init__(master, bg=theme.BG)
        self.gallery = gallery
        self.cards = {}
        self.selected = None
        self._dots = 0

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=0)

        # ---- left: scrollable grid
        left = tk.Frame(self, bg=theme.BG)
        left.grid(row=0, column=0, sticky="nsew", padx=(24, 12), pady=20)
        left.grid_rowconfigure(1, weight=1)
        left.grid_columnconfigure(0, weight=1)

        header = tk.Frame(left, bg=theme.BG)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        tk.Label(header, text="Gallery", bg=theme.BG, fg=theme.TEXT, font=theme.FONT_HEADING).pack(side=tk.LEFT)
        self.count_label = tk.Label(header, bg=theme.BG, fg=theme.MUTED, font=theme.FONT_BODY)
        self.count_label.pack(side=tk.LEFT, padx=12, pady=(6, 0))

        self.canvas = tk.Canvas(left, bg=theme.BG, highlightthickness=0)
        self.canvas.grid(row=1, column=0, sticky="nsew")
        self.grid_frame = tk.Frame(self.canvas, bg=theme.BG)
        self.canvas.create_window((0, 0), window=self.grid_frame, anchor="nw")
        self.grid_frame.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda _e: self._layout())
        self.canvas.bind_all("<MouseWheel>", self._on_wheel)

        self.empty_label = tk.Label(self.canvas, text="No captures yet.\nTake a picture on the camera screen.",
                                    bg=theme.BG, fg=theme.MUTED, font=theme.FONT_BODY, justify="center")

        # ---- right: details
        self.detail = DetailPanel(self)
        self.detail.grid(row=0, column=1, sticky="ns", padx=(12, 24), pady=20)

        for record in reversed(self.gallery.all_records()):
            self._add_card(record.path)
        self._layout()
        records = self.gallery.all_records()
        if records:
            self.select(records[-1].path)
        self._animate()

    # ---------------------------------------------------------------- cards
    def _add_card(self, path, front=False):
        record = self.gallery.get(path)
        if record is None or path in self.cards:
            return
        card = Card(self.grid_frame, record, on_click=lambda p=path: self.select(p))
        self.cards[path] = card
        if front:
            # newest first
            self.cards = {path: card, **{k: v for k, v in self.cards.items() if k != path}}

    def _layout(self):
        width = max(self.canvas.winfo_width(), CARD_W)
        columns = max(1, width // (CARD_W + 14))
        for i, card in enumerate(self.cards.values()):
            card.grid(row=i // columns, column=i % columns, padx=(0, 14), pady=(0, 14), sticky="n")
        self.count_label.configure(text=f"{len(self.cards)} capture{'s' if len(self.cards) != 1 else ''}")
        if self.cards:
            self.empty_label.place_forget()
        else:
            self.empty_label.place(relx=0.5, rely=0.4, anchor="center")

    def _on_wheel(self, event):
        if self.winfo_ismapped():
            self.canvas.yview_scroll(int(-event.delta / 120), "units")

    def select(self, path):
        if self.selected in self.cards:
            self.cards[self.selected].set_selected(False)
        self.selected = path
        if path in self.cards:
            self.cards[path].set_selected(True)
        self.detail.show(self.gallery.get(path))

    def _animate(self):
        self._dots = (self._dots + 1) % 4
        for card in self.cards.values():
            card.tick(self._dots)
        self.detail.tick(self._dots)
        self.after(350, self._animate)

    # ---------------------------------------------------------------- events
    def on_gallery_event(self, event, path):
        if event == "added":
            self._add_card(path, front=True)
            self._layout()
            self.select(path)
        elif event == "updated" and path in self.cards:
            record = self.gallery.get(path)
            self.cards[path].refresh(record)
            if path == self.selected:
                self.detail.show(record)
        elif event == "deleted" and path in self.cards:
            self.cards.pop(path).destroy()
            self._layout()
            if path == self.selected:
                self.selected = None
                self.detail.show(None)


class StatusPill(tk.Canvas):
    def __init__(self, master, bg):
        super().__init__(master, width=120, height=24, bg=bg, highlightthickness=0)
        self.status = None

    def set(self, status, dots=0):
        self.status = status
        self.delete("all")
        fill, fg = theme.STATUS_COLORS.get(status, theme.STATUS_COLORS["Pending"])
        text = status + ("." * dots if status == "Processing" else "")
        label = status if status != "Processing" else "Processing..."
        width = 26 + len(label) * 7
        self.configure(width=width)
        theme.round_rect(self, 0, 0, width, 24, r=12, fill=fill, outline="")
        self.create_oval(10, 9, 16, 15, fill=fg, outline="")
        self.create_text(22, 12, text=text, anchor="w", fill=fg, font=(theme.FONT, 9, "bold"))


class Card(tk.Frame):
    def __init__(self, master, record, on_click):
        super().__init__(master, bg=theme.BORDER, width=CARD_W, height=CARD_H)
        self.pack_propagate(False)
        self.inner = tk.Frame(self, bg=theme.SURFACE)
        self.inner.pack(fill=tk.BOTH, expand=True, padx=1, pady=1)

        self.thumb = tk.Label(self.inner, bg=theme.SURFACE_2, width=THUMB_BOX[0], height=THUMB_BOX[1])
        self.thumb.pack(padx=9, pady=(9, 8))
        self.name = tk.Label(self.inner, bg=theme.SURFACE, fg=theme.TEXT, font=theme.FONT_BODY_BOLD, anchor="w")
        self.name.pack(fill=tk.X, padx=10)
        self.pill = StatusPill(self.inner, theme.SURFACE)
        self.pill.pack(anchor="w", padx=10, pady=(4, 0))

        for widget in (self, self.inner, self.thumb, self.name, self.pill):
            widget.bind("<Button-1>", lambda _e: on_click())
            widget.configure(cursor="hand2")
        self.refresh(record)

    def refresh(self, record):
        source = record.thumbnail
        if record.warped_path and os.path.exists(record.warped_path):
            with Image.open(record.warped_path) as img:
                source = img.convert("RGB")
        img = source.copy()
        img.thumbnail(THUMB_BOX)
        self._image = ImageTk.PhotoImage(img)
        self.thumb.configure(image=self._image, width=THUMB_BOX[0], height=THUMB_BOX[1])

        number = (record.factura or {}).get("InvoiceNumber")
        self.name.configure(text=f"Nº {number}" if number else os.path.basename(record.path).replace("_.png", ""))
        self.pill.set(record.status)

    def tick(self, dots):
        if self.pill.status == "Processing":
            self.pill.set("Processing", dots)

    def set_selected(self, selected):
        self.configure(bg=theme.ACCENT if selected else theme.BORDER)


class DetailPanel(tk.Frame):
    WIDTH = 440

    def __init__(self, master):
        super().__init__(master, bg=theme.SURFACE, width=self.WIDTH, highlightthickness=1,
                         highlightbackground=theme.BORDER)
        self.pack_propagate(False)
        self.grid_propagate(False)
        self.record = None
        self.body = tk.Frame(self, bg=theme.SURFACE)
        self.body.pack(fill=tk.BOTH, expand=True, padx=20, pady=18)
        self.show(None)

    def _clear(self):
        for child in self.body.winfo_children():
            child.destroy()

    def show(self, record):
        self.record = record
        self._clear()
        if record is None:
            tk.Label(self.body, text="Select a capture", bg=theme.SURFACE, fg=theme.MUTED,
                     font=theme.FONT_BODY).pack(expand=True)
            return

        factura = record.factura or {}
        top = tk.Frame(self.body, bg=theme.SURFACE)
        top.pack(fill=tk.X)
        number = factura.get("InvoiceNumber")
        tk.Label(top, text=f"Factura Nº {number}" if number else "Capture", bg=theme.SURFACE,
                 fg=theme.TEXT, font=theme.FONT_TITLE).pack(side=tk.LEFT)
        self.pill = StatusPill(top, theme.SURFACE)
        self.pill.pack(side=tk.RIGHT)
        self.pill.set(record.status)

        content = tk.Frame(self.body, bg=theme.SURFACE)
        content.pack(fill=tk.BOTH, expand=True, pady=(14, 0))

        # straightened factura (or the raw photo while it's not processed yet)
        source = record.thumbnail
        if record.warped_path and os.path.exists(record.warped_path):
            with Image.open(record.warped_path) as img:
                source = img.convert("RGB")
        img = source.copy()
        img.thumbnail((150, 220))
        self._image = ImageTk.PhotoImage(img)
        preview = tk.Frame(content, bg=theme.SURFACE)
        preview.pack(side=tk.LEFT, anchor="n")
        tk.Label(preview, image=self._image, bg=theme.SURFACE_2).pack()
        caption = "Aligned with SIFT" if record.warped_path else "Original photo"
        tk.Label(preview, text=caption, bg=theme.SURFACE, fg=theme.MUTED, font=theme.FONT_SMALL).pack(pady=(4, 0))

        fields = tk.Frame(content, bg=theme.SURFACE)
        fields.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(16, 0))
        customer = factura.get("CustomerInfo") or {}
        rows = [
            ("Date", customer.get("Fecha")),
            ("Name", " ".join(filter(None, [customer.get("Nombre"), customer.get("Apellido")]))),
            ("Hotel", customer.get("Hotel")),
            ("Room", customer.get("NrHabt")),
            ("Payment", factura.get("Payment")),
        ]
        for label, value in rows:
            row = tk.Frame(fields, bg=theme.SURFACE)
            row.pack(fill=tk.X, pady=3)
            tk.Label(row, text=label, bg=theme.SURFACE, fg=theme.MUTED, font=theme.FONT_SMALL,
                     width=8, anchor="w").pack(side=tk.LEFT)
            tk.Label(row, text=value or "—", bg=theme.SURFACE, fg=theme.TEXT, font=theme.FONT_BODY,
                     anchor="w", wraplength=170, justify="left").pack(side=tk.LEFT, fill=tk.X)

        bottom = tk.Frame(self.body, bg=theme.SURFACE)
        bottom.pack(fill=tk.X, side=tk.BOTTOM)

        if record.status == "Done":
            self._summary(bottom, factura.get("TableSummary") or [])
            sheets = {"written": ("✓  Written to Google Sheets", "#4ade80"),
                      "disabled": ("Google Sheets export off (demo mode)", theme.MUTED)}
            text, color = sheets.get(record.sheets, ("", theme.MUTED))
            tk.Label(bottom, text=text, bg=theme.SURFACE, fg=color, font=theme.FONT_SMALL,
                     anchor="w").pack(fill=tk.X, pady=(10, 0))
        else:
            messages = {
                "Pending": "Waiting in the queue…",
                "Processing": "Aligning the factura and reading the handwriting…",
                "No factura": "No factura could be found in this photo.",
                "Error": record.error or "Something went wrong.",
            }
            fg = theme.STATUS_COLORS.get(record.status, theme.STATUS_COLORS["Pending"])[1]
            tk.Label(bottom, text=messages.get(record.status, ""), bg=theme.SURFACE, fg=fg,
                     font=theme.FONT_BODY, wraplength=self.WIDTH - 50, justify="left",
                     anchor="w").pack(fill=tk.X)

    def _summary(self, parent, entries):
        tk.Frame(parent, bg=theme.BORDER, height=1).pack(fill=tk.X, pady=(0, 10))
        tk.Label(parent, text="Extracted line items", bg=theme.SURFACE, fg=theme.MUTED,
                 font=theme.FONT_SMALL, anchor="w").pack(fill=tk.X)
        total = 0.0
        for entry in entries:
            row = tk.Frame(parent, bg=theme.SURFACE_2)
            row.pack(fill=tk.X, pady=3)
            text = entry.get("category", "")
            details = ", ".join(entry.get("details") or [])
            tk.Label(row, text=text, bg=theme.SURFACE_2, fg=theme.TEXT, font=theme.FONT_BODY_BOLD,
                     anchor="w").pack(side=tk.LEFT, padx=(10, 6), pady=6)
            if details:
                tk.Label(row, text=details, bg=theme.SURFACE_2, fg=theme.MUTED, font=theme.FONT_SMALL,
                         anchor="w").pack(side=tk.LEFT, pady=6)
            tk.Label(row, text=entry.get("total", ""), bg=theme.SURFACE_2, fg=theme.TEXT,
                     font=theme.FONT_BODY_BOLD).pack(side=tk.RIGHT, padx=10)
            total += _parse_amount(entry.get("total"))
        row = tk.Frame(parent, bg=theme.SURFACE)
        row.pack(fill=tk.X, pady=(6, 0))
        tk.Label(row, text="Total", bg=theme.SURFACE, fg=theme.TEXT, font=theme.FONT_TITLE).pack(side=tk.LEFT)
        tk.Label(row, text=f"{total:.2f} €".replace(".", ","), bg=theme.SURFACE, fg=theme.ACCENT,
                 font=theme.FONT_TITLE).pack(side=tk.RIGHT)

    def tick(self, dots):
        if self.record is not None and self.record.status == "Processing" and hasattr(self, "pill"):
            try:
                self.pill.set("Processing", dots)
            except tk.TclError:
                pass


def _parse_amount(text):
    if not text:
        return 0.0
    cleaned = "".join(ch for ch in str(text) if ch.isdigit() or ch in ",.-").replace(",", ".")
    try:
        return float(cleaned.strip(".-") or 0)
    except ValueError:
        return 0.0
