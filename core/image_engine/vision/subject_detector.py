import logging
import cv2
import numpy as np
from typing import Dict, Optional

logger = logging.getLogger(__name__)

class SubjectDetector:
    """
    Detects the main subject of an image using OpenCV saliency algorithms.
    This acts as a fallback when no faces are detected, and prepares the architecture
    for future Deep Learning (YOLO/ONNX) integrations.
    """
    def __init__(self):
        # We use Spectral Residual static saliency because it's fast and available in opencv-contrib
        try:
            self.saliency_algo = cv2.saliency.StaticSaliencySpectralResidual_create()
            self.has_saliency = True
        except AttributeError:
            logger.warning("cv2.saliency not available. Using geometric center fallback.")
            self.has_saliency = False

    def detect(self, image_np: np.ndarray) -> Dict:
        """
        Detects the main subject and returns its center.
        
        Args:
            image_np: OpenCV BGR image (NumPy array).
            
        Returns:
            Dictionary containing:
              - 'center': [x, y] in normalized coordinates (0.0 to 1.0)
        """
        if not self.has_saliency:
            return {"center": [0.5, 0.5]}
            
        try:
            # Resize image for faster saliency computation
            h, w = image_np.shape[:2]
            scale = 256.0 / max(w, h)
            small_img = cv2.resize(image_np, (0, 0), fx=scale, fy=scale)
            
            success, saliency_map = self.saliency_algo.computeSaliency(small_img)
            
            if success:
                # Find the center of mass of the saliency map
                saliency_map = (saliency_map * 255).astype("uint8")
                # Threshold to keep only strong salient regions
                _, threshMap = cv2.threshold(saliency_map, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
                
                # Calculate moments to find the centroid
                M = cv2.moments(threshMap)
                if M["m00"] != 0:
                    cX = int(M["m10"] / M["m00"])
                    cY = int(M["m01"] / M["m00"])
                    
                    # Convert back to normalized coordinates
                    norm_x = cX / small_img.shape[1]
                    norm_y = cY / small_img.shape[0]
                    return {"center": [norm_x, norm_y]}
        except Exception as e:
            logger.error(f"Error in SubjectDetector: {e}")
            
        # Fallback to geometric center
        return {"center": [0.5, 0.5]}
