"""
This module defines the QGraphicsView responsible for rendering the image preview
and providing an interactive, aspect-locked crop frame for manual adjustments.
"""
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen, QWheelEvent
from PySide6.QtWidgets import QGraphicsObject, QGraphicsScene, QGraphicsView


class CropBoxOverlay(QGraphicsObject):
    """
    Interactive crop rectangle over the full preview image.
    Supports moving the selection and resizing from the 4 corners while
    preserving the target aspect ratio.
    """

    crop_committed = Signal(float, float, float, float)  # x, y, w, h normalized

    def __init__(self, parent=None):
        super().__init__(parent)
        self._image_rect = QRectF()
        self._crop_rect = QRectF()
        self._crop_source = "auto"
        self._locked_ratio: float | None = None
        self._mode: str | None = None
        self._drag_start_pos = QPointF()
        self._drag_start_rect = QRectF()
        self.setAcceptedMouseButtons(Qt.MouseButton.LeftButton)
        self.setAcceptHoverEvents(True)
        self.setZValue(10)

    def boundingRect(self) -> QRectF:
        return self._image_rect

    def set_image_rect(self, rect: QRectF) -> None:
        self.prepareGeometryChange()
        self._image_rect = QRectF(rect)
        self.update()

    def set_normalized_crop(
        self,
        norm_x: float,
        norm_y: float,
        norm_w: float,
        norm_h: float,
        crop_source: str = "auto",
        locked_ratio: float | None = None,
    ) -> None:
        self._crop_source = crop_source if crop_source in ("auto", "manual") else "auto"
        if self._image_rect.isEmpty():
            return
        w = self._image_rect.width()
        h = self._image_rect.height()
        rx = self._image_rect.x() + max(0.0, min(1.0, norm_x)) * w
        ry = self._image_rect.y() + max(0.0, min(1.0, norm_y)) * h
        rw = max(10.0, min(w - (rx - self._image_rect.x()), norm_w * w))
        rh = max(10.0, min(h - (ry - self._image_rect.y()), norm_h * h))
        self._crop_rect = QRectF(rx, ry, rw, rh)
        self._locked_ratio = locked_ratio if (locked_ratio and locked_ratio > 0) else (rw / rh if rh > 0 else 1.0)
        self.update()

    def _handle_size(self) -> float:
        if self._image_rect.isEmpty():
            return 14.0
        return max(12.0, min(self._image_rect.width(), self._image_rect.height()) * 0.03)

    def _corner_rects(self) -> dict[str, QRectF]:
        s = self._handle_size()
        half = s / 2.0
        r = self._crop_rect
        return {
            "tl": QRectF(r.left() - half, r.top() - half, s, s),
            "tr": QRectF(r.right() - half, r.top() - half, s, s),
            "bl": QRectF(r.left() - half, r.bottom() - half, s, s),
            "br": QRectF(r.right() - half, r.bottom() - half, s, s),
        }

    def _hit_test(self, pos: QPointF) -> str | None:
        if self._crop_rect.isEmpty():
            return None
        for corner, rect in self._corner_rects().items():
            if rect.adjusted(-6, -6, 6, 6).contains(pos):
                return corner
        if self._crop_rect.contains(pos):
            return "move"
        return None

    def hoverMoveEvent(self, event) -> None:
        hit = self._hit_test(event.pos())
        if hit in ("tl", "br"):
            self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        elif hit in ("tr", "bl"):
            self.setCursor(Qt.CursorShape.SizeBDiagCursor)
        elif hit == "move":
            self.setCursor(Qt.CursorShape.SizeAllCursor)
        else:
            self.unsetCursor()
        super().hoverMoveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            hit = self._hit_test(event.pos())
            if hit is not None:
                self._mode = hit
                self._drag_start_pos = event.pos()
                self._drag_start_rect = QRectF(self._crop_rect)
                event.accept()
                return
        event.ignore()

    def mouseMoveEvent(self, event) -> None:
        if not self._mode or self._image_rect.isEmpty():
            event.ignore()
            return

        img = self._image_rect
        r0 = self._drag_start_rect
        delta = event.pos() - self._drag_start_pos

        if self._mode == "move":
            nx = max(img.left(), min(r0.x() + delta.x(), img.right() - r0.width()))
            ny = max(img.top(), min(r0.y() + delta.y(), img.bottom() - r0.height()))
            self._crop_rect = QRectF(nx, ny, r0.width(), r0.height())
            self.update()
            event.accept()
            return

        ratio = self._locked_ratio or (r0.width() / r0.height() if r0.height() > 0 else 1.0)
        min_w = max(20.0, img.width() * 0.08)
        min_h = min_w / ratio
        if min_h < 20.0:
            min_h = 20.0
            min_w = min_h * ratio

        pos = event.pos()
        if self._mode == "br":
            ax, ay = r0.left(), r0.top()
            max_w = min(img.right() - ax, (img.bottom() - ay) * ratio)
            nw = max(min_w, min(max_w, pos.x() - ax))
            nh = nw / ratio
            self._crop_rect = QRectF(ax, ay, nw, nh)
        elif self._mode == "tl":
            ax, ay = r0.right(), r0.bottom()
            max_w = min(ax - img.left(), (ay - img.top()) * ratio)
            nw = max(min_w, min(max_w, ax - pos.x()))
            nh = nw / ratio
            self._crop_rect = QRectF(ax - nw, ay - nh, nw, nh)
        elif self._mode == "tr":
            ax, ay = r0.left(), r0.bottom()
            max_w = min(img.right() - ax, (ay - img.top()) * ratio)
            nw = max(min_w, min(max_w, pos.x() - ax))
            nh = nw / ratio
            self._crop_rect = QRectF(ax, ay - nh, nw, nh)
        elif self._mode == "bl":
            ax, ay = r0.right(), r0.top()
            max_w = min(ax - img.left(), (img.bottom() - ay) * ratio)
            nw = max(min_w, min(max_w, ax - pos.x()))
            nh = nw / ratio
            self._crop_rect = QRectF(ax - nw, ay, nw, nh)

        self.update()
        event.accept()

    def mouseReleaseEvent(self, event) -> None:
        if self._mode and not self._image_rect.isEmpty():
            self._mode = None
            self._crop_source = "manual"
            w = self._image_rect.width()
            h = self._image_rect.height()
            nx = (self._crop_rect.x() - self._image_rect.x()) / w
            ny = (self._crop_rect.y() - self._image_rect.y()) / h
            nw = self._crop_rect.width() / w
            nh = self._crop_rect.height() / h
            self.update()
            self.crop_committed.emit(nx, ny, nw, nh)
            event.accept()
            return
        event.ignore()

    def paint(self, painter: QPainter, option, widget=None) -> None:
        if self._image_rect.isEmpty() or self._crop_rect.isEmpty():
            return

        path = QPainterPath()
        path.addRect(self._image_rect)
        crop_path = QPainterPath()
        crop_path.addRect(self._crop_rect)
        path.addPath(crop_path)
        painter.fillPath(path, QColor(17, 46, 37, 155))

        accent = QColor("#F3BD59") if self._crop_source == "manual" else QColor("#D3E7B3")
        border_w = max(1.5, min(self._image_rect.width(), self._image_rect.height()) * 0.003)
        painter.setPen(QPen(accent, border_w))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(self._crop_rect)

        # Guias da regra dos terços dentro do recorte
        guide_pen = QPen(QColor(255, 255, 255, 110), max(1.0, border_w * 0.5), Qt.PenStyle.DashLine)
        painter.setPen(guide_pen)
        r = self._crop_rect
        for frac in (1 / 3, 2 / 3):
            x = r.left() + r.width() * frac
            y = r.top() + r.height() * frac
            painter.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
            painter.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))

        # Alças dos cantos
        painter.setPen(QPen(accent, max(1.5, border_w * 0.8)))
        painter.setBrush(QBrush(QColor("#FFFFFF")))
        for rect in self._corner_rects().values():
            painter.drawRect(rect)


class PreviewGraphicsView(QGraphicsView):
    """
    A custom QGraphicsView to display the image, handle zoom/pan and host
    the interactive crop overlay.
    """

    crop_committed = Signal(float, float, float, float)

    def __init__(self, scene: QGraphicsScene, parent=None):
        super().__init__(scene, parent)
        self.setBackgroundBrush(QBrush(QColor("#F3F5F3")))
        self.setFrameShape(QGraphicsView.Shape.NoFrame)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self._zoom_factor_base = 1.25
        self.target_ratio: float | None = None

        self.crop_overlay = CropBoxOverlay()
        self.crop_overlay.setVisible(False)
        self.crop_overlay.crop_committed.connect(self.crop_committed)
        self.scene().addItem(self.crop_overlay)

    def wheelEvent(self, event: QWheelEvent) -> None:
        """Zooms the view with Ctrl + Mouse Wheel."""
        if event.modifiers() == Qt.KeyboardModifier.ControlModifier:
            if event.angleDelta().y() > 0:
                self.scale(self._zoom_factor_base, self._zoom_factor_base)
            else:
                self.scale(1 / self._zoom_factor_base, 1 / self._zoom_factor_base)
            event.accept()
        else:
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
        """Sets the target aspect ratio and repaints fallback mask if overlay inactive."""
        self.target_ratio = ratio
        self.viewport().update()

    def set_interactive_crop(
        self,
        image_rect: QRectF,
        crop_box: tuple[float, float, float, float] | None,
        crop_source: str = "auto",
        locked_ratio: float | None = None,
    ) -> None:
        """Configures and displays the interactive crop box over the full image."""
        if image_rect.isEmpty() or crop_box is None:
            self.crop_overlay.setVisible(False)
            return
        self.crop_overlay.set_image_rect(image_rect)
        self.crop_overlay.set_normalized_crop(
            crop_box[0],
            crop_box[1],
            crop_box[2],
            crop_box[3],
            crop_source=crop_source,
            locked_ratio=locked_ratio,
        )
        self.crop_overlay.setVisible(True)

    def hide_interactive_crop(self) -> None:
        self.crop_overlay.setVisible(False)

    def drawForeground(self, painter, rect):
        """Draws fallback centered mask only when interactive crop overlay is hidden."""
        if self.crop_overlay.isVisible():
            return
        if not getattr(self, "target_ratio", None):
            return
        # Em modo Resultado Final a imagem já vem recortada, não precisa mascarar novamente.
        if getattr(self, "_hide_fallback_mask", False):
            return

        scene_rect = self.sceneRect()
        if scene_rect.isEmpty():
            return

        w = scene_rect.width()
        h = scene_rect.height()
        current_ratio = w / h

        effective_ratio = self.target_ratio
        if (current_ratio >= 1.0 and effective_ratio < 1.0) or (
            current_ratio < 1.0 and effective_ratio >= 1.0
        ):
            effective_ratio = 1.0 / effective_ratio

        crop_w, crop_h = w, h
        if current_ratio > effective_ratio:
            crop_w = h * effective_ratio
        else:
            crop_h = w / effective_ratio

        crop_x = scene_rect.x() + (w - crop_w) / 2
        crop_y = scene_rect.y() + (h - crop_h) / 2
        crop_rect = QRectF(crop_x, crop_y, crop_w, crop_h)

        path = QPainterPath()
        path.addRect(scene_rect)
        crop_path = QPainterPath()
        crop_path.addRect(crop_rect)
        path.addPath(crop_path)

        painter.fillPath(path, QColor(0, 0, 0, 160))
        painter.setPen(QColor(255, 255, 255, 120))
        painter.drawRect(crop_rect)
