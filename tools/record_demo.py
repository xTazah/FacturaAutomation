"""Records a demo GIF of the app: capture a sample factura, then watch it get processed.

Usage (from the repo root):
    python tools/record_demo.py [--out demo.gif] [--photos demo]

Runs on a fresh, temporary gallery and never writes to Google Sheets.
"""
import argparse
import os
import shutil
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageGrab  # noqa: E402

from app import App  # noqa: E402
from model.settings_manager import SettingsManager  # noqa: E402

FPS = 10


class Recorder(threading.Thread):
    def __init__(self, bbox):
        super().__init__(daemon=True)
        self.bbox = bbox
        self.frames = []
        self.running = threading.Event()
        self.running.set()

    def run(self):
        interval = 1 / FPS
        while self.running.is_set():
            start = time.time()
            self.frames.append(ImageGrab.grab(bbox=self.bbox, all_screens=True))
            time.sleep(max(0, interval - (time.time() - start)))

    def stop(self):
        self.running.clear()
        self.join()


def save_gif(frames, path, width):
    scaled = []
    for frame in frames:
        frame = frame.convert("RGB")
        h = int(frame.height * width / frame.width)
        scaled.append(frame.resize((width, h), Image.LANCZOS))
    # one shared palette (sampled across the whole recording) keeps colors stable and the file small
    samples = scaled[:: max(1, len(scaled) // 6)]
    sheet = Image.new("RGB", (width, sum(f.height for f in samples)))
    y = 0
    for f in samples:
        sheet.paste(f, (0, y))
        y += f.height
    palette = sheet.quantize(colors=256, method=Image.Quantize.MEDIANCUT)
    quantized = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in scaled]
    quantized[0].save(path, save_all=True, append_images=quantized[1:], duration=int(1000 / FPS),
                      loop=0, optimize=True, disposal=1)
    print(f"Saved {path} ({len(quantized)} frames, {os.path.getsize(path) / 1e6:.1f} MB)")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="demo.gif")
    parser.add_argument("--photos", default="demo")
    parser.add_argument("--width", type=int, default=960)
    parser.add_argument("--timeout", type=float, default=90)
    args = parser.parse_args()

    gallery_dir = os.path.join("demo_run", "captured_images")
    shutil.rmtree("demo_run", ignore_errors=True)
    os.makedirs(gallery_dir)

    settings = SettingsManager(overrides={"camera_source": args.photos, "google_sheets_enabled": False})
    app = App(settings_manager=settings, gallery_dir=gallery_dir)
    root, main_screen = app.root, app.main_screen
    root.attributes("-topmost", True)
    root.update()

    state = {"recorder": None, "start": None}

    def camera():
        return main_screen.screens["camera"]

    def start_recording():
        root.update_idletasks()
        x, y = root.winfo_rootx(), root.winfo_rooty()
        bbox = (x, y, x + root.winfo_width(), y + root.winfo_height())
        state["recorder"] = Recorder(bbox)
        state["recorder"].start()
        state["start"] = time.time()

    def finish():
        state["recorder"].stop()
        frames = state["recorder"].frames
        app.close()
        save_gif(frames, args.out, args.width)

    def wait_until_done():
        records = app.gallery.all_records()
        done = records and all(r.status not in ("Pending", "Processing") for r in records)
        if done:
            root.after(3500, finish)
        elif time.time() - state["start"] > args.timeout:
            print("Timed out waiting for processing")
            finish()
        else:
            root.after(200, wait_until_done)

    # timeline (ms after start)
    steps = [
        (600, start_recording),
        (2400, lambda: camera().take_photo()),
        (3600, lambda: main_screen.show_screen("gallery")),
        (3800, wait_until_done),
    ]
    for delay, action in steps:
        root.after(delay, action)
    root.mainloop()


if __name__ == "__main__":
    main()
