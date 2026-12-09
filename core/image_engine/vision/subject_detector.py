import logging
from typing import Dict

import cv2
import numpy as np

logger = logging.getLogger(__name__)


class SubjectDetector:
    """
    Detects the main subject of an image using OpenCV saliency and edge energy.
    Returns both the normalized centroid and bounding box of the salient region
    so the composition analyzer can distinguish active subjects from empty space.
    """

    def __init__(self):
        try:
            self.saliency_algo = cv2.saliency.StaticSaliencySpectralResidual_create()
            self.has_saliency = True
        except AttributeError:
            logger.warning("cv2.saliency not available. Using edge/gradient fallback.")
            self.has_saliency = False

    def detect(self, image_np: np.ndarray) -> Dict:
        """
        Detects the main subject and returns normalized center and bbox.
        """
        if image_np is None or image_np.size == 0:
            return {"center": [0.5, 0.5], "bbox": None, "has_subject": False}

        try:
            h, w = image_np.shape[:2]
            if w == 0 or h == 0:
                return {"center": [0.5, 0.5], "bbox": None, "has_subject": False}

            scale = 256.0 / max(w, h)
            small_img = cv2.resize(image_np, (0, 0), fx=scale, fy=scale)
            sh, sw = small_img.shape[:2]

            # Combina saliência espectral (quando disponível) com energia de bordas (Sobel)
            # para identificar elementos relevantes mesmo sobre fundos limpos/vazios.
            gray = cv2.cvtColor(small_img, cv2.COLOR_BGR2GRAY)
            gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
            gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
            edge_mag = cv2.magnitude(gx, gy)
            edge_norm = cv2.normalize(edge_mag, None, 0, 255, cv2.NORM_MINMAX).astype("uint8")
            edge_blur = cv2.GaussianBlur(edge_norm, (11, 11), 0)

            combined = edge_blur
            if self.has_saliency:
                success, saliency_map = self.saliency_algo.computeSaliency(small_img)
                if success:
                    sal_u8 = (saliency_map * 255).astype("uint8")
                    combined = cv2.addWeighted(sal_u8, 0.6, edge_blur, 0.4, 0)

            _, thresh_map = cv2.threshold(
                combined, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU
            )

            # Remove pequenos ruídos isolados
            kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
            cleaned = cv2.morphologyEx(thresh_map, cv2.MORPH_CLOSE, kernel)

            contours, _ = cv2.findContours(
                cleaned, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
            )
            min_area = (sw * sh) * 0.005
            sig_contours = [c for c in contours if cv2.contourArea(c) >= min_area]

            M = cv2.moments(cleaned)
            if M["m00"] > 0 and sig_contours:
                cX = M["m10"] / M["m00"]
                cY = M["m01"] / M["m00"]

                xs, ys, x2s, y2s = [], [], [], []
                for c in sig_contours:
                    cx, cy, cw, ch = cv2.boundingRect(c)
                    xs.append(cx)
                    ys.append(cy)
                    x2s.append(cx + cw)
                    y2s.append(cy + ch)

                bx, by = min(xs), min(ys)
                bw, bh = max(x2s) - bx, max(y2s) - by

                return {
                    "center": [cX / sw, cY / sh],
                    "bbox": [bx / sw, by / sh, bw / sw, bh / sh],
                    "has_subject": True,
                }
        except Exception as e:
            logger.error(f"Error in SubjectDetector: {e}")

        return {"center": [0.5, 0.5], "bbox": None, "has_subject": False}
