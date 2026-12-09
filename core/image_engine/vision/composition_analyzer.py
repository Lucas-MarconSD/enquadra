import logging
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

VISION_VERSION = 2


class CompositionAnalyzer:
    """
    Analyzes detected faces, eyes and salient regions to compute an intelligent
    crop rectangle that preserves people, heads and off-center compositions.
    """

    def __init__(self):
        pass

    def analyze(self, faces: List[Dict], subject: Dict) -> Dict:
        """
        Synthesizes face and subject detections into a cohesive vision summary.
        """
        subject_center = subject.get("center", [0.5, 0.5]) if subject else [0.5, 0.5]
        subject_bbox = subject.get("bbox") if subject else None

        vision_data: Dict = {
            "version": VISION_VERSION,
            "face_detected": len(faces) > 0,
            "face_count": len(faces),
            "face_center": None,
            "eye_y": None,
            "faces_bbox": None,
            "subject_center": subject_center,
            "subject_bbox": subject_bbox,
        }

        if faces:
            avg_x = sum(f["center"][0] for f in faces) / len(faces)
            avg_y = sum(f["center"][1] for f in faces) / len(faces)
            vision_data["face_center"] = [avg_x, avg_y]

            eye_ys = []
            for f in faces:
                if "left_eye" in f and "right_eye" in f:
                    eye_ys.append((f["left_eye"][1] + f["right_eye"][1]) / 2.0)
            if eye_ys:
                vision_data["eye_y"] = sum(eye_ys) / len(eye_ys)

            bboxes = [f["bbox"] for f in faces if "bbox" in f and f["bbox"]]
            if bboxes:
                min_x = min(b[0] for b in bboxes)
                min_y = min(b[1] for b in bboxes)
                max_x = max(b[0] + b[2] for b in bboxes)
                max_y = max(b[1] + b[3] for b in bboxes)
                avg_face_h = sum(b[3] for b in bboxes) / len(bboxes)
                avg_face_w = sum(b[2] for b in bboxes) / len(bboxes)

                # Margem de proteção acima da cabeça (cabelo/testa) e abaixo do queixo
                pad_top = avg_face_h * 0.35
                pad_bottom = avg_face_h * 0.25
                pad_side = avg_face_w * 0.15

                fx0 = max(0.0, min_x - pad_side)
                fy0 = max(0.0, min_y - pad_top)
                fx1 = min(1.0, max_x + pad_side)
                fy1 = min(1.0, max_y + pad_bottom)
                vision_data["faces_bbox"] = [fx0, fy0, fx1 - fx0, fy1 - fy0]

        return vision_data

    @staticmethod
    def _contain_interval(
        ideal_start: float,
        crop_len: int,
        limit: int,
        box_start: float,
        box_end: float,
    ) -> int:
        """
        Adjusts `ideal_start` minimally so [start, start + crop_len] stays inside
        [0, limit] and contains [box_start, box_end] whenever possible.
        """
        start = ideal_start
        box_len = box_end - box_start
        if box_len <= crop_len:
            if box_start < start:
                start = box_start
            if box_end > start + crop_len:
                start = box_end - crop_len
        else:
            # Se a região protegida exceder o recorte, prioriza o início (ex.: topo da cabeça).
            start = box_start
        return max(0, min(int(round(start)), limit - crop_len))

    @staticmethod
    def _effective_ratio(
        image_width: int,
        image_height: int,
        target_ratio: float,
        orientation: str,
    ) -> float:
        orient = (orientation or "Auto").lower()
        short_long = min(target_ratio, 1.0 / target_ratio) if target_ratio > 0 else 1.0
        long_short = max(target_ratio, 1.0 / target_ratio) if target_ratio > 0 else 1.0
        if "retrato" in orient:
            return short_long
        if "paisagem" in orient:
            return long_short
        current_ratio = image_width / image_height
        if (current_ratio >= 1.0 and target_ratio < 1.0) or (
            current_ratio < 1.0 and target_ratio >= 1.0
        ):
            return 1.0 / target_ratio
        return target_ratio

    def get_recommended_crop(
        self,
        vision_data: Dict,
        image_width: int,
        image_height: int,
        target_ratio: float,
        orientation: str = "Auto",
    ) -> Dict:
        """
        Calculates the recommended crop area ({x, y, width, height} in pixels).
        Preserves off-center subjects, multiple faces and head headroom.
        """
        if image_width <= 0 or image_height <= 0 or target_ratio <= 0:
            return {"x": 0, "y": 0, "width": max(1, image_width), "height": max(1, image_height)}

        current_ratio = image_width / image_height
        effective_ratio = self._effective_ratio(
            image_width, image_height, target_ratio, orientation
        )

        if current_ratio > effective_ratio:
            crop_w = max(1, min(image_width, int(round(image_height * effective_ratio))))
            crop_h = image_height
        else:
            crop_w = image_width
            crop_h = max(1, min(image_height, int(round(image_width / effective_ratio))))

        face_detected = bool(vision_data.get("face_detected"))
        faces_bbox = vision_data.get("faces_bbox")
        subject_bbox = vision_data.get("subject_bbox")

        if face_detected and vision_data.get("face_center"):
            poi_x_norm, poi_y_norm = vision_data["face_center"]
            anchor_y_norm = vision_data.get("eye_y") if vision_data.get("eye_y") is not None else poi_y_norm
            # Com bbox completo (fluxo real), alinha os olhos/rosto ~25% abaixo do topo;
            # sem bbox (compatibilidade unitária simples), usa 0.20 sobre face_center.
            y_ratio = 0.25 if faces_bbox else 0.20
            ideal_x = (poi_x_norm * image_width) - (crop_w * 0.5)
            ideal_y = (anchor_y_norm * image_height) - (crop_h * y_ratio)

            if faces_bbox:
                bx0 = faces_bbox[0] * image_width
                by0 = faces_bbox[1] * image_height
                bx1 = (faces_bbox[0] + faces_bbox[2]) * image_width
                by1 = (faces_bbox[1] + faces_bbox[3]) * image_height
                crop_x = self._contain_interval(ideal_x, crop_w, image_width, bx0, bx1)
                crop_y = self._contain_interval(ideal_y, crop_h, image_height, by0, by1)
            else:
                crop_x = max(0, min(int(ideal_x), image_width - crop_w))
                crop_y = max(0, min(int(ideal_y), image_height - crop_h))
        else:
            subject_center = vision_data.get("subject_center", [0.5, 0.5])
            poi_x_norm, poi_y_norm = subject_center[0], subject_center[1]
            ideal_x = (poi_x_norm * image_width) - (crop_w * 0.5)
            ideal_y = (poi_y_norm * image_height) - (crop_h * 0.5)

            if subject_bbox:
                bx0 = subject_bbox[0] * image_width
                by0 = subject_bbox[1] * image_height
                bx1 = (subject_bbox[0] + subject_bbox[2]) * image_width
                by1 = (subject_bbox[1] + subject_bbox[3]) * image_height
                crop_x = self._contain_interval(ideal_x, crop_w, image_width, bx0, bx1)
                crop_y = self._contain_interval(ideal_y, crop_h, image_height, by0, by1)
            else:
                crop_x = max(0, min(int(ideal_x), image_width - crop_w))
                crop_y = max(0, min(int(ideal_y), image_height - crop_h))

        return {
            "x": crop_x,
            "y": crop_y,
            "width": crop_w,
            "height": crop_h,
        }
