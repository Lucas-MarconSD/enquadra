from dataclasses import dataclass, field
from typing import Optional, Dict, Any

@dataclass
class ResizeOptions:
    enabled: bool = False
    width: int = 1920
    height: int = 1080
    keep_aspect_ratio: bool = True

@dataclass
class DpiOptions:
    enabled: bool = False
    dpi: int = 300

@dataclass
class CropOptions:
    enabled: bool = False
    left: int = 0
    top: int = 0
    right: int = 0
    bottom: int = 0

@dataclass
class ProcessingOptions:
    """
    Data class to hold all settings for a batch processing job.
    This structure is the foundation for presets.
    """
    output_directory: str
    output_format: str = 'JPEG'
    jpeg_quality: int = 95
    resize: ResizeOptions = field(default_factory=ResizeOptions)
    dpi: DpiOptions = field(default_factory=DpiOptions)
    crop: CropOptions = field(default_factory=CropOptions)
    # Placeholder for future options like watermark, etc.
    extra_options: Dict[str, Any] = field(default_factory=dict)

