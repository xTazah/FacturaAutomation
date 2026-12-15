import json
import os
import threading
import time
from dataclasses import dataclass, field
from queue import Queue

from PIL import Image, PngImagePlugin
from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

from model.image_processor import ImageProcessorThread

# statuses an image goes through
PENDING = "Pending"
PROCESSING = "Processing"
DONE = "Done"
NO_FACTURA = "No factura"
ERROR = "Error"


@dataclass
class Record:
    path: str
    thumbnail: Image.Image
    status: str = PENDING
    factura: dict | None = None
    warped_path: str | None = None
    error: str | None = None
    sheets: str | None = None
    created: float = field(default_factory=time.time)


class Gallery:
    """Owns the captured images on disk, their processing status and the background processor.

    All changes are announced through `ui_events` (a thread-safe queue) so the Tk thread can
    pick them up without touching widgets from worker threads.
    """

    def __init__(self, settings_manager, directory="captured_images"):
        self.directory = directory
        self.processed_directory = os.path.join(directory, "processed")
        os.makedirs(self.processed_directory, exist_ok=True)

        self.lock = threading.Lock()
        self.records: dict[str, Record] = {}
        self.ui_events: Queue = Queue()
        self.next_number = self._highest_image_number() + 1

        self.image_queue: Queue = Queue()
        self._load_existing()

        self.shutdown_event = threading.Event()
        self.processor_thread = ImageProcessorThread(self, settings_manager, self.shutdown_event)
        self.processor_thread.start()

        self.observer = Observer()
        self.observer.schedule(GalleryEventHandler(self._on_folder_change), directory, recursive=False)
        self.observer.start()

    # ------------------------------------------------------------------ disk
    def _highest_image_number(self):
        numbers = []
        for f in os.listdir(self.directory):
            if f.startswith("image_") and f.endswith(".png"):
                try:
                    numbers.append(int(f.split("_")[1]))
                except (IndexError, ValueError):
                    pass
        return max(numbers, default=0)

    def _load_existing(self):
        files = sorted(
            (f for f in os.listdir(self.directory) if f.endswith(".png")),
            key=lambda f: os.path.getmtime(os.path.join(self.directory, f)),
        )
        for f in files:
            record = self._read_record(os.path.join(self.directory, f))
            if record is None:
                continue
            # the app was closed while this image was being processed: try again
            if record.status in (PENDING, PROCESSING):
                record.status = PENDING
                self.image_queue.put(record.path)
            self.records[record.path] = record

    def _read_record(self, path):
        try:
            with Image.open(path) as img:
                info = dict(img.info)
                thumbnail = img.convert("RGB")
                thumbnail.thumbnail((480, 480))
        except Exception:
            print(f"Warning: could not load image file {path}")
            return None

        factura = info.get("factura_json")
        warped = os.path.join(self.processed_directory, os.path.basename(path))
        return Record(
            path=path,
            thumbnail=thumbnail,
            status=info.get("status", PENDING),
            factura=json.loads(factura) if factura else None,
            warped_path=warped if os.path.exists(warped) else None,
            error=info.get("error"),
            sheets=info.get("sheets"),
            created=os.path.getmtime(path),
        )

    def save_image(self, frame):
        """Stores a captured frame and queues it for processing."""
        path = os.path.join(self.directory, f"image_{self.next_number}_.png")
        self.next_number += 1

        image = Image.fromarray(frame)
        thumbnail = image.copy()
        thumbnail.thumbnail((480, 480))
        # register before writing so the folder watcher doesn't treat it as an external file
        with self.lock:
            self.records[path] = Record(path=path, thumbnail=thumbnail)

        metadata = PngImagePlugin.PngInfo()
        metadata.add_text("status", PENDING)
        image.save(path, "PNG", pnginfo=metadata)
        self.ui_events.put(("added", path))
        self.image_queue.put(path)
        return path

    def persist(self, record: Record):
        """Writes the record's state into the PNG metadata so it survives restarts."""
        metadata = PngImagePlugin.PngInfo()
        metadata.add_text("status", record.status)
        if record.factura is not None:
            metadata.add_text("factura_json", json.dumps(record.factura))
        if record.error:
            metadata.add_text("error", record.error)
        if record.sheets:
            metadata.add_text("sheets", record.sheets)
        with Image.open(record.path) as img:
            img.load()
            img.save(record.path, "PNG", pnginfo=metadata)

    # ------------------------------------------------------------- records
    def update(self, path, **changes):
        """Called from the processor thread."""
        with self.lock:
            record = self.records.get(path)
            if record is None:
                return
            for key, value in changes.items():
                setattr(record, key, value)
        self.ui_events.put(("updated", path))

    def get(self, path):
        with self.lock:
            return self.records.get(path)

    def all_records(self):
        with self.lock:
            return sorted(self.records.values(), key=lambda r: r.created)

    def queue_size(self):
        with self.lock:
            return sum(r.status in (PENDING, PROCESSING) for r in self.records.values())

    # ------------------------------------------------------------ watchdog
    def _on_folder_change(self, event):
        path = os.path.normpath(event.src_path)

        def known():
            with self.lock:
                return {os.path.normpath(p): p for p in self.records}

        if event.event_type == "created" and path not in known():
            time.sleep(1)  # watchdog fires before the file is fully written
            if path in known():
                return
            record = self._read_record(event.src_path)
            if record is not None:
                with self.lock:
                    self.records[record.path] = record
                self.ui_events.put(("added", record.path))
                if record.status == PENDING:
                    self.image_queue.put(record.path)
        elif event.event_type == "deleted" and path in known():
            original = known()[path]
            with self.lock:
                self.records.pop(original, None)
            self.ui_events.put(("deleted", original))

    def shutdown(self):
        self.shutdown_event.set()
        self.observer.stop()
        self.processor_thread.join(5)


class GalleryEventHandler(FileSystemEventHandler):
    def __init__(self, callback):
        super().__init__()
        self.callback = callback

    def on_created(self, event):
        if not event.is_directory and event.src_path.endswith(".png"):
            self.callback(event)

    def on_deleted(self, event):
        if not event.is_directory and event.src_path.endswith(".png"):
            self.callback(event)
