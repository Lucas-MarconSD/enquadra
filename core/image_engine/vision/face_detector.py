import logging
import os
from typing import Dict, List, Tuple

import cv2
import numpy as np

logger = logging.getLogger(__name__)


def _iou(box_a: Tuple[int, int, int, int], box_b: Tuple[int, int, int, int]) -> float:
    ax, ay, aw, ah = box_a
    bx, by, bw, bh = box_b
    x1 = max(ax, bx)
    y1 = max(ay, by)
    x2 = min(ax + aw, bx + bw)
    y2 = min(ay + ah, by + bh)
    inter = max(0, x2 - x1) * max(0, y2 - y1)
    if inter == 0:
        return 0.0
    union = aw * ah + bw * bh - inter
    return inter / union if union > 0 else 0.0


class FaceDetector:
    """
    Detects frontal and profile faces plus eye positions using OpenCV Haar Cascades.
    """

    def __init__(self, min_detection_confidence: float = 0.5):
        cascades_dir = cv2.data.haarcascades
        self.face_cascade = cv2.CascadeClassifier(
            os.path.join(cascades_dir, "haarcascade_frontalface_default.xml")
        )
        self.profile_cascade = cv2.CascadeClassifier(
            os.path.join(cascades_dir, "haarcascade_profileface.xml")
        )
        self.eye_cascade = cv2.CascadeClassifier(
            os.path.join(cascades_dir, "haarcascade_eye.xml")
        )

        if self.face_cascade.empty():
            logger.error("Failed to load OpenCV frontal face cascade.")

    def _detect_raw_boxes(self, gray: np.ndarray, w: int, h: int) -> List[Tuple[int, int, int, int]]:
        min_dim = max(24, min(w, h) // 25)
        boxes: List[Tuple[int, int, int, int]] = []

        if not self.face_cascade.empty():
            frontal = self.face_cascade.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=5,
                minSize=(min_dim, min_dim),
            )
            for (x, y, bw, bh) in frontal:
                boxes.append((int(x), int(y), int(bw), int(bh)))

        if not self.profile_cascade.empty():
            profile_left = self.profile_cascade.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=5,
                minSize=(min_dim, min_dim),
            )
            for (x, y, bw, bh) in profile_left:
                cand = (int(x), int(y), int(bw), int(bh))
                if not any(_iou(cand, existing) > 0.35 for existing in boxes):
                    boxes.append(cand)

            flipped = cv2.flip(gray, 1)
            profile_right = self.profile_cascade.detectMultiScale(
                flipped,
                scaleFactor=1.1,
                minNeighbors=5,
                minSize=(min_dim, min_dim),
            )
            for (x, y, bw, bh) in profile_right:
                orig_x = w - int(x) - int(bw)
                cand = (orig_x, int(y), int(bw), int(bh))
                if not any(_iou(cand, existing) > 0.35 for existing in boxes):
                    boxes.append(cand)

        return boxes

    def detect(self, image_np: np.ndarray) -> List[Dict]:
        """
        Analyzes an image and returns a list of detected faces with normalized
        bounding box, center and eye coordinates.
        """
        faces: List[Dict] = []
        if self.face_cascade.empty() or image_np is None or image_np.size == 0:
            return faces

        try:
            gray = cv2.cvtColor(image_np, cv2.COLOR_BGR2GRAY)
            gray = cv2.equalizeHist(gray)
            h, w = image_np.shape[:2]
            if w == 0 or h == 0:
                return faces

            for (x, y, box_w, box_h) in self._detect_raw_boxes(gray, w, h):
                norm_x = x / w
                norm_y = y / h
                norm_w = box_w / w
                norm_h = box_h / h

                left_eye = [norm_x + (norm_w * 0.3), norm_y + (norm_h * 0.35)]
                right_eye = [norm_x + (norm_w * 0.7), norm_y + (norm_h * 0.35)]
                eyes_detected = False

                if not self.eye_cascade.empty() and box_w >= 30 and box_h >= 30:
                    upper_h = max(1, int(box_h * 0.6))
                    roi = gray[y : y + upper_h, x : x + box_w]
                    eye_min = max(8, box_w // 10)
                    detected_eyes = self.eye_cascade.detectMultiScale(
                        roi,
                        scaleFactor=1.1,
                        minNeighbors=4,
                        minSize=(eye_min, eye_min),
                    )
                    if len(detected_eyes) >= 2:
                        sorted_eyes = sorted(detected_eyes, key=lambda e: e[0])
                        ex1, ey1, ew1, eh1 = sorted_eyes[0]
                        ex2, ey2, ew2, eh2 = sorted_eyes[-1]
                        left_eye = [(x + ex1 + ew1 / 2) / w, (y + ey1 + eh1 / 2) / h]
                        right_eye = [(x + ex2 + ew2 / 2) / w, (y + ey2 + eh2 / 2) / h]
                        eyes_detected = True

                faces.append({
                    "bbox": [norm_x, norm_y, norm_w, norm_h],
                    "left_eye": left_eye,
                    "right_eye": right_eye,
                    "eyes_detected": eyes_detected,
                    "center": [norm_x + (norm_w / 2), norm_y + (norm_h / 2)],
                })
        except Exception as e:
            logger.error(f"Error detecting faces: {e}", exc_info=True)

        return faces

    def close(self):
        """Releases resources (no-op for OpenCV cascades)."""
        pass
