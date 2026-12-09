from dataclasses import dataclass, field
from typing import List, Optional, Any
from PIL import Image

@dataclass
class PlacedPhoto:
    """Represents a single photo placed on a page."""
    image: Image.Image
    original_path: str
    original_name: str
    item_id: str
    index: int
    x_px: int
    y_px: int
    width_px: int
    height_px: int
    # Optional metadata for future extensions
    metadata: dict = field(default_factory=dict)

@dataclass
class PageLayout:
    """Represents a full page composition in progress."""
    page_number: int
    preset_id: str
    dpi: int
    width_px: int
    height_px: int
    placed_photos: List[PlacedPhoto] = field(default_factory=list)
    
    def is_full(self, max_photos: int) -> bool:
        """Returns True if the page has reached its maximum capacity."""
        return len(self.placed_photos) >= max_photos

    def add_photo(self, photo: PlacedPhoto) -> bool:
        """Adds a photo to the page."""
        self.placed_photos.append(photo)
        return True
