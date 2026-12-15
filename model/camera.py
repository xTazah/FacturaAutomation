import os
import cv2
import numpy as np
from PIL import Image

IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png")


def create_camera(source):
    """Returns a webcam for an integer source ("0", 1, ...) or a photo camera for a file/folder path."""
    if isinstance(source, int) or (isinstance(source, str) and source.strip().isdigit()):
        return Camera(int(source))
    return PhotoCamera(source)


class Camera:
    """Live webcam via OpenCV."""

    is_static = False

    def __init__(self, index=0):
        self.cap = cv2.VideoCapture(index)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)

    def get_frame(self):
        ret, frame = self.cap.read()
        if ret:
            return cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        return None

    def take_photo(self):
        frame = self.get_frame()
        if frame is None:
            raise EnvironmentError("Cannot capture image")
        return frame

    def release(self):
        self.cap.release()


class PhotoCamera:
    """Acts like a camera but shows photos from disk. Handy for demos and for machines without a webcam."""

    is_static = True

    def __init__(self, path):
        if os.path.isdir(path):
            files = sorted(f for f in os.listdir(path) if f.lower().endswith(IMAGE_EXTENSIONS))
            self.paths = [os.path.join(path, f) for f in files]
        else:
            self.paths = [path]
        if not self.paths:
            raise FileNotFoundError(f"No images found in '{path}'")
        self.index = 0
        self._cache = {}

    @property
    def label(self):
        return f"Sample {self.index + 1}/{len(self.paths)}"

    def next(self, step=1):
        self.index = (self.index + step) % len(self.paths)

    def get_frame(self):
        path = self.paths[self.index]
        if path not in self._cache:
            with Image.open(path) as img:
                self._cache[path] = np.array(img.convert("RGB"))
        return self._cache[path]

    def take_photo(self):
        return self.get_frame().copy()

    def release(self):
        pass
