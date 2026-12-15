import ctypes
import sys
import tkinter as tk

from model.camera import create_camera
from model.gallery import Gallery
from model.settings_manager import SettingsManager
from ui.main_screen import MainScreen


def enable_dpi_awareness():
    """Crisp rendering on scaled Windows displays."""
    if sys.platform == "win32":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass


class App:
    def __init__(self, settings_manager=None, gallery_dir="captured_images"):
        enable_dpi_awareness()
        self.settings_manager = settings_manager or SettingsManager()
        self.camera = create_camera(self.settings_manager.get("camera_source", "0"))
        self.gallery = Gallery(self.settings_manager, gallery_dir)

        self.root = tk.Tk()
        self.root.tk.call("tk", "scaling", 1.33)
        self.root.resizable(False, False)
        width = self.settings_manager.get("window_width", 1280)
        height = self.settings_manager.get("window_height", 720)
        self.root.geometry(f"{width}x{height}")
        self.root.title("Factura Automation")
        self.root.protocol("WM_DELETE_WINDOW", self.close)

        self.main_screen = MainScreen(self.root, self.settings_manager, self.camera, self.gallery)

    def close(self):
        self.gallery.shutdown()
        self.camera.release()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    App().run()
