"""
Core Models: Image State
========================

Dataclasses defining the non-destructive adjustment state of an image.
"""
import json
from dataclasses import dataclass, field, asdict, fields

@dataclass
class CropState:
    """Defines the state of a crop operation."""
    # Values are relative (0.0 to 1.0) to image dimensions
    x: float = 0.0
    y: float = 0.0
    width: float = 1.0
    height: float = 1.0
    
@dataclass
class ToneState:
    """Defines color and tone adjustments."""
    brightness: float = 0.0  # Range: -1.0 to 1.0
    contrast: float = 0.0    # Range: -1.0 to 1.0
    saturation: float = 0.0  # Range: -1.0 to 1.0

@dataclass
class ImageState:
    """
    Represents all non-destructive adjustments applied to an image.
    This object is what gets serialized to JSON and stored in the database.
    """
    tone: ToneState = field(default_factory=ToneState)
    crop: CropState | None = None
    crop_source: str = "auto"      # "auto" ou "manual" (manual nunca é sobrescrito em lote)
    crop_format_key: str = ""      # formato/orientação em que o crop atual foi gerado
    rotation: float = 0.0  # In degrees
    flip_horizontal: bool = False
    flip_vertical: bool = False
    vision: dict = field(default_factory=dict)

    def to_json(self) -> str:
        """Serializes the dataclass to a JSON string."""
        return json.dumps(asdict(self))

    def to_operations_list(self) -> list[dict]:
        """Converts the state into a structured list of operations."""
        ops = []
        # Tone is a group of sub-operations
        if any(val != 0.0 for val in asdict(self.tone).values()):
            ops.append({
                "type": "tone",
                "settings": asdict(self.tone)
            })
        
        # Rotation
        if self.rotation != 0.0:
            ops.append({
                "type": "rotation",
                "degrees": self.rotation
            })

        # Flip (espelhamento não destrutivo)
        if self.flip_horizontal or self.flip_vertical:
            ops.append({
                "type": "flip",
                "horizontal": bool(self.flip_horizontal),
                "vertical": bool(self.flip_vertical),
            })

        # Crop
        if self.crop:
            ops.append({
                "type": "crop",
                "box": asdict(self.crop)
            })
            
        return ops

    @classmethod
    def from_json(cls, json_str: str | None) -> 'ImageState':
        """
        Deserializes a JSON string back into an ImageState object.
        Returns a default state if the JSON is invalid or empty.
        """
        if not json_str:
            return cls()
        try:
            data = json.loads(json_str)
            if not isinstance(data, dict):
                return cls()
            # Reconstruct nested dataclasses (ignorando chaves desconhecidas)
            valid_state = {f.name for f in fields(cls)}
            filtered = {k: v for k, v in data.items() if k in valid_state}
            if 'tone' in filtered:
                if not isinstance(filtered['tone'], dict):
                    return cls()
                valid_tone = {f.name for f in fields(ToneState)}
                filtered['tone'] = ToneState(**{k: v for k, v in filtered['tone'].items() if k in valid_tone})
            if 'crop' in filtered and filtered['crop'] is not None:
                if not isinstance(filtered['crop'], dict):
                    return cls()
                valid_crop = {f.name for f in fields(CropState)}
                filtered['crop'] = CropState(**{k: v for k, v in filtered['crop'].items() if k in valid_crop})
            if 'vision' in filtered and not isinstance(filtered['vision'], dict):
                filtered['vision'] = {}
            if 'crop_source' in filtered and filtered['crop_source'] not in ("auto", "manual"):
                filtered['crop_source'] = "auto"
            if 'crop_format_key' in filtered and not isinstance(filtered['crop_format_key'], str):
                filtered['crop_format_key'] = ""
            if 'flip_horizontal' in filtered:
                filtered['flip_horizontal'] = bool(filtered['flip_horizontal'])
            if 'flip_vertical' in filtered:
                filtered['flip_vertical'] = bool(filtered['flip_vertical'])
            return cls(**filtered)
        except (json.JSONDecodeError, TypeError, ValueError):
            # If data is malformed, return a default state
            return cls()
