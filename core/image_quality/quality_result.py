from enum import Enum
from dataclasses import dataclass

class QualityLevel(Enum):
    GOOD = "good"         # Image is sufficient for the requested physical size
    WARNING = "warning"   # Image is slightly below recommended size
    CRITICAL = "critical" # Image is too small for the requested size and will look pixelated

@dataclass
class QualityResult:
    level: QualityLevel
    actual_width_px: int
    actual_height_px: int
    required_width_px: int
    required_height_px: int
    message: str
