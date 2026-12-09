import math
from typing import Tuple
from core.image_quality.quality_result import QualityLevel, QualityResult

class QualityAnalyzer:
    """Analyzes if an image's resolution is sufficient for a specific print size."""
    
    WARNING_THRESHOLD = 0.8  # 80% of required pixels
    
    @staticmethod
    def calculate_required_pixels(width_cm: float, height_cm: float, dpi: int) -> Tuple[int, int]:
        """Calculates the required pixels for a given physical size and DPI."""
        req_w = int(math.ceil((width_cm / 2.54) * dpi))
        req_h = int(math.ceil((height_cm / 2.54) * dpi))
        return req_w, req_h
        
    @staticmethod
    def analyze(actual_width_px: int, actual_height_px: int, width_cm: float, height_cm: float, dpi: int) -> QualityResult:
        """
        Analyzes the image quality against the required print size.
        Note: The actual width/height can be swapped if the image is rotated to fit the slot.
        We check the maximum and minimum dimensions to be rotation agnostic.
        """
        req_w, req_h = QualityAnalyzer.calculate_required_pixels(width_cm, height_cm, dpi)
        
        req_max = max(req_w, req_h)
        req_min = min(req_w, req_h)
        
        act_max = max(actual_width_px, actual_height_px)
        act_min = min(actual_width_px, actual_height_px)
        
        # Calculate the ratio of actual to required for both dimensions
        ratio_max = act_max / req_max if req_max > 0 else 1.0
        ratio_min = act_min / req_min if req_min > 0 else 1.0
        
        min_ratio = min(ratio_max, ratio_min)
        
        if min_ratio >= 1.0:
            level = QualityLevel.GOOD
            msg = "Imagem possui qualidade ideal para impressão."
        elif min_ratio >= QualityAnalyzer.WARNING_THRESHOLD:
            level = QualityLevel.WARNING
            msg = "Imagem levemente abaixo da qualidade recomendada."
        else:
            level = QualityLevel.CRITICAL
            msg = "Imagem inadequada para este tamanho de impressão."
            
        return QualityResult(
            level=level,
            actual_width_px=actual_width_px,
            actual_height_px=actual_height_px,
            required_width_px=req_w,
            required_height_px=req_h,
            message=msg
        )
