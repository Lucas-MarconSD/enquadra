import uuid
from typing import List, Dict, Optional
from PySide6.QtCore import QObject, Signal

class PhotoSlotModel(QObject):
    """
    Model representing a slot on a page where a photo can be placed.
    """
    property_changed = Signal(str)
    image_linked = Signal()
    image_cleared = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.id = str(uuid.uuid4())
        
        # Dimensions and Position in cm
        self._x_cm = 0.0
        self._y_cm = 0.0
        self._width_cm = 10.0
        self._height_cm = 15.0
        self._rotation = 0
        
        # Linked image data
        self.linked_image: Optional[Dict] = None

    @property
    def x_cm(self) -> float: return self._x_cm
    
    @x_cm.setter
    def x_cm(self, value: float):
        if self._x_cm != value:
            self._x_cm = value
            self.property_changed.emit("x_cm")

    @property
    def y_cm(self) -> float: return self._y_cm
    
    @y_cm.setter
    def y_cm(self, value: float):
        if self._y_cm != value:
            self._y_cm = value
            self.property_changed.emit("y_cm")

    @property
    def width_cm(self) -> float: return self._width_cm
    
    @width_cm.setter
    def width_cm(self, value: float):
        if self._width_cm != value:
            self._width_cm = value
            self.property_changed.emit("width_cm")

    @property
    def height_cm(self) -> float: return self._height_cm
    
    @height_cm.setter
    def height_cm(self, value: float):
        if self._height_cm != value:
            self._height_cm = value
            self.property_changed.emit("height_cm")
            
    def link_image(self, image_data: Dict):
        """Links an image to this slot."""
        self.linked_image = image_data
        self.image_linked.emit()
        
    def clear_image(self):
        """Removes the linked image from this slot."""
        self.linked_image = None
        self.image_cleared.emit()


class LayoutDocument(QObject):
    """
    The root model representing the state of the layout editor page.
    """
    document_changed = Signal()
    slots_generated = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._dpi = 300
        
        # Page Settings
        self._page_width_cm = 21.0
        self._page_height_cm = 29.7
        self._orientation = "retrato" # retrato, paisagem
        
        # Margins (top, right, bottom, left) in cm
        self._margins = (1.0, 1.0, 1.0, 1.0)
        self._spacing_cm = 0.5
        
        # Target Photo Size
        self._target_photo_width_cm = 10.0
        self._target_photo_height_cm = 15.0
        
        self.slots: List[PhotoSlotModel] = []
        
    @property
    def dpi(self) -> int: return self._dpi
    
    @dpi.setter
    def dpi(self, value: int):
        if self._dpi != value:
            self._dpi = value
            self.document_changed.emit()

    @property
    def page_width_cm(self) -> float: return self._page_width_cm
    
    @page_width_cm.setter
    def page_width_cm(self, value: float):
        if self._page_width_cm != value:
            self._page_width_cm = value
            self.document_changed.emit()
            
    @property
    def page_height_cm(self) -> float: return self._page_height_cm
    
    @page_height_cm.setter
    def page_height_cm(self, value: float):
        if self._page_height_cm != value:
            self._page_height_cm = value
            self.document_changed.emit()
            
    @property
    def orientation(self) -> str: return self._orientation
    
    @orientation.setter
    def orientation(self, value: str):
        if self._orientation != value:
            self._orientation = value
            self.document_changed.emit()
            
    @property
    def margins(self) -> tuple: return self._margins
    
    @margins.setter
    def margins(self, value: tuple):
        if self._margins != value:
            self._margins = value
            self.document_changed.emit()
            
    @property
    def spacing_cm(self) -> float: return self._spacing_cm
    
    @spacing_cm.setter
    def spacing_cm(self, value: float):
        if self._spacing_cm != value:
            self._spacing_cm = value
            self.document_changed.emit()
            
    @property
    def target_photo_width_cm(self) -> float: return self._target_photo_width_cm
    
    @target_photo_width_cm.setter
    def target_photo_width_cm(self, value: float):
        if self._target_photo_width_cm != value:
            self._target_photo_width_cm = value
            self.document_changed.emit()
            
    @property
    def target_photo_height_cm(self) -> float: return self._target_photo_height_cm
    
    @target_photo_height_cm.setter
    def target_photo_height_cm(self, value: float):
        if self._target_photo_height_cm != value:
            self._target_photo_height_cm = value
            self.document_changed.emit()

    def set_slots(self, slots: List[PhotoSlotModel]):
        self.slots = slots
        self.slots_generated.emit()
