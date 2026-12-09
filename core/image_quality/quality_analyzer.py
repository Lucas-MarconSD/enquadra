import math
from typing import Optional, Tuple
from core.image_quality.print_formats import resolve_orientation_dims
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

    @staticmethod
    def analyze_effective(
        actual_width_px: int,
        actual_height_px: int,
        width_cm: float,
        height_cm: float,
        dpi: int,
        orientation: str = "Auto",
        rotation_degrees: float = 0.0,
        crop_width_frac: Optional[float] = None,
        crop_height_frac: Optional[float] = None,
    ) -> Tuple[QualityResult, int, int, int]:
        """
        Avalia a qualidade considerando rotação, orientação escolhida e recorte ativo,
        retornando (QualityResult, effective_w_px, effective_h_px, effective_dpi).
        """
        w = max(0, int(actual_width_px or 0))
        h = max(0, int(actual_height_px or 0))
        if w <= 0 or h <= 0 or width_cm <= 0 or height_cm <= 0 or dpi <= 0:
            fallback = QualityResult(
                level=QualityLevel.CRITICAL,
                actual_width_px=w,
                actual_height_px=h,
                required_width_px=0,
                required_height_px=0,
                message="Resolução indisponível para o cálculo de impressão.",
            )
            return fallback, w, h, 0

        # Rotação em múltiplos ímpares de 90° troca dimensões úteis
        rot_steps = round((rotation_degrees or 0.0) / 90.0) % 4
        if rot_steps in (1, 3):
            w, h = h, w

        if crop_width_frac and 0.01 <= crop_width_frac <= 1.0:
            w = max(1, int(round(w * crop_width_frac)))
        if crop_height_frac and 0.01 <= crop_height_frac <= 1.0:
            h = max(1, int(round(h * crop_height_frac)))

        eff_w_cm, eff_h_cm = resolve_orientation_dims(width_cm, height_cm, w, h, orientation)
        req_w, req_h = QualityAnalyzer.calculate_required_pixels(eff_w_cm, eff_h_cm, dpi)

        result = QualityAnalyzer.analyze(w, h, eff_w_cm, eff_h_cm, dpi)

        # DPI efetivo usando o lado limitante (ou rotação ótima em Auto)
        act_short, act_long = min(w, h), max(w, h)
        cm_short, cm_long = min(eff_w_cm, eff_h_cm), max(eff_w_cm, eff_h_cm)
        orient_lower = (orientation or "Auto").lower()
        if "auto" in orient_lower:
            dpi_short = act_short / (cm_short / 2.54) if cm_short > 0 else 0.0
            dpi_long = act_long / (cm_long / 2.54) if cm_long > 0 else 0.0
        else:
            dpi_short = w / (eff_w_cm / 2.54) if eff_w_cm > 0 else 0.0
            dpi_long = h / (eff_h_cm / 2.54) if eff_h_cm > 0 else 0.0
        effective_dpi = max(1, int(round(min(dpi_short, dpi_long))))

        return result, w, h, effective_dpi
