import logging
from typing import Callable, Optional
from PySide6.QtCore import Qt, QRectF, QLineF
from PySide6.QtGui import QPixmap, QPen, QColor, QPainter, QBrush, QDrag, QTransform
from PySide6.QtWidgets import QGraphicsItem, QGraphicsSceneMouseEvent, QApplication

logger = logging.getLogger(__name__)

class SlotGraphicsItem(QGraphicsItem):
    """
    A graphics item representing a slot on the layout canvas.
    It can be empty (dashed rect) or filled (photo).
    Supports Drag & Drop for swapping/assigning photos.
    """
    def __init__(self, slot_id: str):
        super().__init__()
        
        self.setFlags(
            QGraphicsItem.GraphicsItemFlag.ItemIsSelectable |
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable |
            QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges
        )
        self.setAcceptDrops(True)
        
        self.slot_id = slot_id
        
        # Dimensions in pixels (calculated by canvas)
        self.width_px = 300
        self.height_px = 450
        self.current_dpi = 300 # Added to track dpi for position conversion
        
        self.pixmap: Optional[QPixmap] = None
        self.on_swap_requested: Callable[[str, str], None] | None = None
        self.on_moved: Callable[[str, float, float], None] | None = None
        self.on_delete_requested: Callable[[str], None] | None = None
        self.on_rotate_requested: Callable[[str], None] | None = None
        
    def boundingRect(self) -> QRectF:
        return QRectF(0, 0, self.width_px, self.height_px)
        
    def set_dimensions(self, w_px: float, h_px: float, dpi: int):
        self.prepareGeometryChange()
        self.width_px = w_px
        self.height_px = h_px
        self.current_dpi = dpi
        
    def set_pixmap(self, pixmap: Optional[QPixmap]):
        self.pixmap = pixmap
        self.update()

    def _get_control_rects(self):
        # Base size on DPI to be physically readable, approx 0.45 inches
        btn_size = max(50.0, self.current_dpi * 0.45) 
        
        # Rotate at bottom center
        rotate_rect = QRectF((self.width_px - btn_size) / 2, self.height_px - btn_size - (btn_size * 0.2), btn_size, btn_size)
        
        # Delete at top right
        del_rect = QRectF(self.width_px - btn_size - (btn_size * 0.2), (btn_size * 0.2), btn_size, btn_size)
        
        return rotate_rect, del_rect

    def paint(self, painter: QPainter, option, widget):
        rect = self.boundingRect()
        
        if self.pixmap and not self.pixmap.isNull():
            draw_pix = self.pixmap
            pw, ph = draw_pix.width(), draw_pix.height()
            if pw != ph and self.width_px != self.height_px and (pw > ph) != (self.width_px > self.height_px):
                draw_pix = draw_pix.transformed(QTransform().rotate(90), Qt.TransformationMode.SmoothTransformation)

            # Draw image
            scaled_pixmap = draw_pix.scaled(
                int(self.width_px), int(self.height_px),
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation
            )
            # Center crop
            x_offset = (scaled_pixmap.width() - self.width_px) / 2
            y_offset = (scaled_pixmap.height() - self.height_px) / 2
            painter.drawPixmap(
                rect, 
                scaled_pixmap, 
                QRectF(x_offset, y_offset, self.width_px, self.height_px)
            )
        else:
            # Draw empty dashed slot
            pen = QPen(QColor("#7f8c8d"), 2, Qt.PenStyle.DashLine)
            painter.setPen(pen)
            bg_color = QColor("#ecf0f1")
            bg_color.setAlpha(50)
            painter.setBrush(QBrush(bg_color))
            painter.drawRect(rect)
            
            painter.setPen(QPen(QColor("#7f8c8d")))
            font = painter.font()
            font.setPixelSize(max(14, int(self.current_dpi * 0.15)))
            painter.setFont(font)
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "Slot Vazio")

        # Draw selection border and controls
        if self.isSelected():
            pen = QPen(QColor("#007acc"), int(max(4, self.current_dpi * 0.02)), Qt.PenStyle.SolidLine)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(rect)
            
            rotate_rect, del_rect = self._get_control_rects()
            btn_size = rotate_rect.width()
            
            # Draw Rotate Button (Canva style - White with dark icon)
            painter.setBrush(QBrush(QColor("#ffffff")))
            painter.setPen(QPen(QColor("#cccccc"), 2))
            painter.drawEllipse(rotate_rect)
            
            font = painter.font()
            font.setPixelSize(int(btn_size * 0.6))
            font.setBold(True)
            painter.setFont(font)
            painter.setPen(QPen(QColor("#333333")))
            painter.drawText(rotate_rect, Qt.AlignmentFlag.AlignCenter, "↻")
            
            # Draw Delete Button (Red)
            painter.setBrush(QBrush(QColor("#e74c3c")))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(del_rect)
            
            painter.setPen(QPen(Qt.GlobalColor.white))
            painter.drawText(del_rect, Qt.AlignmentFlag.AlignCenter, "X")
            
    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            if self.on_moved:
                # Calculate cm positions relative to page (assuming page starts at 100, 100)
                x_px = self.x() - 100
                y_px = self.y() - 100
                x_cm = (x_px / self.current_dpi) * 2.54
                y_cm = (y_px / self.current_dpi) * 2.54
                self.on_moved(self.slot_id, x_cm, y_cm)
        return super().itemChange(change, value)
            
    # --- Drag & Drop Implementation ---
    
    def mousePressEvent(self, event: QGraphicsSceneMouseEvent):
        if self.isSelected() and event.button() == Qt.MouseButton.LeftButton:
            pos = event.pos()
            rotate_rect, del_rect = self._get_control_rects()
            
            if del_rect.contains(pos):
                if self.on_delete_requested:
                    self.on_delete_requested(self.slot_id)
                event.accept()
                return
            elif rotate_rect.contains(pos):
                if self.on_rotate_requested:
                    self.on_rotate_requested(self.slot_id)
                event.accept()
                return
                
        super().mousePressEvent(event)
        
    def mouseMoveEvent(self, event: QGraphicsSceneMouseEvent):
        if not self.pixmap:
            return super().mouseMoveEvent(event)

        if QLineF(
            event.screenPos(), event.buttonDownScreenPos(Qt.MouseButton.LeftButton)
        ).length() < QApplication.startDragDistance():
            return

        # Check if the event is a drag (left button hold)
        if event.buttons() != Qt.MouseButton.LeftButton:
            return super().mouseMoveEvent(event)

        drag_widget = event.widget()
        if drag_widget is None:
            return super().mouseMoveEvent(event)

        # Start drag
        drag = QDrag(drag_widget)

        from PySide6.QtCore import QMimeData
        mime = QMimeData()
        mime.setText(f"slot_id:{self.slot_id}")
        drag.setMimeData(mime)

        drag.setPixmap(self.pixmap.scaled(100, 100, Qt.AspectRatioMode.KeepAspectRatio))
        drag.setHotSpot(event.pos().toPoint())

        drag.exec(Qt.DropAction.MoveAction)
        
    def dragEnterEvent(self, event):
        if event.mimeData().hasText() and event.mimeData().text().startswith("slot_id:"):
            event.setAccepted(True)
            self.update()
        else:
            event.setAccepted(False)
            
    def dropEvent(self, event):
        text = event.mimeData().text()
        if text.startswith("slot_id:"):
            source_slot_id = text.split(":")[1]
            if source_slot_id != self.slot_id and self.on_swap_requested:
                self.on_swap_requested(source_slot_id, self.slot_id)
            event.setAccepted(True)

