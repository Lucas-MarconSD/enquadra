"""
This module defines the QGraphicsView responsible for rendering the image preview.
"""
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QGraphicsView, QGraphicsScene


class PreviewGraphicsView(QGraphicsView):
    """
    A custom QGraphicsView to display the image.

    It handles zoom (centered on the mouse with Ctrl+Scroll) and
    panning with the left mouse button.
    """

    def __init__(self, scene: QGraphicsScene, parent=None):
        super().__init__(scene, parent)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self._zoom_factor_base = 1.25

    def wheelEvent(self, event: QWheelEvent) -> None:
        """Zooms the view with Ctrl + Mouse Wheel."""
        if event.modifiers() == Qt.KeyboardModifier.ControlModifier:
            if event.angleDelta().y() > 0:
                # Zoom In
                self.scale(self._zoom_factor_base, self._zoom_factor_base)
            else:
                # Zoom Out
                self.scale(1 / self._zoom_factor_base, 1 / self._zoom_factor_base)
            event.accept()
        else:
            # Allow vertical/horizontal scrolling without Ctrl
            super().wheelEvent(event)

    def set_zoom_level(self, level: float) -> None:
        """Resets the view and applies a specific zoom level."""
        self.resetTransform()
        self.scale(level, level)

    def fit_to_screen(self) -> None:
        """Fits the entire image within the current view."""
        if self.scene() and not self.scene().sceneRect().isEmpty():
            self.fitInView(self.scene().sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit_to_screen()

    def set_crop_ratio(self, ratio: float | None) -> None:
        """Sets the target aspect ratio and repaints."""
        self.target_ratio = ratio
        self.viewport().update()

    def drawForeground(self, painter, rect):
        """Draws the semi-transparent crop mask over the image."""
        if not getattr(self, 'target_ratio', None):
            return
            
        scene_rect = self.sceneRect()
        if scene_rect.isEmpty():
            return
            
        w = scene_rect.width()
        h = scene_rect.height()
        current_ratio = w / h
        
        effective_ratio = self.target_ratio
        if (current_ratio >= 1.0 and effective_ratio < 1.0) or (current_ratio < 1.0 and effective_ratio >= 1.0):
            effective_ratio = 1.0 / effective_ratio
        
        crop_w, crop_h = w, h
        if current_ratio > effective_ratio:
            crop_w = h * effective_ratio
        else:
            crop_h = w / effective_ratio
            
        crop_x = scene_rect.x() + (w - crop_w) / 2
        crop_y = scene_rect.y() + (h - crop_h) / 2
        
        crop_rect = QRectF(crop_x, crop_y, crop_w, crop_h)
        
        # We need QPainterPath and QColor
        from PySide6.QtGui import QPainterPath, QColor
        
        path = QPainterPath()
        path.addRect(scene_rect)
        
        crop_path = QPainterPath()
        crop_path.addRect(crop_rect)
        path.addPath(crop_path)
        
        painter.fillPath(path, QColor(0, 0, 0, 160))
        painter.setPen(QColor(255, 255, 255, 120))
        painter.drawRect(crop_rect)
