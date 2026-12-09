"""
Core Image Quality: Print Formats
=================================

Fonte única de verdade para formatos físicos de impressão (cm), cálculo de
proporção alvo, orientação e conversão para dimensões em pixels por DPI.
"""
import math
import re
from typing import Dict, Optional, Tuple

# Formatos físicos padrão (largura_cm, altura_cm)
STANDARD_PRINT_FORMATS: Dict[str, Tuple[float, float]] = {
    "3x4 cm": (3.0, 4.0),
    "5x7 cm": (5.0, 7.0),
    "10x15 cm": (10.0, 15.0),
    "13x18 cm": (13.0, 18.0),
    "15x21 cm": (15.0, 21.0),
    "20x30 cm": (20.0, 30.0),
    "A4": (21.0, 29.7),
    "A3": (29.7, 42.0),
    "A3+": (32.9, 48.3),
}

_CUSTOM_CM_RE = re.compile(r"([\d.]+)\s*x\s*([\d.]+)\s*cm", re.IGNORECASE)


def parse_print_format(format_str: str | None) -> Optional[Tuple[float, float]]:
    """
    Converte uma string de formato (ex.: '10x15 cm', '15 × 21 cm', 'A4') em
    (largura_cm, altura_cm). Retorna None se não for reconhecida.
    """
    if not format_str:
        return None
    normalized = format_str.replace("×", "x").strip()
    compact = re.sub(r"\s*x\s*", "x", normalized, flags=re.IGNORECASE)
    for target in (normalized, compact):
        for key, dims in STANDARD_PRINT_FORMATS.items():
            if key in target:
                return dims
    m = _CUSTOM_CM_RE.search(normalized.replace(",", "."))
    if m:
        w, h = float(m.group(1)), float(m.group(2))
        if w > 0 and h > 0:
            return (w, h)
    return None


def resolve_orientation_dims(
    width_cm: float,
    height_cm: float,
    image_w: int,
    image_h: int,
    orientation: str = "Auto",
) -> Tuple[float, float]:
    """
    Resolve a largura e altura físicas finais (cm) considerando a orientação:
    - 'Auto': acompanha a orientação da fotografia original (paisagem/retrato).
    - 'Retrato': força lado menor como largura.
    - 'Paisagem': força lado maior como largura.
    """
    short_side = min(width_cm, height_cm)
    long_side = max(width_cm, height_cm)
    orient_lower = (orientation or "Auto").lower()
    if "retrato" in orient_lower:
        return (short_side, long_side)
    if "paisagem" in orient_lower:
        return (long_side, short_side)
    if image_w >= image_h:
        return (long_side, short_side)
    return (short_side, long_side)


def target_pixels_for_print(
    width_cm: float,
    height_cm: float,
    dpi: int,
    image_w: int,
    image_h: int,
    orientation: str = "Auto",
) -> Tuple[int, int]:
    """
    Retorna (largura_px, altura_px) exatos para o tamanho físico e DPI configurados.
    """
    eff_w_cm, eff_h_cm = resolve_orientation_dims(
        width_cm, height_cm, image_w, image_h, orientation
    )
    w_px = max(1, int(math.ceil((eff_w_cm / 2.54) * dpi)))
    h_px = max(1, int(math.ceil((eff_h_cm / 2.54) * dpi)))
    return w_px, h_px
