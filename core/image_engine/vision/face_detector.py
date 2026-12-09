import os
import logging
import cv2
import numpy as np
from typing import Dict, List

logger = logging.getLogger(__name__)

class FaceDetector:
    """
    Detects faces using OpenCV's Haar Cascade (as a stable fallback to MediaPipe).
    Provides bounding boxes and estimated eye positions.
    """
    def __init__(self, min_detection_confidence: float = 0.5):
        # Load the pre-trained OpenCV face detector
        cascade_path = os.path.join(cv2.data.haarcascades, 'haarcascade_frontalface_default.xml')
        self.face_cascade = cv2.CascadeClassifier(cascade_path)
        
        if self.face_cascade.empty():
            logger.error(f"Failed to load OpenCV face cascade from {cascade_path}.")

    def detect(self, image_np: np.ndarray) -> List[Dict]:
        """
        Analyzes an image and returns a list of detected faces.
        """
        faces = []
        if self.face_cascade.empty():
            return faces
            
        try:
            # OpenCV cascades work best on grayscale images
            gray = cv2.cvtColor(image_np, cv2.COLOR_BGR2GRAY)
            
            # Detect faces
            detections = self.face_cascade.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=5,
                minSize=(30, 30)
            )
            
            h, w = image_np.shape[:2]
            
            for (x, y, box_w, box_h) in detections:
                # Normalize coordinates (0.0 to 1.0)
                norm_x = x / w
                norm_y = y / h
                norm_w = box_w / w
                norm_h = box_h / h
                
                # Estimate eyes position based on standard facial proportions
                # Eyes are typically 1/3 down from the top of the face box
                left_eye = [norm_x + (norm_w * 0.3), norm_y + (norm_h * 0.35)]
                right_eye = [norm_x + (norm_w * 0.7), norm_y + (norm_h * 0.35)]
                
                center_x = norm_x + (norm_w / 2)
                center_y = norm_y + (norm_h / 2)
                
                faces.append({
                    "bbox": [norm_x, norm_y, norm_w, norm_h],
                    "left_eye": left_eye,
                    "right_eye": right_eye,
                    "center": [center_x, center_y]
                })
        except Exception as e:
            logger.error(f"Error detecting faces: {e}", exc_info=True)
            
        return faces

    def close(self):
        """Releases resources (no-op for OpenCV cascades)."""
        pass
