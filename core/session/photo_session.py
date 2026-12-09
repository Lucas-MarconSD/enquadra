import json
import uuid
from dataclasses import dataclass, field, asdict
from typing import Optional, Dict, Any

@dataclass
class PhotoSession:
    """
    Represents a workspace session for a specific folder/project.
    Provides isolation of configurations and image state.
    """
    session_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    root_path: str = ""
    created_at: float = 0.0
    last_accessed: float = 0.0
    layout_preset_id: Optional[str] = None
    export_settings: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> dict:
        return asdict(self)
        
    @classmethod
    def from_dict(cls, data: dict) -> 'PhotoSession':
        # Remove any unexpected keys for forward compatibility
        valid_keys = {f.name for f in cls.__dataclass_fields__.values()}
        filtered_data = {k: v for k, v in data.items() if k in valid_keys}
        # session_id vira nome de pasta: aceita somente UUID válido (evita path traversal
        # caso sessions.json seja adulterado).
        try:
            filtered_data["session_id"] = str(uuid.UUID(str(filtered_data.get("session_id", ""))))
        except ValueError:
            filtered_data["session_id"] = str(uuid.uuid4())
        return cls(**filtered_data)
