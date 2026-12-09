"""
Photo Batch Pro
================

ImageItem Model: Represents a single image file in the application.
"""
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Flag, auto

from PySide6.QtGui import QPixmap

from models.base_model import BaseModel


class ImageStatus(Flag):
    """Enumeration for the status of an image item."""
    PENDING = auto()
    SELECTED = auto()
    FAVORITE = auto()
    PROCESSING = auto()
    DONE = auto()
    ERROR = auto()
    CANCELLED = auto()
    HIDDEN = auto()


@dataclass
class ImageItem(BaseModel):
    """
    Data model for an image, inheriting from BaseModel.
    Using a dataclass for simplicity and automatic method generation.
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    path: str = ""
    extension: str = ""
    size: int = 0  # in bytes
    dimensions: tuple[int, int] = (0, 0)
    created_date: datetime | None = None
    status: ImageStatus = ImageStatus.PENDING
    progress: int = 0
    error_message: str | None = None

    def __post_init__(self):
        """Initialize BaseModel data."""
        super().__init__()
        # _data is used by BaseModel, ensure it's initialized correctly
        self._data = self.__dict__

    def to_dict(self) -> dict:
        """Returns the model data as a dictionary, handling non-serializable types."""
        serializable_data = self.__dict__.copy()
        # Don't include the BaseModel's internal _data
        serializable_data.pop("_data", None)
        # Convert enums and datetimes to strings for serialization
        serializable_data["status"] = self.status.name
        if self.created_date:
            serializable_data["created_date"] = self.created_date.isoformat()
        return serializable_data