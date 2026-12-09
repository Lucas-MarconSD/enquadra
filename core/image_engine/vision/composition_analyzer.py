import logging
import numpy as np
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

class CompositionAnalyzer:
    """
    Analyzes visual elements and suggests optimal crops based on photography rules.
    """
    def __init__(self):
        pass
        
    def analyze(self, faces: List[Dict], subject: Dict) -> Dict:
        """
        Synthesizes detections into a cohesive vision summary.
        """
        vision_data = {
            "face_detected": len(faces) > 0,
            "face_center": None,
            "subject_center": subject.get("center", [0.5, 0.5])
        }
        
        if faces:
            # If multiple faces, we find the bounding box that encompasses all of them
            # or just take the center of mass of all faces. For now, take the largest or average.
            # Let's compute the average center of all faces
            avg_x = sum(f["center"][0] for f in faces) / len(faces)
            avg_y = sum(f["center"][1] for f in faces) / len(faces)
            vision_data["face_center"] = [avg_x, avg_y]
            
        return vision_data

    def get_recommended_crop(self, vision_data: Dict, image_width: int, image_height: int, target_ratio: float) -> Dict:
        """
        Calculates the recommended crop area.
        
        Args:
            vision_data: Output from analyze().
            image_width: Width of the original image in pixels.
            image_height: Height of the original image in pixels.
            target_ratio: Desired width/height ratio (e.g., 0.666 for 10x15 vertical).
            
        Returns:
            Dict with {x, y, width, height} in absolute pixels.
        """
        # Determine the crop size (maximizing area for the given ratio)
        current_ratio = image_width / image_height
        
        effective_ratio = target_ratio
        if (current_ratio >= 1.0 and effective_ratio < 1.0) or (current_ratio < 1.0 and effective_ratio >= 1.0):
            effective_ratio = 1.0 / effective_ratio
            
        if current_ratio > effective_ratio:
            crop_w = int(image_height * effective_ratio)
            crop_h = image_height
        else:
            crop_w = image_width
            crop_h = int(image_width / effective_ratio)
            
        # Determine center point of interest
        poi_x_norm = 0.5
        poi_y_norm = 0.5
        
        if vision_data.get("face_detected") and vision_data.get("face_center"):
            poi_x_norm = vision_data["face_center"][0]
            # Rule of thirds: ideally place the face vertically at the top third (0.33)
            # We pull the crop box so that the face lands around the upper third if possible.
            poi_y_norm = vision_data["face_center"][1]
        else:
            poi_x_norm = vision_data.get("subject_center", [0.5, 0.5])[0]
            poi_y_norm = vision_data.get("subject_center", [0.5, 0.5])[1]
            
        # Calculate ideal top-left corner to center the POI
        # If it's a face, we want the face to be at ~33% of the crop height.
        if vision_data.get("face_detected"):
            ideal_y = (poi_y_norm * image_height) - (crop_h * 0.20)
        else:
            ideal_y = (poi_y_norm * image_height) - (crop_h * 0.5)
            
        ideal_x = (poi_x_norm * image_width) - (crop_w * 0.5)
        
        # Clamp coordinates to ensure the crop box doesn't go outside the image
        crop_x = max(0, min(int(ideal_x), image_width - crop_w))
        crop_y = max(0, min(int(ideal_y), image_height - crop_h))
        
        return {
            "x": crop_x,
            "y": crop_y,
            "width": crop_w,
            "height": crop_h
        }
