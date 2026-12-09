import logging
from PySide6.QtCore import Qt, Signal, QRectF
from PySide6.QtGui import QPainter, QBrush, QColor, QPen, QWheelEvent, QMouseEvent
from PySide6.QtWidgets import QGraphicsView, QGraphicsScene, QGraphicsRectItem

from ui.layout_editor.photo_item import SlotGraphicsItem
from core.layout_editor_app.controller import LayoutEditorController

logger = logging.getLogger(__name__)

class PageCanvas(QGraphicsView):
    """
    The main canvas where the user can arrange PhotoItems.
    """
    
    selection_changed = Signal(object) # Emits the selected SlotGraphicsItem or None
    
    def __init__(self, controller: LayoutEditorController, parent=None):
        super().__init__(parent)
        self.controller = controller
        
        self.scene = QGraphicsScene(self)
        self.setScene(self.scene)
        
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self.setDragMode(QGraphicsView.DragMode.NoDrag) # Disable rubberband drag to allow item drag
        self.setOptimizationFlags(QGraphicsView.OptimizationFlag.DontSavePainterState)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        
        self.setBackgroundBrush(QBrush(QColor("#1e1e1e")))
        
        self.page_rect_item = None
        self.slot_items = {}
        
        self.scene.selectionChanged.connect(self._on_selection_changed)
        
        # Scaling factor
        self._zoom = 0
        
    def showEvent(self, event):
        super().showEvent(event)
        self.fitInView(self.scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)
        
    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._zoom == 0:
            self.fitInView(self.scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)
        
    def refresh_page(self):
        """Redraws the white page background based on the model."""
        width_px = int((self.controller.document.page_width_cm / 2.54) * self.controller.document.dpi)
        height_px = int((self.controller.document.page_height_cm / 2.54) * self.controller.document.dpi)
        
        if self.page_rect_item:
            self.scene.removeItem(self.page_rect_item)
            
        self.scene.setSceneRect(0, 0, width_px + 200, height_px + 200)
        
        self.page_rect_item = QGraphicsRectItem(0, 0, width_px, height_px)
        self.page_rect_item.setBrush(QBrush(Qt.GlobalColor.white))
        self.page_rect_item.setPen(QPen(Qt.GlobalColor.transparent))
        self.page_rect_item.setZValue(-1) # Always at the bottom
        self.page_rect_item.setPos(100, 100) # Offset for some margin
        
        self.scene.addItem(self.page_rect_item)
        self.fitInView(self.scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)
        
    def refresh_slots(self):
        """Redraws all slots based on the model."""
        # Clear existing slots
        for item in self.slot_items.values():
            self.scene.removeItem(item)
        self.slot_items.clear()
        
        dpi = self.controller.document.dpi
        
        for slot_model in self.controller.document.slots:
            item = SlotGraphicsItem(slot_model.id)
            
            # Dimensions
            w_px = (slot_model.width_cm / 2.54) * dpi
            h_px = (slot_model.height_cm / 2.54) * dpi
            item.set_dimensions(w_px, h_px, dpi)
            
            # Position relative to page (100, 100 offset)
            x_px = (slot_model.x_cm / 2.54) * dpi + 100
            y_px = (slot_model.y_cm / 2.54) * dpi + 100
            item.setPos(x_px, y_px)
            
            # Connect events
            item.on_swap_requested = self._handle_swap
            item.on_moved = self.controller.update_photo_position
            item.on_delete_requested = self.controller.remove_slot
            item.on_rotate_requested = self.controller.rotate_slot
            
            self.scene.addItem(item)
            self.slot_items[slot_model.id] = item
            self._update_slot_visuals(slot_model.id)
            
    def _handle_swap(self, source_id: str, target_id: str):
        """Called when a slot is dropped onto another slot."""
        self.controller.swap_slots(source_id, target_id)
        # Update visuals for the two slots
        self._update_slot_visuals(source_id)
        self._update_slot_visuals(target_id)
        
    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Delete or event.key() == Qt.Key.Key_Backspace:
            items = self.scene.selectedItems()
            for item in items:
                if isinstance(item, SlotGraphicsItem):
                    self.controller.remove_slot(item.slot_id)
        super().keyPressEvent(event)
        
    def _update_slot_visuals(self, slot_id: str):
        item = self.slot_items.get(slot_id)
        slot_model = self.controller.get_slot_by_id(slot_id)
        if item and slot_model:
            if slot_model.linked_image:
                from PySide6.QtGui import QPixmap
                cached_pix = slot_model.linked_image.get("pixmap")
                if cached_pix and not cached_pix.isNull():
                    item.set_pixmap(cached_pix)
                else:
                    path = slot_model.linked_image.get("path")
                    item.set_pixmap(QPixmap(path) if path else None)
            else:
                item.set_pixmap(None)
        
    def _on_selection_changed(self):
        items = self.scene.selectedItems()
        if items and isinstance(items[0], SlotGraphicsItem):
            self.selection_changed.emit(items[0])
        else:
            self.selection_changed.emit(None)

    def wheelEvent(self, event: QWheelEvent):
        """Implement zooming."""
        if event.modifiers() == Qt.KeyboardModifier.ControlModifier:
            if event.angleDelta().y() > 0:
                factor = 1.25
                self._zoom += 1
            else:
                factor = 0.8
                self._zoom -= 1
                
            if self._zoom > 0:
                self.scale(factor, factor)
            elif self._zoom == 0:
                self.fitInView(self.scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)
            else:
                self._zoom = 0
        else:
            super().wheelEvent(event)
