import base64
import json
import os
import threading
from io import BytesIO
from queue import Empty

import cv2
import dotenv
import numpy as np
from PIL import Image

from model.ai.response_format import Factura
from utils.exceptions import NoFacturaFoundException

dotenv.load_dotenv()

SYSTEM_PROMPT_PATH = os.path.join("model", "ai", "system_prompt.txt")
TEMPLATE_PATH = os.path.join("utils", "blank_factura.png")


class ImageProcessorThread(threading.Thread):
    """Takes captured images from the queue, straightens the factura, extracts it with an LLM
    and (optionally) writes it to Google Sheets."""

    def __init__(self, gallery, settings_manager, shutdown_event):
        super().__init__(daemon=True)  # terminate with main program
        self.gallery = gallery
        self.settings_manager = settings_manager
        self.shutdown_event = shutdown_event

        self.sift = cv2.SIFT_create()
        FLANN_INDEX_KDTREE = 1
        self.flann = cv2.FlannBasedMatcher(dict(algorithm=FLANN_INDEX_KDTREE, trees=5), dict(checks=50))

        self.template_img = cv2.cvtColor(cv2.imread(TEMPLATE_PATH), cv2.COLOR_BGR2GRAY)
        self.template_keypoints, self.template_descriptors = self.sift.detectAndCompute(self.template_img, None)

        self._openai = None
        self._sheets = None

    # --------------------------------------------------------------- loop
    def run(self):
        while not self.shutdown_event.is_set():
            try:
                image_path = self.gallery.image_queue.get(timeout=0.5)
            except Empty:
                continue
            try:
                self.process_image(image_path)
            finally:
                self.gallery.image_queue.task_done()

    def process_image(self, image_path):
        from model.gallery import PROCESSING, DONE, NO_FACTURA, ERROR

        self.gallery.update(image_path, status=PROCESSING, error=None)
        try:
            with Image.open(image_path) as img:
                img = img.convert("RGB")

            warped = self.preprocess_image(img)
            warped_path = os.path.join(self.gallery.processed_directory, os.path.basename(image_path))
            warped.save(warped_path)
            self.gallery.update(image_path, warped_path=warped_path)

            factura = self.send_to_openai(self.crop_for_ai(warped))
            self.gallery.update(image_path, factura=factura.model_dump(mode="json"))

            if self.settings_manager.get("google_sheets_enabled", False):
                self.sheets.insert_factura_to_sheet(factura)
                sheets = "written"
            else:
                sheets = "disabled"
            self.gallery.update(image_path, status=DONE, sheets=sheets)

        except NoFacturaFoundException:
            self.gallery.update(image_path, status=NO_FACTURA)
        except Exception as e:
            print(f"Error processing {image_path}: {e}")
            self.gallery.update(image_path, status=ERROR, error=self._short_error(e))

        record = self.gallery.get(image_path)
        if record is not None:
            self.gallery.persist(record)
        print(f"Processed image: {image_path}")

    @staticmethod
    def _short_error(e):
        message = getattr(e, "message", None) or str(e)
        return message.splitlines()[0][:160]

    # -------------------------------------------------------- preprocessing
    def preprocess_image(self, img, threshold: float = 0.7, target_height: int = 1200):
        """Locates the factura in the photo and returns it straightened to the template's 3:4 shape.

        Raises NoFacturaFoundException if the template can't be matched.
        """
        img_gray = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2GRAY)

        # SIFT is scale invariant, large photos only cost time
        scale = min(1.0, 1600 / max(img_gray.shape))
        small = cv2.resize(img_gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        img_keypoints, image_descriptors = self.sift.detectAndCompute(small, None)
        if image_descriptors is None or len(image_descriptors) < 2:
            raise NoFacturaFoundException("No features found in the image.")

        matches = self.flann.knnMatch(image_descriptors, self.template_descriptors, k=2)
        good_matches = [m for m, n in (p for p in matches if len(p) == 2) if m.distance < threshold * n.distance]

        MIN_MATCH_COUNT = 10
        if len(good_matches) <= MIN_MATCH_COUNT:
            raise NoFacturaFoundException("No factura found in the image.")

        src_pts = np.float32([self.template_keypoints[m.trainIdx].pt for m in good_matches]).reshape(-1, 1, 2)
        dst_pts = np.float32([img_keypoints[m.queryIdx].pt for m in good_matches]).reshape(-1, 1, 2) / scale

        M, _ = cv2.findHomography(src_pts, dst_pts, cv2.RANSAC, 5.0)
        if M is None:
            raise NoFacturaFoundException("Could not align the factura.")

        h, w = self.template_img.shape
        corners = cv2.perspectiveTransform(np.float32([[0, 0], [0, h], [w, h], [w, 0]]).reshape(-1, 1, 2), M)

        target_width = int(target_height * 3 / 4)
        target = np.float32([[0, 0], [0, target_height], [target_width, target_height], [target_width, 0]])
        M_warp = cv2.getPerspectiveTransform(corners, target)
        warped = cv2.warpPerspective(np.array(img), M_warp, (target_width, target_height))
        return Image.fromarray(warped)

    @staticmethod
    def crop_for_ai(warped):
        """Drops the logo header and the footer; vision tokens are expensive."""
        w, h = warped.size
        return warped.crop((0, int(h * 125 / 600), w, int(h * (600 - 175) / 600)))

    # ------------------------------------------------------------------ AI
    @property
    def openai(self):
        if self._openai is None:
            from openai import OpenAI
            self._openai = OpenAI()
        return self._openai

    @property
    def sheets(self):
        if self._sheets is None:
            from model.google_sheets_manager import GoogleSheetsManager
            self._sheets = GoogleSheetsManager()
        return self._sheets

    @staticmethod
    def encode_image(img):
        buffered = BytesIO()
        img.save(buffered, format="PNG")
        return base64.b64encode(buffered.getvalue()).decode("utf-8")

    def send_to_openai(self, cropped_image) -> Factura:
        with open(SYSTEM_PROMPT_PATH, "r", encoding="utf-8") as file:
            system_prompt = file.read()

        response = self.openai.chat.completions.create(
            model=self.settings_manager.get("openai_model", "gpt-4.1-mini"),
            messages=[
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/png;base64,{self.encode_image(cropped_image)}"},
                        }
                    ],
                },
            ],
            temperature=0,
            max_tokens=2048,
            response_format={
                "type": "json_schema",
                "json_schema": {"name": "factura", "schema": Factura.model_json_schema()},
            },
        )
        content = json.loads(response.choices[0].message.content)
        return Factura(**content)
