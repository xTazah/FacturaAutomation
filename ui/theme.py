"""Colors, fonts and small drawing helpers shared by all screens."""

BG = "#0f1115"
SURFACE = "#171a21"
SURFACE_2 = "#1f232c"
BORDER = "#2a2f3a"
TEXT = "#e8eaf0"
MUTED = "#8b93a7"
ACCENT = "#4f8cff"
ACCENT_DARK = "#2f5fc0"

STATUS_COLORS = {
    "Pending": ("#374151", "#d1d5db"),
    "Processing": ("#3a2e10", "#fbbf24"),
    "Done": ("#0f3020", "#4ade80"),
    "No factura": ("#3a1414", "#f87171"),
    "Error": ("#3a1414", "#f87171"),
}

FONT = "Segoe UI"
FONT_SMALL = (FONT, 9)
FONT_BODY = (FONT, 10)
FONT_BODY_BOLD = (FONT, 10, "bold")
FONT_TITLE = (FONT, 13, "bold")
FONT_HEADING = (FONT, 18, "bold")
FONT_MONO = ("Cascadia Mono", 10)


def round_rect(canvas, x1, y1, x2, y2, r=12, **kwargs):
    """Draws a rounded rectangle on a canvas (Tk has no native one)."""
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    points = [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
        x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, **kwargs)


def fit(size, box):
    """Largest size with the aspect ratio of `size` that fits into `box`."""
    w, h = size
    bw, bh = box
    scale = min(bw / w, bh / h)
    return max(1, int(w * scale)), max(1, int(h * scale))
